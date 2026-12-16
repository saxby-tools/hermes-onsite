"""What the status endpoint answers, as plain functions.

The desktop half asks where a session runs and which commands the
agent has handed to the user, and it starts one and passes on what
the user types. It also edits the list of machines, tests one, and says
where a machine's disk is mounted on the host, so a session can be
started in one of its folders, and lists the folders in one, so a
person can pick. It turns onsite on and off for the profile and makes
a key for a machine. Each is answered here so it can be tested with
no web server.
`dashboard/plugin_api.py` only wraps them.

This module imports nothing from Hermes.
"""

from __future__ import annotations

from typing import Any

from . import keys
from . import messages
from . import mounts
from .config import ConfigError
from .config import KIND_LOCAL
from .config import KIND_SSH
from .config import KNOWN_TARGET_KEYS
from .config import check_name
from .config import parse_config
from .health import probe_target
from .mounts import under_mount
from .paths import TARGET_ROOT
from .paths import join_target
from .paths import parent_target
from .routing import REASON_MOUNT
from .runtime import NOT_ANSWERING
from .seat import MAX_TYPED_CHARS
from .seat import SeatError
from .seat import hides_answer
from .turns import STATUS_ENDED
from .turns import STATUS_RUNNING
from .turns import Turn


API_VERSION = 1

MAX_IDS = 6
MAX_ID_CHARS = 512
MAX_CWD_CHARS = 4096
MAX_NAME_CHARS = 32

# How many folders one listing names. A folder with more is cut
# short and the app says so.
MAX_FOLDERS = 500

# What the app is told about the profile as a whole, so it can offer
# the one next step and not a wall of words.
STATE_ON = "on"
STATE_OFF = "off"
STATE_EMPTY = "empty"
STATE_BROKEN = "broken"

# The machine Hermes runs on, added beside the first machine a person
# sets up in the app. The second name is for the person who gave the
# first one to a machine of their own.
SERVER_NAMES = ("server", "hermes-server")


def clean_text(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        return ""

    return value.strip()[:limit]


def read_ids(body: Any) -> list[str]:
    """The names the caller has for its session, most specific first.

    The desktop app knows a session by more than one id, and which one
    matches Hermes' own differs by version. It sends all it has.
    """

    if not isinstance(body, dict):
        return []

    raw = body.get("session_ids")

    if not isinstance(raw, list):
        raw = [body.get("session_id")]

    ids = [clean_text(item, MAX_ID_CHARS) for item in raw[:MAX_IDS]]

    return [item for item in ids if item]


def read_cwd(body: Any) -> str:
    if not isinstance(body, dict):
        return ""

    return clean_text(body.get("cwd"), MAX_CWD_CHARS)


def find_session_id(runtime, ids: list[str]) -> str:
    """The first id the plugin has a pin or a folder for."""

    for name in ids:
        if runtime.find_pin(session_id=name) is not None:
            return name

        if runtime.folders.find(name):
            return name

    return ids[0] if ids else ""


def wants_rows(body: Any) -> bool:
    """Whether the caller asked for every target, not only its own.

    Listing them costs one login to each. The desktop half only asks
    while its pane is open. A caller that says nothing gets the list,
    as every desktop half before this choice existed expects.
    """

    if not isinstance(body, dict):
        return True

    return body.get("rows") is not False


def answer_of(payload: dict[str, Any]) -> dict[str, Any]:
    """What a status answer already knows about its own target."""

    if not payload.get("ok"):
        return {}

    return {
        payload["target"]: {
            "connected": payload["connected"],
            "detail": payload["detail"],
            "latency_ms": payload["latency_ms"],
        },
    }


def probe_row(runtime, spec, known: dict[str, Any]) -> dict[str, Any]:
    # The session's own target was probed a moment ago for the same
    # answer. A second login would only tell the same thing again.
    if spec.name in known:
        return known[spec.name]

    probe = runtime.gate_for(spec).check()

    return {
        "connected": probe.ok,
        "detail": probe.detail,
        "latency_ms": probe.elapsed_ms,
    }


def mount_problem(runtime, spec, connected: bool = True) -> str:
    """Why a target's files cannot be shown on the host, or nothing.

    Asking mounts the disk if it is not mounted, so the folder picker
    and the file tree can reach it by the time a person looks.

    A target that does not answer is not asked to mount. The try
    would only time out, and the failure would then be remembered
    past the moment the target comes back. The state already says it
    is away.
    """

    if spec.kind != KIND_SSH:
        return ""

    # What the last try said still holds for a fault of set-up, such
    # as a server with no `sshfs`. It is said again, not asked again.
    if not connected:
        return runtime.mount_failure(spec.name)

    try:
        runtime.mount(spec)
    except mounts.MountError as error:
        return str(error)

    return ""


def session_mount_problem(
    runtime,
    payload: dict[str, Any],
    folder: str = "",
) -> str:
    """Why the session's own folder cannot be shown, or nothing.

    A session opened under a mount is in a folder that is only there
    while the mount is. A restart of the host takes every mount down,
    and so does a target that went away for a while. The chip asks
    this every few seconds, so the mount is back before a person has
    to go looking for it.

    `folder` is where the app says the session is. A session that has
    had its first message is routed by where it started, not by its
    folder, so the reason alone would miss it.
    """

    if not payload.get("ok"):
        return ""

    # A machine can be removed between the answer and this line.
    try:
        spec = runtime.load_config().target(payload["target"])
    except (ConfigError, KeyError):
        return ""

    by_reason = payload.get("reason") == REASON_MOUNT

    if not by_reason and not under_mount(folder, spec):
        return ""

    return mount_problem(runtime, spec, bool(payload.get("connected")))


def row_state(runtime, spec, known: dict[str, Any]) -> dict[str, Any]:
    """A target's state for the pane, and why its files cannot be
    shown if they cannot. The probe comes first: a target that does
    not answer is not asked to mount."""

    probe = probe_row(runtime, spec, known)

    return {
        "mount_error": mount_problem(runtime, spec, probe["connected"]),
        **probe,
    }


def describe_targets(
    runtime,
    known: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    try:
        config = runtime.load_config()
    except ConfigError:
        return []

    rows = []

    for spec in config.targets.values():
        rows.append({
            "name": spec.name,
            "kind": spec.kind,
            "label": spec.label,
            "default": spec.name == config.default,
            **row_state(runtime, spec, known or {}),
        })

    return rows


def has_machines(runtime) -> bool:
    return bool(runtime.raw_settings()["targets"])


def off_payload(runtime) -> dict:
    """What to say while another backend runs this profile's commands.

    A chip that named a target here would be wrong about where the
    next command runs. No target is asked anything either.
    """

    if not has_machines(runtime):
        return {
            "ok": False,
            "state": STATE_EMPTY,
            "error": messages.NO_MACHINES,
            "api_version": API_VERSION,
        }

    return {
        "ok": False,
        "state": STATE_OFF,
        "error": messages.NOT_IN_USE,
        "backend": runtime.backend(),
        "can_turn_on": runtime.config_problem() is None,
        "api_version": API_VERSION,
    }


def state_of(runtime, payload: dict[str, Any]) -> str:
    if payload.get("ok"):
        return STATE_ON

    if has_machines(runtime):
        return STATE_BROKEN

    return STATE_EMPTY


def status_payload(runtime, body: Any, with_targets: bool = False) -> dict:
    if not runtime.in_use():
        return off_payload(runtime)

    ids = read_ids(body)
    session_id = find_session_id(runtime, ids)

    payload = runtime.status(session_id=session_id, cwd=read_cwd(body))
    payload["api_version"] = API_VERSION
    payload["state"] = state_of(runtime, payload)
    payload["mount_error"] = session_mount_problem(
        runtime,
        payload,
        read_cwd(body),
    )

    if with_targets:
        payload["rows"] = describe_targets(runtime, answer_of(payload))

    return payload


def turn_to_json(turn: Turn, label: str) -> dict[str, Any]:
    return {
        "number": turn.number,
        "command": turn.command,
        "why": turn.why,
        "status": turn.status,
        "code": turn.code,
        "stopped": turn.stopped,
        "label": label,
        "cwd": turn.cwd,
    }


def turn_label(config, turn: Turn) -> str:
    """The name of the machine a command runs on, for its card."""

    if config is None or turn.target not in config.targets:
        return turn.target

    return config.target(turn.target).name


def turns_payload(runtime, body: Any) -> dict:
    runtime.note_app()

    try:
        config = runtime.load_config()
    except ConfigError:
        config = None

    for name in read_ids(body):
        found = runtime.turns.list(name)

        if found:
            return {
                "api_version": API_VERSION,
                "items": [
                    turn_to_json(item, turn_label(config, item))
                    for item in found
                ],
            }

    return {"api_version": API_VERSION, "items": []}


def read_number(body: Any) -> int | None:
    """The number of the command a request names."""

    if not isinstance(body, dict):
        return None

    number = body.get("number")

    # True is an int in Python, and it is not a number here.
    if isinstance(number, bool):
        return None

    if not isinstance(number, int):
        return None

    if number < 1:
        return None

    return number


def find_turn(runtime, body: Any):
    """The command a request names, the session name it is kept under,
    and a failure to send back when there is none."""

    number = read_number(body)

    if number is None:
        return "", None, failure("Name the command by its number.")

    for name in read_ids(body):
        found = runtime.turns.get(name, number)

        if found is not None:
            return name, found, None

    return "", None, failure(f"There is no command #{number} in this chat.")


def start_turn_payload(runtime, body: Any) -> dict:
    """Run a command the user pressed Start on.

    The user has read the exact command on its card, and the press is
    their leave. Nothing else here starts one.
    """

    name, turn, problem = find_turn(runtime, body)

    if problem is not None:
        return problem

    try:
        config = runtime.load_config()
    except ConfigError as error:
        return failure(str(error))

    if turn.target not in config.targets:
        return failure(f"`{turn.target}` is not set up any more.")

    spec = config.target(turn.target)

    # A sleeping machine would leave the card open on nothing.
    if not runtime.gate_for(spec).check().ok:
        return failure(NOT_ANSWERING.format(label=spec.label))

    if runtime.turns.start(name, turn.number) is None:
        return failure("This command was already started or skipped.")

    def on_end(code: int) -> None:
        runtime.turns.end(name, turn.number, code)

    try:
        runtime.seats.open(turn.uid, spec, turn.command, turn.cwd, on_end)
    except SeatError as error:
        runtime.turns.put_back(name, turn.number)

        return failure(str(error))

    return {"ok": True, "api_version": API_VERSION, "number": turn.number}


def look_turn_payload(runtime, body: Any) -> dict:
    """What a started command shows now, and what it waits for."""

    _, turn, problem = find_turn(runtime, body)

    if problem is not None:
        return problem

    seat = runtime.seats.get(turn.uid)
    text = "" if seat is None else seat.text()

    return {
        "ok": True,
        "api_version": API_VERSION,
        "status": turn.status,
        "code": turn.code,
        "stopped": turn.stopped,
        "text": text,
        "ready": seat is not None and seat.live and seat.started,
        "hidden": hides_answer(text),
        # A restart of the host took the terminal with it.
        "lost": seat is None and turn.status == STATUS_RUNNING,
    }


def type_turn_payload(runtime, body: Any) -> dict:
    """Pass one line the user typed to their command.

    It goes to the command and nowhere else: not into a file, a log or
    an answer from here.
    """

    _, turn, problem = find_turn(runtime, body)

    if problem is not None:
        return problem

    words = body.get("text")

    if not isinstance(words, str) or len(words) > MAX_TYPED_CHARS:
        return failure("That is not something to type.")

    seat = runtime.seats.get(turn.uid)

    if seat is None or not seat.answer(words):
        return failure("The command is not taking any input now.")

    return {"ok": True, "api_version": API_VERSION}


def stop_turn_payload(runtime, body: Any) -> dict:
    name, turn, problem = find_turn(runtime, body)

    if problem is not None:
        return problem

    seat = runtime.seats.get(turn.uid)

    if seat is not None:
        # Written down first. The command can end at once.
        runtime.turns.note_stop(name, turn.number)
        seat.stop()

    return {"ok": True, "api_version": API_VERSION}


def skip_turn_payload(runtime, body: Any) -> dict:
    name, turn, problem = find_turn(runtime, body)

    if problem is not None:
        return problem

    runtime.turns.skip(name, turn.number)
    runtime.seats.close(turn.uid)

    return {"ok": True, "api_version": API_VERSION}


def finish_turn_payload(runtime, body: Any) -> dict:
    """Hand an ended command back to the agent.

    The agent gets the exit code. It gets what was printed only when
    the user said so. `say` is a message for the app to send when the
    agent is no longer waiting, and empty when it is.
    """

    name, turn, problem = find_turn(runtime, body)

    if problem is not None:
        return problem

    if turn.status != STATUS_ENDED:
        return failure("The command has not ended yet.")

    seat = runtime.seats.get(turn.uid)
    output = ""

    if body.get("share") is True and seat is not None:
        output = seat.text().strip()

    done = runtime.turns.finish(name, turn.number, output)

    if done is None:
        return failure("This command was already handed back.")

    runtime.seats.close(turn.uid)

    return {
        "ok": True,
        "api_version": API_VERSION,
        "say": messages.format_turn_report(done) if done.late else "",
    }


def failure(message: str) -> dict:
    return {"ok": False, "api_version": API_VERSION, "error": message}


def read_name(body: Any) -> str:
    if not isinstance(body, dict):
        return ""

    return clean_text(body.get("name"), MAX_NAME_CHARS)


def clean_target(raw: Any) -> dict:
    """A target block as a form sent it, less its blanks.

    A form sends every field, filled or not. An empty one means "not
    set", which in the settings is a key that is absent.
    """

    if not isinstance(raw, dict):
        return {}

    block = {}

    for key in sorted(KNOWN_TARGET_KEYS):
        value = raw.get(key)

        if value is None:
            continue

        if isinstance(value, str) and not value.strip():
            continue

        if isinstance(value, (list, dict)) and not value:
            continue

        block[key] = value.strip() if isinstance(value, str) else value

    return block


def key_card(runtime, name: str) -> dict[str, str] | None:
    """The public half of a machine's key, or nothing when the
    plugin made no key for it. The app shows it for a person to add
    to their own machine. No command goes with it: see keys.py."""

    public = keys.read_public(runtime.data_dir, name)

    if not public:
        return None

    return {"public": public}


def made_keys(runtime, targets: dict) -> dict[str, dict[str, str]]:
    """A key card for each machine whose settings use a key made here."""

    cards = {}

    for name, block in targets.items():
        path = block.get("key") if isinstance(block, dict) else ""

        if not isinstance(path, str):
            continue

        if not keys.is_ours(runtime.data_dir, path):
            continue

        card = key_card(runtime, name)

        if card is not None:
            cards[name] = card

    return cards


def targets_payload(runtime) -> dict:
    """The machines as written in the settings, for a form to edit."""

    settings = runtime.raw_settings()

    # With nothing written yet there is nothing wrong, only nothing
    # there. The page says so itself, in plainer words than the check
    # would.
    problem = ""

    if settings["targets"] or settings.get("default"):
        problem = runtime.config_problem() or ""

    return {
        "ok": True,
        "api_version": API_VERSION,
        "default": settings.get("default"),
        "targets": settings["targets"],
        "problem": problem,
        "in_use": runtime.in_use(),
        "backend": runtime.backend(),
        "keys": made_keys(runtime, settings["targets"]),
    }


def target_as_set_up(runtime, name: str):
    """A machine as the settings have it now, or nothing."""

    try:
        return runtime.load_config().targets.get(name)
    except ConfigError:
        return None


def let_go_of_old_mount(runtime, before, name: str) -> None:
    """Take down the mount a machine had before its settings changed.

    On Linux nothing else would. The new settings name another place
    or no machine at all, so the old place is never looked at again,
    and the machine's whole disk would stay mounted there unseen.
    """

    if before is None or before.kind != KIND_SSH:
        return

    after = target_as_set_up(runtime, name)
    kept = after is not None and after.kind == KIND_SSH

    if kept and after.mount == before.mount:
        return

    try:
        runtime.unmount(before)
    except (mounts.MountError, OSError):
        return


def add_the_server(settings: dict, name: str, wants_default: bool) -> str:
    """Beside the first machine, add the one Hermes runs on.

    A person's first machine in the app is nearly always their own
    computer. Were it the only one, it would be the default, and
    every session with no folder of its own would run on it: work
    that ran on the server until then would move there unasked. So
    the server is added too and is the default, the way `hermes
    onsite init` sets things up. Returns its name, or nothing when
    there was no need.
    """

    targets = settings["targets"]

    if len(targets) != 1:
        return ""

    if wants_default:
        return ""

    if targets[name].get("kind") == KIND_LOCAL:
        return ""

    server = next(item for item in SERVER_NAMES if item != name)

    targets[server] = {"kind": KIND_LOCAL}
    settings["default"] = server

    return server


def turn_on_if_plain(runtime) -> bool:
    """Turn onsite on once its machines are saved, if nothing is lost.

    Only a profile that still has Hermes' own backend is switched. A
    profile whose owner picked another backend keeps it, and the app
    offers a button instead.
    """

    if runtime.in_use():
        return False

    if not runtime.backend_is_plain():
        return False

    try:
        runtime.turn_on()
    except RuntimeError:
        return False

    return True


def save_target_payload(runtime, body: Any) -> dict:
    name = read_name(body)

    if not name:
        return failure(messages.GIVE_A_NAME)

    before = target_as_set_up(runtime, name)
    settings = runtime.raw_settings()
    wants_default = bool(body.get("default"))

    settings["targets"][name] = clean_target(body.get("target"))

    added = add_the_server(settings, name, wants_default)

    if wants_default or not settings.get("default"):
        settings["default"] = name

    try:
        runtime.save_settings(settings)
    except ConfigError as error:
        return failure("; ".join(error.problems))
    except RuntimeError as error:
        return failure(str(error))

    let_go_of_old_mount(runtime, before, name)

    turned_on = turn_on_if_plain(runtime)

    return {
        **targets_payload(runtime),
        "saved": name,
        "added": added,
        "turned_on": turned_on,
    }


def remove_target_payload(runtime, body: Any) -> dict:
    name = read_name(body)
    settings = runtime.raw_settings()

    if name not in settings["targets"]:
        return failure(f"`{name}` is not one of the machines.")

    if settings.get("default") == name:
        return failure(
            f"`{name}` is the default. Make another machine the default "
            "first."
        )

    before = target_as_set_up(runtime, name)

    del settings["targets"][name]

    try:
        runtime.save_settings(settings)
    except ConfigError as error:
        return failure("; ".join(error.problems))
    except RuntimeError as error:
        return failure(str(error))

    let_go_of_old_mount(runtime, before, name)

    # A key made for a machine that is gone would still open it.
    key_removed = keys.remove(runtime.data_dir, name)

    return {
        **targets_payload(runtime),
        "removed": name,
        "key_removed": key_removed,
    }


def use_payload(runtime, body: Any) -> dict:
    """Turn onsite on or off for this profile."""

    wants_on = not isinstance(body, dict) or body.get("on") is not False

    if wants_on and runtime.config_problem() is not None:
        return failure(messages.TURN_ON_NEEDS_MACHINES)

    try:
        if wants_on:
            runtime.turn_on()
        else:
            runtime.turn_off()
    except RuntimeError as error:
        return failure(str(error))

    return {
        "ok": True,
        "api_version": API_VERSION,
        "in_use": runtime.in_use(),
        "backend": runtime.backend(),
    }


def make_key_payload(runtime, body: Any) -> dict:
    """Make a key on the server for a machine, and say how to let
    it in. Only the public half is sent back."""

    name = read_name(body)

    if not name:
        return failure(messages.GIVE_A_NAME)

    problems: list[str] = []

    if not check_name(name, problems):
        return failure("; ".join(problems))

    try:
        path = keys.make(runtime.data_dir, name)
    except keys.KeyProblem as error:
        return failure(str(error))

    card = key_card(runtime, name)

    if card is None:
        return failure("the key was made but its public half is missing")

    return {
        "ok": True,
        "api_version": API_VERSION,
        "key": str(path),
        **card,
    }


def test_target_payload(runtime, body: Any) -> dict:
    """Try a machine as the form describes it, saved or not."""

    name = read_name(body) or "machine"
    block = clean_target(body.get("target") if isinstance(body, dict) else None)

    try:
        config = parse_config({"default": name, "targets": {name: block}})
    except ConfigError as error:
        return failure("; ".join(error.problems))

    probe = probe_target(config.target(name))

    return {
        "ok": True,
        "api_version": API_VERSION,
        "connected": probe.ok,
        "detail": probe.detail,
        "latency_ms": probe.elapsed_ms,
    }


def find_ssh_target(runtime, body: Any):
    """The SSH target a request names, or a failure to send back."""

    name = clean_text(
        body.get("target") if isinstance(body, dict) else "",
        MAX_NAME_CHARS,
    )

    try:
        config = runtime.load_config()
    except ConfigError as error:
        return None, failure("; ".join(error.problems))

    if name not in config.targets:
        return None, failure(f"`{name}` is not one of the machines.")

    spec = config.target(name)

    if spec.kind != KIND_SSH:
        return None, failure(
            f"`{name}` is the Hermes server. Its folders open the usual "
            "way."
        )

    return spec, None


def read_folder(body: Any) -> str:
    """The folder asked for, or nothing for the target's start folder."""

    return clean_text(body.get("path"), MAX_CWD_CHARS)


def open_payload(runtime, body: Any) -> dict:
    """Where a folder on a machine is on the host, so a session can be
    started in it. With no folder named, the machine's start folder."""

    spec, problem = find_ssh_target(runtime, body)

    if problem is not None:
        return problem

    try:
        folder, shown = runtime.host_folder(spec, read_folder(body))
    except mounts.MountError as error:
        return failure(str(error))

    return {
        "ok": True,
        "api_version": API_VERSION,
        "target": spec.name,
        "cwd": str(folder),
        "path": shown,
    }


def folder_rows(shown: str, names: list[str]) -> list[dict[str, str]]:
    """Each folder with its full path on the target, so the app never
    joins a path by hand."""

    return [
        {"name": name, "path": join_target(shown, name)}
        for name in names[:MAX_FOLDERS]
    ]


def parent_row(shown: str) -> str:
    """The folder above, or nothing at the top of the disk."""

    if shown == TARGET_ROOT:
        return ""

    return parent_target(shown)


def browse_payload(runtime, body: Any) -> dict:
    """The folders inside a folder on a machine, so a person can pick
    one to open as a project. With no folder named, the machine's
    start folder.

    They are read through the mount, the same way the app's own file
    tree reads them. So what is listed here is what a session opened
    there will see.
    """

    spec, problem = find_ssh_target(runtime, body)

    if problem is not None:
        return problem

    try:
        folder, shown = runtime.host_folder(spec, read_folder(body))
    except mounts.MountError as error:
        return failure(str(error))

    try:
        names = mounts.folder_names(folder)
    except OSError as error:
        why = error.strerror or str(error)

        return failure(f"{shown} on {spec.label} could not be read: {why}")

    return {
        "ok": True,
        "api_version": API_VERSION,
        "target": spec.name,
        "cwd": str(folder),
        "path": shown,
        "parent": parent_row(shown),
        "folders": folder_rows(shown, names),
        "more": len(names) > MAX_FOLDERS,
    }
