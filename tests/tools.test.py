"""`your_turn`: when it shows a card, and what the agent hears."""

from __future__ import annotations

import json
import sys
import threading
import time
import types

import pytest

import onsite

from onsite import messages
from onsite import runtime
from onsite import tools


SETTINGS = {
    "default": "mac",
    "targets": {"mac": {"kind": "local"}},
}
CALL = {"command": "sh login.sh", "why": "asks for your token"}


@pytest.fixture
def hermes(monkeypatch):
    """The few things the tool asks Hermes, standing in for it."""

    fake = types.ModuleType("onsite.compat")
    fake.stopped = False
    fake.current_session_id = lambda: "id-1"
    fake.current_session_key = lambda: "key-1"
    fake.current_session_cwd = lambda: ""
    fake.environment_key = lambda: "key-1"
    fake.working_folder = lambda: "/srv/app"
    fake.is_interrupted = lambda: fake.stopped

    monkeypatch.setitem(sys.modules, "onsite.compat", fake)
    monkeypatch.setattr(onsite, "compat", fake, raising=False)
    monkeypatch.setattr(tools, "LOOK_EVERY_SECONDS", 0.01)

    return fake


def build(tmp_path, surface="desktop", app=True, in_use=True):
    built = runtime.Runtime(
        load_settings=lambda: SETTINGS,
        data_dir=tmp_path,
        session=runtime.SessionReader(
            cwd=lambda: "",
            session_id=lambda: "",
            surface=lambda: surface,
        ),
        build_environment=lambda *args: object(),
        backend_selected=lambda: in_use,
    )

    if app:
        built.note_app()

    return built


def call(built, arguments=CALL, session_id="id-1"):
    handler = tools.build_handler(built)

    return json.loads(handler(dict(arguments), session_id=session_id))


def act_on_card(built, act):
    """Do something as the user, once the card is there."""

    def wait_and_act():
        until = time.monotonic() + 5

        while time.monotonic() < until and not built.turns.list("id-1"):
            time.sleep(0.01)

        act(built.turns)

    thread = threading.Thread(target=wait_and_act)
    thread.start()

    return thread


def test_the_agent_waits_and_hears_how_it_ended(tmp_path, hermes):
    built = build(tmp_path)

    def act(turns):
        turns.start("id-1", 1)
        turns.end("id-1", 1, 0)
        turns.finish("id-1", 1)

    act_on_card(built, act)

    said = call(built)

    assert said["status"] == "finished"
    assert said["exit_code"] == 0
    assert said["output"] == messages.TURN_NOT_SHOWN


def test_the_agent_hears_that_the_user_stopped_it(tmp_path, hermes):
    built = build(tmp_path)

    def act(turns):
        turns.start("id-1", 1)
        turns.note_stop("id-1", 1)
        turns.end("id-1", 1, 255)
        turns.finish("id-1", 1)

    act_on_card(built, act)

    said = call(built)

    assert said["status"] == "stopped"
    assert said["note"] == messages.TURN_STOPPED
    assert "exit_code" not in said


def test_the_card_starts_where_the_agents_terminal_is(tmp_path, hermes):
    built = build(tmp_path)

    act_on_card(built, lambda turns: turns.skip("id-1", 1))

    assert call(built)["status"] == "skipped"

    kept = built.turns.get("key-1", 1)

    assert (kept.target, kept.cwd) == ("mac", "/srv/app")


def test_the_agent_gives_up_before_hermes_ends_the_call(
    tmp_path, hermes, monkeypatch,
):
    monkeypatch.setattr(tools, "WAIT_SECONDS", 0.05)

    built = build(tmp_path)
    said = call(built)

    assert said == {"status": "waiting", "note": messages.TURN_STILL_OPEN}
    assert built.turns.get("id-1", 1).late is True


def test_stopping_the_agent_ends_the_wait(tmp_path, hermes):
    hermes.stopped = True

    built = build(tmp_path)

    assert call(built)["status"] == "skipped"


@pytest.mark.parametrize("options, note", [
    ({"surface": "cli"}, messages.NO_CARD_HERE),
    ({"surface": "telegram"}, messages.NO_CARD_HERE),
    ({"app": False}, messages.NO_CARD_APP),
    ({"in_use": False}, messages.NO_CARD_OFF),
])
def test_with_no_card_to_show_the_agent_is_told_at_once(
    tmp_path, hermes, options, note,
):
    built = build(tmp_path, **options)

    assert call(built) == {"status": "not_shown", "note": note}
    assert built.turns.list("id-1") == []


def test_a_subagent_is_told_to_pass_the_command_up(tmp_path, hermes):
    built = build(tmp_path)
    built.subagents.add("child")

    said = call(built, session_id="child")

    assert said["note"] == messages.NO_CARD_SUBAGENT


@pytest.mark.parametrize("command", [
    "echo safe‮; rm -rf x",
    "echo a​b",
    "echo a\x1b[2Kb",
    "echo a\rb",
])
def test_a_command_with_unseen_letters_is_not_shown(
    tmp_path, hermes, command,
):
    said = call(build(tmp_path), {**CALL, "command": command})

    assert said == {"error": messages.UNSEEN_LETTERS}


def test_a_command_over_several_lines_is_fine():
    assert tools.has_unseen_letters("cd x\n\tmake 'é'") is False


def test_an_empty_command_is_refused(tmp_path, hermes):
    assert "error" in call(build(tmp_path), {"command": "  ", "why": ""})


@pytest.mark.parametrize("word", ["interactive", "prompt", "terminal"])
def test_a_model_that_searches_for_the_tool_finds_it(word):
    # Words real models searched with. Hermes 1.0 finds nothing when
    # one of them is in no tool's description.
    assert word in tools.DESCRIPTION
