"""Commands handed to the user: numbers, states and a late agent."""

from __future__ import annotations

import pytest

from onsite import store
from onsite import turns


class FakeClock:
    def __init__(self):
        self.now = 5000.0

    def __call__(self) -> float:
        return self.now


def build(tmp_path, clock=None):
    return turns.Turns(
        store.JsonStore(tmp_path / "turns.json"),
        clock or FakeClock(),
    )


def test_turns_count_up_per_session(tmp_path):
    kept = build(tmp_path)

    assert kept.add("a", "one").number == 1
    assert kept.add("a", "two").number == 2
    assert kept.add("b", "three").number == 1


def test_a_turn_is_found_by_the_sessions_other_name(tmp_path):
    kept = build(tmp_path)

    kept.add("key", "one", ids=("key", "id-1"))

    assert kept.get("id-1", 1).command == "one"


def test_a_long_command_is_refused_and_not_cut_short(tmp_path):
    with pytest.raises(turns.CommandTooLong):
        build(tmp_path).add("a", "x" * (turns.MAX_COMMAND_CHARS + 1))


def test_only_the_newest_turns_are_kept(tmp_path):
    kept = build(tmp_path)

    for index in range(turns.MAX_PER_SESSION + 5):
        kept.add("a", f"echo {index}")

    listed = kept.list("a")

    assert len(listed) == turns.MAX_PER_SESSION
    assert listed[-1].number == turns.MAX_PER_SESSION + 5


def test_a_turn_goes_from_waiting_to_done(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")

    assert kept.start("a", 1).status == turns.STATUS_RUNNING
    assert kept.end("a", 1, 3).code == 3

    done = kept.finish("a", 1, "said")

    assert (done.status, done.code, done.output) == ("done", 3, "said")
    assert done.late is False


def test_a_turn_is_started_once(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")
    kept.start("a", 1)

    assert kept.start("a", 1) is None


def test_a_skipped_turn_cannot_be_started(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")
    kept.skip("a", 1)

    assert kept.start("a", 1) is None
    assert kept.skip("a", 1) is None


def test_a_result_that_lands_as_the_agent_gives_up_is_not_lost(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")
    kept.start("a", 1)
    kept.end("a", 1, 0)
    kept.finish("a", 1)

    assert kept.stop_waiting("a", 1).status == turns.STATUS_DONE


def test_stopping_the_agent_takes_away_a_card_nobody_started(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")

    assert kept.stop_waiting("a", 1, stopped=True).status == "skipped"


def test_stopping_the_agent_leaves_a_running_command_alone(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")
    kept.start("a", 1)

    left = kept.stop_waiting("a", 1, stopped=True)

    assert (left.status, left.late) == ("running", True)


def test_a_wait_cut_off_by_a_restart_still_ends_in_a_message(tmp_path):
    clock = FakeClock()
    kept = build(tmp_path, clock)
    kept.add("a", "one")
    kept.start("a", 1)
    kept.end("a", 1, 0)

    clock.now += turns.WAIT_SECONDS + turns.WAIT_GRACE_SECONDS + 1

    assert kept.finish("a", 1).late is True


def test_a_record_this_version_does_not_know_is_left_out(tmp_path):
    kept = build(tmp_path)
    kept.add("a", "one")

    path = tmp_path / "turns.json"
    store.JsonStore(path).update(
        lambda data: data["a"]["items"].append({"number": 2}),
    )

    assert [turn.number for turn in kept.list("a")] == [1]
