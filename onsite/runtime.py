"""The plugin's shared state and the decisions made on it.

One Runtime serves the provider, the commands, the tool and the
status endpoint, so they cannot disagree about which target a session
uses.

Everything Hermes-specific is passed in. That keeps the routing and
pinning rules testable without Hermes installed.
"""

from __future__ import annotations

import copy
import logging
import threading
import time

from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import replace
from pathlib import Path
from typing import Any
from typing import Callable

from . import mounts
from . import routing
from .config import BACKEND_NAME
from .config import ConfigError
from .config import KIND_SSH
from .config import OnsiteConfig
from .config import TargetSpec
from .config import is_absolute
from .config import parse_config
from .health import DECISION_REFUSE
from .health import Gate
from .moves import Move
from .moves import Moves
from .paths import PathError
from .paths import TARGET_ROOT
from .paths import clean_target
from .paths import to_host
from .pins import Folders
from .pins import Pins
from .pins import SOURCE_OVERRIDE
from .pins import SOURCE_ROUTE
from .pins import is_session_key
from .seat import Seats
from .store import JsonStore
from .turns import Turns


logger = logging.getLogger(__name__)

PINS_FILE = "pins.json"
FOLDERS_FILE = "folders.json"
TURNS_FILE = "turns.json"
APP_FILE = "app.json"
BACKEND_FILE = "backend.json"

# Hermes' own backend, the one a profile has when it names none.
PLAIN_BACKEND = "local"
BACKEND_BEFORE = "before"

CANNOT_SWITCH = "the terminal backend cannot be changed from here"

CLEAR_OVERRIDE = "auto"

# How long a mount that failed is left alone before it is tried again.
MOUNT_RETRY_SECONDS = 30.0

# Said when a machine's disk cannot be reached because the machine
# itself does not answer.
NOT_ANSWERING = "{label} is not answering. It may be asleep."

# How a person writes "where a login on the target lands".
HOME_MARK = "~"
HOME_PREFIX = "~/"


# Hermes' name for a session shown in the desktop app.
DESKTOP_SURFACE = "desktop"

# When the app's half of the plugin was last heard from. Its window
# asks less often while it is out of sight, so a while is allowed.
APP_SEEN = "seen"
APP_NOTE_SECONDS = 60
APP_RECENT_SECONDS = 600


def no_surface() -> str:
    return ""


@dataclass(frozen=True)
class SessionReader:
    """How to ask Hermes about the session a call is running for."""

    cwd: Callable[[], str]
    session_id: Callable[[], str]
    surface: Callable[[], str] = no_surface


class UnknownTarget(ValueError):
    def __init__(self, name: str, known: list[str]):
        self.name = name
        self.known = known

        choices = ", ".join(known)

        super().__init__(f"`{name}` is not a target. Targets: {choices}.")


class Runtime:
    def __init__(
        self,
        load_settings: Callable[[], Any],
        data_dir: Path | None,
        session: SessionReader,
        build_environment: Callable[..., Any],
        save_settings: Callable[[dict], None] | None = None,
        backend_selected: Callable[[], bool] | None = None,
        backend_name: Callable[[], str] | None = None,
        select_backend: Callable[[str], None] | None = None,
        plain_environment: Callable[[], dict[str, str]] | None = None,
    ):
        self._load_settings = load_settings
        self._save_settings = save_settings
        self._backend_selected = backend_selected
        self._backend_name = backend_name
        self._select_backend = select_backend
        self._data_dir = data_dir
        self._session = session
        self._build_environment = build_environment
        self._gates: dict[tuple, Gate] = {}
        self._gates_lock = threading.Lock()
        self._mount_failures: dict[str, tuple[float, str]] = {}
        self._mounts_lock = threading.Lock()

        pins_path = None if data_dir is None else data_dir / PINS_FILE
        folders_path = None if data_dir is None else data_dir / FOLDERS_FILE
        turns_path = None if data_dir is None else data_dir / TURNS_FILE
        app_path = None if data_dir is None else data_dir / APP_FILE
        backend_path = None if data_dir is None else data_dir / BACKEND_FILE

        self.moves = Moves()
        self.pins = Pins(JsonStore(pins_path))
        self.folders = Folders(JsonStore(folders_path))
        self.turns = Turns(JsonStore(turns_path))
        self.seats = Seats(plain_environment or dict)
        # The chats that are subagents, whose cards nobody would see.
        self.subagents: set[str] = set()
        self._app_store = JsonStore(app_path)
        self._backend_store = JsonStore(backend_path)

    @property
    def data_dir(self) -> Path | None:
        return self._data_dir

    def in_use(self) -> bool:
        """Whether Hermes runs this profile's commands through onsite.

        Asked each time. When it is false, every command runs on the
        host with Hermes' own backend, whatever the settings here say,
        so nothing may name a target as the place a session runs.
        """

        if self._backend_selected is None:
            return True

        return bool(self._backend_selected())

    def shown_in_app(self) -> bool:
        """Whether the calling session is shown in the desktop app.

        Only the app can draw a card for a command the user finishes.
        """

        return self._session.surface() == DESKTOP_SURFACE

    def note_app(self) -> None:
        """The app's half of the plugin just asked for its cards.

        It asks every couple of seconds. Once a minute is written.
        """

        now = time.time()

        if now - self._app_seen_at() < APP_NOTE_SECONDS:
            return

        self._app_store.update(lambda data: data.update({APP_SEEN: now}))

    def app_draws_cards(self) -> bool:
        """Whether an app with this plugin's half has been here lately.

        A person can have the plugin on the server and not in their
        app. A call that waited on a card there would wait for
        nothing, for minutes.
        """

        return time.time() - self._app_seen_at() < APP_RECENT_SECONDS

    def _app_seen_at(self) -> float:
        seen = self._app_store.read().get(APP_SEEN)

        return float(seen) if isinstance(seen, (int, float)) else 0.0

    def backend(self) -> str:
        """The terminal backend this profile names, or nothing."""

        if self._backend_name is None:
            return ""

        return str(self._backend_name() or "")

    def backend_is_plain(self) -> bool:
        """Whether the profile still has the backend Hermes ships
        with, so that turning onsite on takes nothing from anybody."""

        return self.backend() in ("", PLAIN_BACKEND)

    def turn_on(self) -> None:
        """Make onsite this profile's terminal backend.

        The backend it replaces is written down first, so turning
        onsite off again puts back what the owner had chosen.
        """

        if self._select_backend is None:
            raise RuntimeError(CANNOT_SWITCH)

        before = self.backend()

        self._select_backend(BACKEND_NAME)

        if before in ("", BACKEND_NAME):
            return

        self._backend_store.update(
            lambda data: data.update({BACKEND_BEFORE: before}),
        )

    def turn_off(self) -> None:
        """Give the profile back the backend it had before onsite."""

        if self._select_backend is None:
            raise RuntimeError(CANNOT_SWITCH)

        before = self._backend_store.read().get(BACKEND_BEFORE)

        if not isinstance(before, str) or not before:
            before = PLAIN_BACKEND

        self._select_backend(before)
        self._backend_store.update(
            lambda data: data.pop(BACKEND_BEFORE, None),
        )

    def default_mount(self, name: str) -> str:
        """Where a target's disk is mounted when no place is set."""

        if self._data_dir is None:
            return ""

        return str(mounts.default_root(self._data_dir, name))

    def with_default_mounts(self, config: OnsiteConfig) -> OnsiteConfig:
        """Give every SSH target a mount root, so any of its folders
        can be opened with no set-up. A place named in the settings
        is kept as it is."""

        targets = {}

        for name, spec in config.targets.items():
            if spec.kind == KIND_SSH and not spec.mount:
                spec = replace(spec, mount=self.default_mount(name))

            targets[name] = spec

        return OnsiteConfig(default=config.default, targets=targets)

    def _why_not_mounted(
        self,
        spec: TargetSpec,
        error: mounts.MountError,
    ) -> str:
        """What to tell a person when a mount fails.

        A mount program asked for a sleeping machine's disk says
        something like "Input/output error". If the machine does not
        answer a plain probe either, that is the reason to give. What
        the program said goes to the log.

        A fault of set-up is said as it is, asleep or not. Waking the
        machine would not mend it.
        """

        said = str(error)

        if not isinstance(error, mounts.MountFailed):
            return said

        if self.gate_for(spec).check().ok:
            return said

        logger.info("onsite: mount of %s failed: %s", spec.name, said)

        return NOT_ANSWERING.format(label=spec.label)

    def mount(self, spec: TargetSpec) -> mounts.Mounted:
        """A target's disk on the host, mounted now if it was not.

        A failure is remembered for a little while. The status chip
        asks every few seconds, and a server that lacks a program
        would otherwise be asked to start it every time.
        """

        if spec.kind != KIND_SSH or not spec.mount:
            raise mounts.MountError(f"{spec.label} has no disk to mount")

        if self._data_dir is None:
            raise mounts.MountError("this process has no data folder")

        now = time.monotonic()

        with self._mounts_lock:
            failed = self._mount_failures.get(spec.name)

        if failed is not None and now - failed[0] < MOUNT_RETRY_SECONDS:
            raise mounts.MountError(failed[1])

        try:
            found = mounts.ensure(spec, Path(spec.mount), self._data_dir)
        except mounts.MountError as error:
            said = self._why_not_mounted(spec, error)

            with self._mounts_lock:
                self._mount_failures[spec.name] = (now, said)

            if said == str(error):
                raise

            raise mounts.MountError(said) from None

        with self._mounts_lock:
            self._mount_failures.pop(spec.name, None)

        return found

    def mount_failure(self, name: str) -> str:
        """What the last try to mount a target said, or nothing if
        the last try worked."""

        with self._mounts_lock:
            failed = self._mount_failures.get(name)

        if failed is None:
            return ""

        return failed[1]

    def heal_mount(self, folder: str) -> None:
        """Mount again the disk a folder is on, if it has gone.

        A Linux mount lets go when its target stops answering, and a
        restart of the host takes every mount down. The desktop app
        puts one back while it is in view. A session in a terminal or
        a chat app has only this, called before a tool runs. It never
        raises: the tool call says in its own words what is wrong.
        """

        try:
            config = self.load_config()
        except ConfigError:
            return

        for spec in config.targets.values():
            if spec.kind != KIND_SSH:
                continue

            if not mounts.under_mount(folder, spec):
                continue

            self.mount_if_gone(spec)

            return

    def mount_if_gone(self, spec: TargetSpec) -> None:
        if mounts.is_mounted(Path(spec.mount), mounts.host_system()):
            return

        # A target the breaker holds shut is not dialed for a mount.
        if self.gate_for(spec).breaker.decide() == DECISION_REFUSE:
            return

        try:
            self.mount(spec)
        except mounts.MountError as error:
            logger.debug("onsite: no mount for %s: %s", spec.name, error)

    def host_folder(
        self,
        spec: TargetSpec,
        target_folder: str = "",
    ) -> tuple[Path, str]:
        """Where a folder on a target is on the host, and its full
        path on the target.

        Nothing given is the target's start folder. `~` and `~/x` are
        under the folder a login on the target lands in. The folder
        has to be there: it is looked for through the mount.
        """

        found = self.mount(spec)
        wanted = target_folder.strip()

        if wanted in ("", HOME_MARK):
            wanted = spec.start if not wanted else ""

        if wanted.startswith(HOME_PREFIX):
            wanted = f"{found.home}/{wanted[len(HOME_PREFIX):]}"

        if not wanted:
            wanted = found.home

        if not wanted or not wanted.startswith(TARGET_ROOT):
            raise mounts.MountError(
                f"{spec.label} did not say where a login starts. "
                "It may be asleep. Give the folder's full path."
            )

        try:
            shown = clean_target(wanted)
        except PathError as error:
            raise mounts.MountError(str(error)) from None

        folder = to_host(found.root, shown)
        seen = mounts.look_for_folder(folder)

        if seen == mounts.FOLDER_MISSING:
            raise mounts.MountError(
                f"{shown} is not a folder on {spec.label}."
            )

        if seen == mounts.FOLDER_AWAY:
            raise mounts.MountError(
                NOT_ANSWERING.format(label=spec.label)
            )

        return folder, shown

    def start_folder(self, spec: TargetSpec) -> Path:
        """The folder on the host a new session on a target opens in:
        the one the settings name, or the target's own."""

        return self.host_folder(spec)[0]

    def unmount(self, spec: TargetSpec) -> None:
        if not spec.mount or self._data_dir is None:
            return

        mounts.stop(spec, Path(spec.mount), self._data_dir)

    def load_config(self) -> OnsiteConfig:
        """Read the settings fresh, so an edit applies to the next
        session with no restart."""

        return self.with_default_mounts(parse_config(self._load_settings()))

    def raw_settings(self) -> dict:
        """The settings as written, for a form that edits them."""

        raw = self._load_settings()

        if not isinstance(raw, Mapping):
            return {"default": None, "targets": {}}

        settings = copy.deepcopy(dict(raw))

        if not isinstance(settings.get("targets"), Mapping):
            settings["targets"] = {}

        settings["targets"] = dict(settings["targets"])

        return settings

    def save_settings(self, settings: dict) -> None:
        """Check a whole settings block, then write it."""

        parse_config(settings)

        if self._save_settings is None:
            raise RuntimeError("these settings cannot be written from here")

        self._save_settings(settings)

    def config_problem(self) -> str | None:
        try:
            self.load_config()
        except ConfigError as error:
            return str(error)

        return None

    def log_config_problems(self) -> None:
        problem = self.config_problem()

        if problem is None:
            return

        logger.error("%s", problem)

    def gate_for(self, spec: TargetSpec) -> Gate:
        # Keyed on where the target points, not on its name alone, so
        # an edited host does not inherit the old host's breaker.
        key = (spec.name, spec.kind, spec.host, spec.user, spec.port)

        with self._gates_lock:
            gate = self._gates.get(key)

            if gate is None:
                gate = Gate(spec)
                self._gates[key] = gate

            return gate

    def plan(
        self,
        key: str,
        cwd: str,
        config: OnsiteConfig,
        session_id: str = "",
    ) -> routing.Route:
        """Pick the target for an environment and pin a new session."""

        pin = self.pins.get(key)

        if pin is not None and pin.target in config.targets:
            reason = routing.REASON_PINNED

            if pin.is_override:
                reason = routing.REASON_OVERRIDE

            return routing.resolve(cwd, config, pin.target, reason)

        route = routing.route(cwd, config)

        # Sessionless work shares one key. Pinning it would send the
        # next cron job wherever the last one happened to run.
        if is_session_key(key):
            self.pins.set(key, route.target, SOURCE_ROUTE, cwd, session_id)

        return route

    def create_environment(self, cwd: str, timeout: int, task_id: str):
        config = self.load_config()
        session_cwd = self._session.cwd()

        # The session's folder is the truth. The `cwd` argument is
        # only the backend's start folder, and for a CLI or TUI
        # session it is a placeholder.
        folder = session_cwd

        if not folder and is_absolute(cwd):
            folder = cwd

        session_id = self._session.session_id()

        self.folders.note(folder, task_id, session_id)

        route = self.plan(task_id, folder, config, session_id)
        spec = config.target(route.target)

        logger.info(
            "onsite: %s runs on %s in %s (%s)",
            task_id,
            spec.label,
            route.cwd,
            route.reason,
        )

        return self._build_environment(
            spec,
            self.gate_for(spec),
            route.cwd,
            timeout,
            folder,
        )

    def target_in_use(
        self,
        key: str,
        cwd: str,
        config: OnsiteConfig,
    ) -> str:
        """The target a session's next tool call would run on."""

        pin = self.pins.get(key)

        if pin is not None and pin.target in config.targets:
            return pin.target

        return routing.route(cwd, config).target

    def switch(
        self,
        key: str,
        target: str,
        cwd: str,
        session_id: str = "",
        session_key: str = "",
    ) -> routing.Route:
        """`/onsite <target>`: pin a session, or clear with `auto`.

        The move is also held for the session's agent, which is told
        on its next turn. See `moves`.
        """

        config = self.load_config()
        cleared = target == CLEAR_OVERRIDE

        if not cleared and target not in config.targets:
            raise UnknownTarget(target, list(config.targets))

        before = self.target_in_use(key, cwd, config)

        if cleared:
            self.pins.clear(key)
            route = routing.route(cwd, config)

        if not cleared:
            self.pins.set(key, target, SOURCE_OVERRIDE, cwd, session_id)
            route = routing.resolve(
                cwd,
                config,
                target,
                routing.REASON_OVERRIDE,
            )

        # Sessionless work shares one key. A move filed under it would
        # be told to whichever job spoke next.
        own_key = key if is_session_key(key) else ""

        self.moves.note(
            Move(before, route.target, route.cwd, cleared),
            own_key,
            session_id,
            session_key,
        )

        return route

    def find_pin(self, key: str = "", session_id: str = ""):
        return self.pins.get(key) or self.pins.find(session_id)

    def locate(
        self,
        config: OnsiteConfig,
        key: str = "",
        session_id: str = "",
        cwd: str = "",
    ):
        """A session's route, its pin and its folder. Nothing is dialed."""

        pin = self.find_pin(key, session_id)
        folder = cwd or self.folders.find(key, session_id)

        if not folder and pin is not None:
            folder = pin.cwd

        route = routing.route(folder, config)

        if pin is not None and pin.target in config.targets:
            reason = routing.REASON_PINNED

            if pin.is_override:
                reason = routing.REASON_OVERRIDE

            route = routing.resolve(folder, config, pin.target, reason)

        return route, pin, folder

    def status(
        self,
        key: str = "",
        session_id: str = "",
        cwd: str = "",
    ) -> dict[str, Any]:
        """Where a session runs and whether that target answers now.

        The answer comes from a live probe on every call. It is never
        read from a cache.
        """

        try:
            config = self.load_config()
        except ConfigError as error:
            return {"ok": False, "error": str(error)}

        route, pin, folder = self.locate(config, key, session_id, cwd)
        spec = config.target(route.target)
        probe = self.gate_for(spec).check()

        return {
            "ok": True,
            "target": spec.name,
            "kind": spec.kind,
            "label": spec.label,
            "connected": probe.ok,
            "detail": probe.detail,
            "latency_ms": probe.elapsed_ms,
            "cwd": route.cwd,
            "folder_known": bool(folder),
            "reason": route.reason,
            "pinned": pin is not None,
            "default": config.default,
            "targets": list(config.targets),
        }


def build_runtime() -> Runtime:
    """Wire a Runtime to the running Hermes."""

    from . import compat
    from .targets import build_environment

    session = SessionReader(
        cwd=compat.current_session_cwd,
        session_id=compat.current_session_id,
        surface=compat.current_surface,
    )

    return Runtime(
        load_settings=compat.load_settings,
        data_dir=compat.data_dir(),
        session=session,
        build_environment=build_environment,
        save_settings=compat.save_settings,
        backend_selected=compat.backend_selected,
        backend_name=compat.backend_name,
        select_backend=compat.select_backend,
        plain_environment=compat.plain_environment,
    )
