"""Keys the plugin makes, so the Hermes server can log in to a target.

A person who sets a machine up from the desktop app may have no
shell on the Hermes server. Then they cannot make a key there, and
the settings have no key file to point at. The app's settings page
asks for one here instead.

The private half is made on the server and stays there. Nothing in
this module returns it and no route sends it. The public half is
shown in the app with one command that lets it in. The person runs
that command themself, on their own machine. Nothing here logs in
anywhere or writes to a target.

This module imports nothing from Hermes.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from pathlib import Path

from .config import TARGET_NAME_RE


KEYS_DIR_NAME = "keys"
PUBLIC_SUFFIX = ".pub"
DIR_MODE = 0o700

KEYGEN = "ssh-keygen"
KEY_TYPE = "ed25519"
KEYGEN_TIMEOUT_SECONDS = 20

# A public half is its kind, then the key, then a comment.
PUBLIC_FIELDS = 2

# The words at the end of the public half. They are how a person
# finds the line again in `authorized_keys` when they want it gone.
COMMENT_PREFIX = "onsite-"

AUTHORIZE_COMMAND = (
    "mkdir -p ~/.ssh && chmod 700 ~/.ssh && "
    "echo '{public}' >> ~/.ssh/authorized_keys && "
    "chmod 600 ~/.ssh/authorized_keys"
)

# A public half is base64 and a plain comment. Anything else would
# not be safe inside the single quotes of the command above.
QUOTE = "'"

NO_PLACE = "this Hermes has no folder to keep a key in"
NO_KEYGEN = (
    f"`{KEYGEN}` is not installed on the Hermes server, so no key can "
    "be made there. It comes with the OpenSSH client."
)
BAD_NAME = (
    "a key is made for a machine by its name: small letters, digits "
    "and hyphens, starting with a letter"
)


class KeyProblem(RuntimeError):
    """Why a key could not be made or read, in plain words."""


def keys_dir(data_dir: Path | None) -> Path:
    if data_dir is None:
        raise KeyProblem(NO_PLACE)

    return Path(data_dir) / KEYS_DIR_NAME


def key_path(data_dir: Path | None, name: str) -> Path:
    """Where the private half for a target lives.

    The name becomes a file name, so it is held to the same rule as
    a target's name. Nothing with a slash or a dot gets through.
    """

    if not isinstance(name, str):
        raise KeyProblem(BAD_NAME)

    if TARGET_NAME_RE.match(name) is None:
        raise KeyProblem(BAD_NAME)

    return keys_dir(data_dir) / name


def is_ours(data_dir: Path | None, path: str) -> bool:
    """Whether a key file named in the settings is one made here."""

    if not path:
        return False

    if data_dir is None:
        return False

    return Path(path).parent == keys_dir(data_dir)


def read_public(data_dir: Path | None, name: str) -> str:
    """The public half for a target, or nothing when none was made."""

    try:
        path = key_path(data_dir, name)
    except KeyProblem:
        return ""

    try:
        text = path.with_name(path.name + PUBLIC_SUFFIX).read_text()
    except OSError:
        return ""

    return text.strip()


def run_keygen(arguments: list[str]) -> str:
    program = shutil.which(KEYGEN)

    if program is None:
        raise KeyProblem(NO_KEYGEN)

    try:
        done = subprocess.run(
            [program, *arguments],
            capture_output=True,
            text=True,
            timeout=KEYGEN_TIMEOUT_SECONDS,
            stdin=subprocess.DEVNULL,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise KeyProblem(f"`{KEYGEN}` did not finish: {error}") from error

    if done.returncode != 0:
        said = done.stderr.strip() or f"exit {done.returncode}"

        raise KeyProblem(f"`{KEYGEN}` failed: {said}")

    return done.stdout


def write_public(path: Path) -> None:
    """Work the public half out again from a private half that lost
    its partner. The private half is read by `ssh-keygen`, not here."""

    said = run_keygen(["-y", "-f", str(path)]).split()

    if len(said) < PUBLIC_FIELDS:
        raise KeyProblem(f"`{KEYGEN}` could not read the key back")

    # The kind and the key itself. Some versions print the comment
    # after them and some do not, so it is written here either way.
    kind, body = said[:PUBLIC_FIELDS]
    comment = COMMENT_PREFIX + path.name

    path.with_name(path.name + PUBLIC_SUFFIX).write_text(
        f"{kind} {body} {comment}\n",
    )


def make(data_dir: Path | None, name: str) -> Path:
    """Make a key pair for a target and return the private half's path.

    A key that is already there is kept and never made again. A
    second key would lock out a machine that had let the first one
    in.
    """

    path = key_path(data_dir, name)
    public = path.with_name(path.name + PUBLIC_SUFFIX)

    if path.exists() and public.exists():
        return path

    if path.exists():
        write_public(path)

        return path

    path.parent.mkdir(parents=True, exist_ok=True, mode=DIR_MODE)
    os.chmod(path.parent, DIR_MODE)

    # No passphrase: the server logs in with nobody there to type
    # one. The file is the server account's alone, as `ssh` demands.
    run_keygen([
        "-q",
        "-t", KEY_TYPE,
        "-N", "",
        "-C", COMMENT_PREFIX + name,
        "-f", str(path),
    ])

    return path


def authorize_command(public: str) -> str:
    """One line to run on the target, as the account that logs in.

    It adds the public half to that account's `authorized_keys`. It
    is for a shell on macOS or Linux, the systems a target can run.
    """

    if not public:
        return ""

    if QUOTE in public:
        return ""

    return AUTHORIZE_COMMAND.format(public=public)


def remove(data_dir: Path | None, name: str) -> bool:
    """Delete both halves of a target's key. True if any was there."""

    try:
        path = key_path(data_dir, name)
    except KeyProblem:
        return False

    removed = False

    for half in (path, path.with_name(path.name + PUBLIC_SUFFIX)):
        try:
            half.unlink()
        except OSError:
            continue

        removed = True

    return removed
