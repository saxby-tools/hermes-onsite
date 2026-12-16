"""What the plugin's terminal side imports from Hermes, in one place.

Some of these are public plugin API and some are not. Hermes has no
public way to reuse its local and SSH environments, and rewriting them
would mean rewriting their process, secret and sudo handling. So the
private imports are accepted, kept in this file, and fenced by
`requires_hermes` in plugin.yaml. `hermes plugins validate` warns
about them. That warning is expected.

If Hermes moves one of these, the fix is here. The screen driver's
own private imports are the one exception. They are in
`screenbackend.py`, which is only loaded when a session uses its
screen.
"""

from __future__ import annotations

import contextlib
import io
import logging
import os

from pathlib import Path
from typing import Any

# Public plugin API.
from agent.terminal_env_provider import TerminalEnvironmentProvider
from gateway.session_context import get_session_env
from hermes_cli.config import load_config_readonly
from hermes_constants import get_hermes_home

# Private. See the module docstring.
from tools.environments.base import EnvironmentConnectionError
from tools.environments.local import LocalEnvironment
from tools.environments.ssh import SSHEnvironment

from .config import BACKEND_NAME
from .config import PLUGIN_ID
from .config import SCREEN_PASSWORD_ENV


logger = logging.getLogger(__name__)

DATA_DIR_NAME = "plugin-data"
PLUGINS_DIR_NAME = "plugins"
SESSION_ID_VAR = "HERMES_SESSION_ID"
SESSION_KEY_VAR = "HERMES_SESSION_KEY"

# Where the app's backend records the client a session came from.
SESSION_SOURCE_VAR = "HERMES_SESSION_SOURCE"

# Where Hermes looks for the terminal backend when config.yaml does
# not name one. `hermes config set terminal.backend` writes both.
BACKEND_ENV_VAR = "TERMINAL_ENV"
BACKEND_KEY = "terminal.backend"

# The plugin context of the current load. Session facts are read
# through it, which is the documented way. It is None when only the
# dashboard loaded the package, where there is no session to ask
# about.
_context = None

# Hermes builds a throwaway environment under this id to describe the
# backend in the system prompt.
PROMPT_PROBE_TASK_ID = "prompt-backend-probe"

__all__ = [
    "EnvironmentConnectionError",
    "LocalEnvironment",
    "PROMPT_PROBE_TASK_ID",
    "SSHEnvironment",
    "TerminalEnvironmentProvider",
    "anchor_file_tools",
    "backend_name",
    "backend_selected",
    "bind",
    "current_session_cwd",
    "current_session_id",
    "current_session_key",
    "current_surface",
    "data_dir",
    "drop_current_environment",
    "environment_key",
    "is_interrupted",
    "load_settings",
    "plain_environment",
    "plugins_dir",
    "save_settings",
    "select_backend",
    "terminal_persistence",
    "working_folder",
]


def bind(ctx) -> None:
    global _context

    _context = ctx


def data_dir() -> Path:
    return Path(get_hermes_home()) / DATA_DIR_NAME / PLUGIN_ID


def plugins_dir() -> Path:
    """The folder this profile loads its plugins from."""

    return Path(get_hermes_home()) / PLUGINS_DIR_NAME


def load_settings() -> Any:
    """The raw settings block, or None when there is none."""

    config = load_config_readonly()

    try:
        return config["plugins"]["entries"][PLUGIN_ID]["settings"]
    except (KeyError, TypeError):
        return None


def backend_name() -> str:
    """The terminal backend this profile names, or nothing."""

    terminal = (load_config_readonly() or {}).get("terminal")
    name = terminal.get("backend") if isinstance(terminal, dict) else None

    if isinstance(name, str) and name.strip():
        return name.strip()

    # Nothing in the file. Hermes then goes by this variable, and by
    # its own backend when that is unset too.
    return os.environ.get(BACKEND_ENV_VAR, "").strip()


def backend_selected() -> bool:
    """Whether this profile's sessions use this plugin's backend.

    The plugin can be enabled and set up while Hermes still runs
    every command with its own backend, on the host. Anything that
    names a session's machine has to know that first.
    """

    return backend_name() == BACKEND_NAME


class SettingsLocked(RuntimeError):
    """This install's settings are managed by something else."""


def screen_password() -> str:
    """The VNC password this profile set, or nothing.

    Read through Hermes' own secret lookup and not from the process
    environment. One gateway can serve several profiles, and a plain
    read there could return another profile's password.
    """

    from agent.secret_scope import get_secret

    return get_secret(SCREEN_PASSWORD_ENV) or ""


def screen_backend_name() -> str:
    """The screen backend this profile selects, or nothing."""

    settings = (load_config_readonly() or {}).get("computer_use") or {}
    name = settings.get("backend")

    if not isinstance(name, str):
        return ""

    return name.strip()


def select_backend(name: str) -> None:
    """Name this profile's terminal backend, as Hermes' own command
    does.

    It is the function behind `hermes config set terminal.backend`,
    so the settings file and the variable Hermes also reads are both
    written, the way the command writes them. That function talks to
    a terminal: it prints what it did and exits on a bad value. Both
    are caught here, so a route can call it.
    """

    from hermes_cli.config import is_managed
    from hermes_cli.config import set_config_value

    if is_managed():
        raise SettingsLocked(
            "this Hermes install is managed by a package manager, so "
            "its settings are changed there"
        )

    said = io.StringIO()

    try:
        with contextlib.redirect_stdout(said):
            with contextlib.redirect_stderr(said):
                set_config_value(BACKEND_KEY, name)
    except SystemExit as error:
        words = said.getvalue().strip()

        raise RuntimeError(
            words or "Hermes refused to change its terminal backend"
        ) from error


def save_settings(settings: dict) -> None:
    """Write the plugin's whole settings block.

    Hermes' own writer for plugin settings merges what it is given
    into what is there, so a target taken out of the block would
    stay in the file. The block is replaced whole here, through the
    same public reader and writer Hermes' bundled plugins use.
    """

    from hermes_cli.config import is_managed
    from hermes_cli.config import read_user_config_raw
    from hermes_cli.config import save_config

    if is_managed():
        raise SettingsLocked(
            "this Hermes install is managed by a package manager, so "
            "its settings are changed there"
        )

    raw = read_user_config_raw()
    plugins = raw.setdefault("plugins", {})
    entries = plugins.setdefault("entries", {})
    entry = entries.setdefault(PLUGIN_ID, {})

    entry["settings"] = settings

    save_config(raw)


def current_session_cwd() -> str:
    if _context is None:
        return ""

    try:
        return _context.session_cwd() or ""
    except Exception:
        # Outside a session Hermes has no folder to report. Routing
        # then falls back to the default target.
        logger.debug("no session folder is readable", exc_info=True)
        return ""


def current_session_id() -> str:
    try:
        return get_session_env(SESSION_ID_VAR, "") or ""
    except Exception:
        logger.debug("no session id is readable", exc_info=True)
        return ""


def current_session_key() -> str:
    try:
        return get_session_env(SESSION_KEY_VAR, "") or ""
    except Exception:
        logger.debug("no session key is readable", exc_info=True)
        return ""


def named_surface() -> str:
    """Hermes' own answer to where the calling session is shown."""

    if _context is None:
        return ""

    try:
        return _context.session_surface() or ""
    except Exception:
        logger.debug("no session surface is readable", exc_info=True)
        return ""


def recorded_source() -> str:
    """The client the calling session was started from."""

    try:
        return get_session_env(SESSION_SOURCE_VAR, "") or ""
    except Exception:
        logger.debug("no session source is readable", exc_info=True)
        return ""


def current_surface() -> str:
    """`cli`, `tui`, `desktop`, `acp` or a chat platform. Empty when
    there is no session.

    Hermes' own answer is empty for a session in the desktop app on
    a Hermes server. The app's backend records the client under
    another name there, and Hermes' own connector code reads that
    name second, as this does. Seen in Hermes 0.23.2.
    """

    named = named_surface()

    if named:
        return named

    return recorded_source()


def environment_key() -> str:
    """The key Hermes caches the calling session's environment under."""

    from tools.terminal_tool import _resolve_container_task_id

    return _resolve_container_task_id(None)


def forget_session_folder(*ids: str) -> None:
    """Drop the folder Hermes recorded for a session.

    The record is a path on the machine the session was using. After
    a switch it would be handed to the new machine, where it most
    likely does not exist.
    """

    from tools.approval import get_current_session_key
    from tools.terminal_tool import clear_session_cwd

    known = {
        get_current_session_key(default=""),
        current_session_key(),
        current_session_id(),
        *ids,
    }

    for name in known:
        if name:
            clear_session_cwd(name)


def drop_current_environment(*ids: str) -> bool:
    """Discard the calling session's environment so the next tool call
    builds a new one. True when one was live."""

    from tools.terminal_tool_lifecycle import cleanup_vm
    from tools.terminal_tool_lifecycle import get_active_env

    forget_session_folder(*ids)

    key = environment_key()

    if get_active_env(key) is None:
        return False

    cleanup_vm(key)

    return True


def terminal_persistence() -> tuple[bool, bool]:
    """Whether exports carry over between commands: (local, ssh)."""

    try:
        from tools.terminal_tool import _get_env_config

        config = _get_env_config()
    except Exception:
        logger.debug("terminal config is not readable", exc_info=True)
        return True, True

    return (
        bool(config.get("local_persistent", True)),
        bool(config.get("ssh_persistent", True)),
    )


def live_environment(task_id: str):
    """The task's environment, built first if it is not live yet."""

    from tools.terminal_tool_lifecycle import ensure_task_env
    from tools.terminal_tool_lifecycle import get_active_env

    return get_active_env(task_id) or ensure_task_env(task_id)


def working_folder() -> str:
    """The folder the calling session's terminal is in now, as a path
    on the machine it runs on. Empty before its first command."""

    from tools.approval import get_current_session_key
    from tools.terminal_tool import get_session_cwd
    from tools.terminal_tool_lifecycle import get_active_env

    environment = get_active_env(environment_key())

    if getattr(environment, "_hermes_backend_name", "") != BACKEND_NAME:
        return ""

    folder = get_session_cwd(get_current_session_key(default="")) or ""

    # Only a target reached over SSH has folders by two names.
    translate = getattr(environment, "_onsite_cwd", None)

    if translate is not None:
        folder = translate(folder)

    folder = folder or getattr(environment, "cwd", "")

    if not isinstance(folder, str):
        return ""

    return folder if folder.startswith("/") else ""


def is_interrupted() -> bool:
    """Whether the user has stopped the agent in this call."""

    # Hermes 1.0 moved it.
    try:
        from tools.context import is_interrupted as stopped
    except ImportError:
        from tools.interrupt import is_interrupted as stopped

    return bool(stopped())


def plain_environment() -> dict[str, str]:
    """This process's variables without Hermes' own keys and tokens,
    for a command the user starts on the host."""

    from tools.environments.local import hermes_subprocess_env

    return hermes_subprocess_env()


def anchor_file_tools(task_id: str) -> None:
    """Make the file tools resolve paths where the terminal would.

    Two things in Hermes need help here.

    Hermes picks its path rules from the live environment's class.
    With no environment yet, a session whose first call is a file
    tool gets host rules, and a macOS host rewrites `/home/...`
    before the path is ever sent. So the environment is built first.

    Hermes also records a session's folder only after its first
    terminal command, and not always where the file tools look. Up
    to 0.23 the terminal records it under the session key and the
    file tools read the task id. From 1.0 both use the session key,
    but a session whose first call is a file tool has no record yet.
    Either way a relative path would resolve against the home folder
    instead of the folder the session is in. So the folder is written
    under both names before each file tool runs.
    """

    from tools.approval import get_current_session_key
    from tools.terminal_tool import get_session_cwd
    from tools.terminal_tool import record_session_cwd

    environment = live_environment(task_id)

    if getattr(environment, "_hermes_backend_name", "") != BACKEND_NAME:
        return

    session_key = get_current_session_key(default="") or task_id
    folder = get_session_cwd(session_key) or getattr(environment, "cwd", "")

    if not isinstance(folder, str):
        return

    if not folder.startswith("/"):
        return

    for name in (session_key, task_id):
        if get_session_cwd(name) == folder:
            continue

        record_session_cwd(name, folder)
