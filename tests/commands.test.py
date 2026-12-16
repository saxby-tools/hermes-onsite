"""The slash commands, without Hermes."""

from __future__ import annotations

import pytest

from onsite import commands


@pytest.mark.parametrize("leaving", [EOFError, KeyboardInterrupt])
def test_leaving_the_questions_writes_nothing(
    monkeypatch, capsys, leaving,
):
    def walk_away(args):
        raise leaving()

    monkeypatch.setattr(commands, "gather_settings", walk_away)

    code = commands.cli_init(None, None)

    assert code == commands.EXIT_USAGE
    assert commands.INIT_STOPPED in capsys.readouterr().out
