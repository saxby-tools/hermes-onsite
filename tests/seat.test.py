"""The terminal a card runs in, with real commands on this machine."""

from __future__ import annotations

import os
import time

import pytest

from onsite import config
from onsite import seat


PARSED = config.parse_config({
    "default": "mac",
    "targets": {
        "laptop": {
            "kind": "ssh",
            "host": "laptop.example",
            "user": "dev",
            "port": 2222,
        },
        "mac": {"kind": "local"},
    },
})

PATIENCE_SECONDS = 15


def wait_until(check):
    until = time.monotonic() + PATIENCE_SECONDS

    while time.monotonic() < until:
        if check():
            return

        time.sleep(0.02)

    raise AssertionError("it did not happen in time")


class Run:
    """One command, opened on the local target."""

    def __init__(self, command, folder="/"):
        self.codes = []
        self.seat = seat.Seats(lambda: dict(os.environ)).open(
            "u1",
            PARSED.target("mac"),
            command,
            folder,
            self.codes.append,
        )

    def asked(self, words):
        wait_until(lambda: words in self.seat.text())

    def ended(self):
        wait_until(lambda: self.codes)

        return self.codes[0]


def test_a_command_runs_in_its_folder(tmp_path):
    run = Run("pwd", str(tmp_path))

    assert run.ended() == 0
    assert run.seat.text().strip().endswith(tmp_path.name)


def test_a_folder_that_is_gone_runs_nothing():
    run = Run("echo ran", "/no/such/folder")

    assert run.ended() == 1
    assert "ran" not in run.seat.text()
    assert "/no/such/folder" in run.seat.text()


def test_a_hidden_answer_is_read_and_never_shown():
    # Echo goes off before the question, as `sudo` and `ssh` do it. The
    # other way round, an answer sent at once can land in between.
    run = Run(
        "stty -echo; printf 'Token: '; read -r t; stty echo; "
        "echo; echo \"length ${#t}\"",
    )

    run.asked("Token: ")

    assert seat.hides_answer(run.seat.text()) is True
    assert run.seat.answer("s3cret") is True
    assert run.ended() == 0
    assert "length 6" in run.seat.text()
    assert "s3cret" not in run.seat.text()


def test_a_command_that_asks_the_terminal_itself_is_answered():
    # `sudo` and `ssh` ask this way, not on standard input.
    run = Run("sh -c 'printf \"Code: \" >/dev/tty; read c </dev/tty; exit 7'")

    run.asked("Code: ")
    run.seat.answer("1")

    assert run.ended() == 7


def test_stop_ends_a_command_that_ignores_ctrl_c(monkeypatch):
    monkeypatch.setattr(seat, "STOP_GRACE_SECONDS", 0.2)

    run = Run("trap '' INT; echo up; while :; do sleep 0.1; done")

    run.asked("up")
    run.seat.stop()

    assert run.ended() > seat.SIGNAL_BASE


def test_a_job_left_behind_does_not_hold_the_card_open():
    run = Run("sleep 30 & echo over")

    started = time.monotonic()

    assert run.ended() == 0
    assert time.monotonic() - started < 10
    assert "over" in run.seat.text()


def test_nothing_is_typed_at_a_command_that_is_over():
    run = Run("true")

    run.ended()

    assert run.seat.answer("late") is False


def test_start_up_noise_is_not_shown():
    noisy = seat.Seat(
        ["sh", "-c", "echo hello from bashrc; printf '\\036'; echo mine"],
        dict(os.environ),
        lambda code: None,
    )

    wait_until(lambda: not noisy.live)

    assert noisy.text() == "mine\n"


def test_a_machine_that_was_never_reached_says_why():
    refused = seat.Seat(
        ["sh", "-c", "echo Permission denied; exit 255"],
        dict(os.environ),
        lambda code: None,
    )

    wait_until(lambda: not refused.live)

    assert "Permission denied" in refused.text()


def test_another_machine_is_reached_over_ssh_with_a_terminal():
    arguments = seat.build_arguments(PARSED.target("laptop"), "exec true")

    assert arguments[:2] == ["ssh", "-tt"]
    assert "dev@laptop.example" in arguments
    assert arguments[arguments.index("-p") + 1] == "2222"
    assert "EscapeChar=none" in arguments


@pytest.mark.parametrize("folder, said", [
    ("~", 'cd "$HOME"'),
    ("", 'cd "$HOME"'),
    ("~/my app", "cd \"$HOME\"/'my app'"),
    ("/srv/it's", "cd '/srv/it'\"'\"'s'"),
])
def test_a_folder_is_quoted_and_home_is_not(folder, said):
    assert seat.build_change_folder(folder) == said


@pytest.mark.parametrize("raw, seen", [
    (b"\x1b[31mred\x1b[0m\r\n", "red\n"),
    (b"10%\r50%\r100%\r\n", "100%\n"),
    (b"\x1b]0;title\x07done", "done"),
])
def test_text_is_shown_as_a_person_would_see_it(raw, seen):
    assert seat.readable(raw) == seen


@pytest.mark.parametrize("text, hidden", [
    ("", True),
    ("[sudo] password for dev: ", True),
    ("Enter passphrase for key '/x': ", True),
    ("Verification code: ", True),
    ("Version to release [0.5.0]: ", False),
    ("Password accepted.\nContinue? ", False),
])
def test_an_answer_is_hidden_when_it_may_be_a_secret(text, hidden):
    assert seat.hides_answer(text) is hidden
