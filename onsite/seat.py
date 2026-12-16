"""A terminal on a target, for a command the user finishes.

The host opens it: on itself for the local target, and over the same
SSH link a session's own commands use for any other. So a card works
on whichever machine the chat is on, and the app needs no terminal of
its own.

What the user types goes straight to the command. It is not kept and
not logged. It does pass through the host, as a password typed into
Hermes' own `sudo` prompt does.

What the command prints is held in memory until the host restarts or
the next cards push it out.

This module imports nothing from Hermes.
"""

from __future__ import annotations

import fcntl
import logging
import os
import pty
import re
import shlex
import signal
import struct
import subprocess
import sys
import termios
import threading
import time

from typing import Callable

from . import remote
from .config import KIND_LOCAL
from .config import PATH_MODE_INTERACTIVE
from .config import TargetSpec
from .health import build_oneshot_command
from .oneshot import RemoteError
from .oneshot import run_remote
from .routing import HOME


logger = logging.getLogger(__name__)

ROWS = 30
COLUMNS = 100

# Says that nothing here can move a cursor, so a program asks in
# plain lines and draws no menu that needs arrow keys.
TERMINAL_KIND = "dumb"

# Printed right before the command. What comes ahead of it is what
# the machine's own start-up files had to say.
MARK = b"\x1e"
PRINT_MARK = "printf '\\036'"

# Gives the new process the terminal as its own, so `sudo` can ask
# and Ctrl-C works, and then becomes the command.
TAKE_TERMINAL = (
    "import os, sys; os.login_tty(0); os.execvp(sys.argv[1], sys.argv[1:])"
)

ALIVE_INTERVAL = 15
ALIVE_COUNT = 3
PATH_TIMEOUT = 10

READ_CHUNK = 1 << 16
MAX_KEPT_BYTES = 1 << 18
MAX_TYPED_CHARS = 4000
MAX_KEPT_SEATS = 20

DRAIN_SECONDS = 0.5
STOP_GRACE_SECONDS = 3

# A command nobody has looked at for this long is ended. Its card is
# gone, and so is whoever would have answered it.
FORGOTTEN_SECONDS = 60 * 60
FORGOTTEN_CHECK_SECONDS = 60

CTRL_C = b"\x03"
ENTER = b"\r"
SIGNAL_BASE = 128

ESCAPES = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"
    r"|\x1b[()][A-Za-z0-9]"
    r"|\x1b[=>78cDEHM]"
)
LINE_ENDS = re.compile(r"\r+\n")
DRAWN_OVER = re.compile(r"[^\n]*\r(?!\n)")
CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

ASKS_FOR_SECRET = re.compile(
    r"(password|passphrase|passcode|passwd|token|secret|credential"
    r"|\bpin\b|\botp\b|code|key)[^\n]*$",
    re.IGNORECASE,
)


class SeatError(RuntimeError):
    """The terminal could not be opened. The message says why."""


def readable(raw: bytes) -> str:
    """What a person would see, without cursor moves and colours."""

    text = raw.decode("utf-8", "replace")

    text = ESCAPES.sub("", text)
    text = LINE_ENDS.sub("\n", text)
    text = DRAWN_OVER.sub("", text)

    return CONTROLS.sub("", text)


def hides_answer(text: str) -> bool:
    """Whether the app should hide what the user types now.

    Nothing printed yet counts as a secret. A command may ask without
    a word, and a wrong guess should hide too much and not too little.
    """

    if not text.strip():
        return True

    return ASKS_FOR_SECRET.search(text) is not None


def build_change_folder(folder: str) -> str:
    if folder in ("", HOME):
        return 'cd "$HOME"'

    if folder.startswith(f"{HOME}/"):
        return f'cd "$HOME"/{shlex.quote(folder[2:])}'

    return f"cd {shlex.quote(folder)}"


def build_script(command: str, folder: str, path: str = "") -> str:
    """The command in its folder, as a login shell would run it."""

    inner = "\n".join([
        f"{build_change_folder(folder)} || exit 1",
        PRINT_MARK,
        command,
    ])

    return "exec bash -lc " + shlex.quote(remote.prefix_path(inner, path))


def build_arguments(spec: TargetSpec, script: str) -> list[str]:
    # The login shell on a target may not be POSIX. `sh` always is.
    if spec.kind == KIND_LOCAL:
        return ["sh", "-c", script]

    ssh, *rest = build_oneshot_command(spec, "sh -c " + shlex.quote(script))

    return [
        ssh,
        "-tt",
        # Without this, a typed `~.` would close the link.
        "-o", "EscapeChar=none",
        "-o", f"ServerAliveInterval={ALIVE_INTERVAL}",
        "-o", f"ServerAliveCountMax={ALIVE_COUNT}",
        *rest,
    ]


def borrow_path(spec: TargetSpec) -> str:
    """The interactive shell's PATH on a target, or nothing.

    Asked over a link with no terminal. An interactive shell started
    inside the command's own terminal would take it over.
    """

    if spec.kind == KIND_LOCAL:
        return ""

    if spec.path_mode != PATH_MODE_INTERACTIVE:
        return ""

    try:
        said = run_remote(spec, remote.PATH_SCRIPT, PATH_TIMEOUT)
    except RemoteError as error:
        logger.info("onsite: no PATH from %s: %s", spec.label, error)

        return ""

    return remote.parse_path(said.decode("utf-8", "replace"))


def set_size(descriptor: int) -> None:
    size = struct.pack("HHHH", ROWS, COLUMNS, 0, 0)

    fcntl.ioctl(descriptor, termios.TIOCSWINSZ, size)


class Seat:
    """One command in a terminal of its own."""

    def __init__(
        self,
        arguments: list[str],
        environment: dict[str, str],
        on_end: Callable[[int], None],
        clock: Callable[[], float] = time.monotonic,
    ):
        self._on_end = on_end
        self._clock = clock
        self._lock = threading.Lock()
        self._kept = b""
        self._started = False
        self._closed = False
        self._code: int | None = None
        self._looked_at = clock()

        self._screen, theirs = pty.openpty()

        try:
            set_size(theirs)

            self._process = subprocess.Popen(
                [sys.executable, "-I", "-c", TAKE_TERMINAL, *arguments],
                stdin=theirs,
                stdout=theirs,
                stderr=theirs,
                env={**environment, "TERM": TERMINAL_KIND},
            )
        except OSError as error:
            os.close(self._screen)

            raise SeatError(f"no terminal could be opened: {error}") from None
        finally:
            os.close(theirs)

        self._reader = threading.Thread(target=self._read, daemon=True)
        self._reader.start()

        threading.Thread(target=self._wait, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()

    def _keep(self, piece: bytes) -> None:
        with self._lock:
            self._kept += piece

            if not self._started and MARK in self._kept:
                self._started = True
                self._kept = self._kept.split(MARK, 1)[1]

            self._kept = self._kept[-MAX_KEPT_BYTES:]

    def _read(self) -> None:
        while True:
            # Linux reports a closed terminal as an error and macOS
            # as an empty read.
            try:
                piece = os.read(self._screen, READ_CHUNK)
            except OSError:
                break

            if not piece:
                break

            self._keep(piece)

        # Only the thread that reads it closes it. A number closed
        # under a reader can be handed to another file at once.
        with self._lock:
            self._closed = True
            os.close(self._screen)

    def _wait(self) -> None:
        code = self._process.wait()

        self._reader.join(DRAIN_SECONDS)

        # A job the command left behind still holds the terminal. It
        # is told the window closed, as any terminal would tell it.
        if self._reader.is_alive():
            self._signal(signal.SIGHUP)
            self._reader.join(DRAIN_SECONDS)

        if code < 0:
            code = SIGNAL_BASE - code

        with self._lock:
            self._code = code

        self._on_end(code)

    def _watch(self) -> None:
        while self._process.poll() is None:
            time.sleep(FORGOTTEN_CHECK_SECONDS)

            if self._clock() - self._looked_at > FORGOTTEN_SECONDS:
                logger.info("onsite: ended a command nobody came back to")
                self._signal(signal.SIGKILL)

                return

    def _signal(self, number: int) -> None:
        """Tell the command, and what it started. It leads a group of
        its own."""

        try:
            os.killpg(self._process.pid, number)
        except (ProcessLookupError, PermissionError):
            logger.debug("onsite: nothing left to signal", exc_info=True)

    def _kill_if_running(self) -> None:
        if self._process.poll() is None:
            self._signal(signal.SIGKILL)

    def _send(self, keys: bytes) -> bool:
        with self._lock:
            if self._closed:
                return False

            try:
                os.write(self._screen, keys)
            except OSError:
                return False

        return True

    @property
    def live(self) -> bool:
        return self._code is None

    @property
    def started(self) -> bool:
        """Whether the command itself has begun. Before that, what is
        typed would be echoed by the link and not read by it."""

        return self._started

    def text(self) -> str:
        with self._lock:
            kept = self._kept
            # A machine that was never reached says why ahead of the
            # mark, and that is then the whole story.
            show = self._started or self._code is not None

        self._looked_at = self._clock()

        if not show:
            return ""

        return readable(kept)

    def answer(self, words: str) -> bool:
        if not self._started:
            return False

        return self._send(words.encode("utf-8") + ENTER)

    def stop(self) -> None:
        """Ctrl-C, and the end of it a moment later if that did not
        do. A person who presses Stop does not mean "maybe"."""

        self._send(CTRL_C)

        timer = threading.Timer(STOP_GRACE_SECONDS, self._kill_if_running)
        timer.daemon = True
        timer.start()


class Seats:
    """The terminals this process has open, by their turn's own id."""

    def __init__(self, environment: Callable[[], dict[str, str]]):
        self._environment = environment
        self._seats: dict[str, Seat] = {}
        self._lock = threading.Lock()

    def open(
        self,
        uid: str,
        spec: TargetSpec,
        command: str,
        folder: str,
        on_end: Callable[[int], None],
    ) -> Seat:
        script = build_script(command, folder, borrow_path(spec))

        seat = Seat(
            build_arguments(spec, script),
            self._environment(),
            on_end,
        )

        with self._lock:
            self._seats[uid] = seat
            self._forget_old()

        return seat

    def _forget_old(self) -> None:
        over = [uid for uid, seat in self._seats.items() if not seat.live]

        for uid in over[:max(0, len(self._seats) - MAX_KEPT_SEATS)]:
            del self._seats[uid]

    def get(self, uid: str) -> Seat | None:
        with self._lock:
            return self._seats.get(uid)

    def close(self, uid: str) -> None:
        with self._lock:
            seat = self._seats.pop(uid, None)

        if seat is not None and seat.live:
            seat.stop()
