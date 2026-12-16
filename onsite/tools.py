"""The model-facing tool: hand a command to the user to finish."""

from __future__ import annotations

import json
import time
import unicodedata

from . import messages
from .config import ConfigError
from .runtime import Runtime
from .turns import CommandTooLong
from .turns import STATUS_DONE
from .turns import STATUS_SKIPPED
from .turns import Turn
from .turns import WAIT_SECONDS


TOOL_NAME = "your_turn"
TOOLSET = "onsite"

LOOK_EVERY_SECONDS = 0.5

# Letters a person cannot see can make a command read as another one.
PLAIN_CONTROLS = "\n\t"
UNSEEN_KINDS = frozenset({"Cc", "Cf", "Zl", "Zp"})

# Hermes 1.0 hides a plugin's tools until the model searches for them,
# and a search with one word that no tool uses finds nothing. Models
# search for "interactive" and "prompt", so both are in here.
#
# It says "administrator" and not the command's name. Hermes' scan of a
# plugin takes that name, even in a sentence, for a plugin that uses it.
DESCRIPTION = (
    "Hand a command to the user to finish in a terminal on the machine "
    "this chat works on. The Hermes app shows it as a card above the "
    "message box, starting in your terminal's current folder. This "
    "call waits until the user is done and says how it ended. Use it "
    "only for an interactive command, one that stops at a prompt for "
    "something the user has to type: a login, a token, a passphrase, "
    "a one-time code. Your own terminal tool cannot answer those. Do "
    "not use it for a command you can run yourself, or for a decision. "
    "Do not use it when your command itself runs as administrator: run "
    "that yourself, and Hermes asks the user for the administrator "
    "password. A script that asks for that password on the inside does "
    "need it. Never ask for a secret in the chat."
)

SCHEMA = {
    "name": TOOL_NAME,
    "description": DESCRIPTION,
    "parameters": {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The exact shell command.",
            },
            "why": {
                "type": "string",
                "description": "One short sentence for the user: what "
                "they will be asked for.",
            },
        },
        "required": ["command", "why"],
    },
}


def answer(**fields) -> str:
    return json.dumps(fields, ensure_ascii=False)


def has_unseen_letters(command: str) -> bool:
    return any(
        unicodedata.category(letter) in UNSEEN_KINDS
        for letter in command
        if letter not in PLAIN_CONTROLS
    )


def report(turn: Turn) -> str:
    """What the agent is told about a turn it no longer waits for."""

    if turn.status == STATUS_SKIPPED:
        return answer(status="skipped", note=messages.TURN_SKIPPED)

    if turn.status != STATUS_DONE:
        return answer(status="waiting", note=messages.TURN_STILL_OPEN)

    if turn.stopped:
        return answer(
            status="stopped",
            note=messages.TURN_STOPPED,
            output=turn.output or messages.TURN_NOT_SHOWN,
        )

    return answer(
        status="finished",
        exit_code=turn.code,
        output=turn.output or messages.TURN_NOT_SHOWN,
    )


def wait_for(runtime: Runtime, session: str, number: int) -> str:
    from .compat import is_interrupted

    give_up = time.monotonic() + WAIT_SECONDS

    while time.monotonic() < give_up:
        turn = runtime.turns.get(session, number)

        if turn is None:
            return answer(status="skipped", note=messages.TURN_SKIPPED)

        if not turn.is_open:
            return report(turn)

        if is_interrupted():
            break

        time.sleep(LOOK_EVERY_SECONDS)

    left = runtime.turns.stop_waiting(
        session,
        number,
        stopped=is_interrupted(),
    )

    if left is None:
        return answer(status="skipped", note=messages.TURN_SKIPPED)

    return report(left)


def find_place(runtime: Runtime, session_id: str) -> tuple[str, str]:
    """The machine this chat works on, and the folder its terminal is
    in now."""

    from . import compat

    route, _, _ = runtime.locate(
        runtime.load_config(),
        key=compat.environment_key(),
        session_id=session_id,
        cwd=compat.current_session_cwd(),
    )

    return route.target, compat.working_folder() or route.cwd


def why_no_card(runtime: Runtime, session_id: str) -> str:
    """Why this call cannot be shown as a card, or nothing."""

    if session_id in runtime.subagents:
        return messages.NO_CARD_SUBAGENT

    if not runtime.in_use():
        return messages.NO_CARD_OFF

    if not runtime.shown_in_app():
        return messages.NO_CARD_HERE

    if not runtime.app_draws_cards():
        return messages.NO_CARD_APP

    return ""


def build_handler(runtime: Runtime):
    def your_turn(args: dict, **kwargs) -> str:
        from .compat import current_session_id
        from .compat import current_session_key

        command = str(args.get("command") or "").strip()

        if not command:
            return answer(error="`command` is required.")

        if has_unseen_letters(command):
            return answer(error=messages.UNSEEN_LETTERS)

        session_id = str(kwargs.get("session_id") or current_session_id())
        session_key = current_session_key()
        reason = why_no_card(runtime, session_id)

        if reason:
            return answer(status="not_shown", note=reason)

        session = session_key or session_id

        try:
            target, folder = find_place(runtime, session_id)

            turn = runtime.turns.add(
                session,
                command,
                str(args.get("why") or "").strip(),
                target=target,
                cwd=folder,
                ids=(session_key, session_id),
            )
        except (CommandTooLong, ConfigError) as error:
            return answer(error=str(error))

        return wait_for(runtime, session, turn.number)

    return your_turn


def register(ctx, runtime: Runtime) -> None:
    ctx.register_tool(
        TOOL_NAME,
        TOOLSET,
        SCHEMA,
        build_handler(runtime),
        description=DESCRIPTION,
    )
