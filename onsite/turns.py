"""Keep the commands an agent handed to the user to finish.

`your_turn` adds a numbered entry and waits. The desktop app shows it
as a card, where the user starts the command and types what it asks
for. The tool and the app's routes can run in different processes, so
this file is how each learns what the other did.

What the user types is never kept here. What the command printed is
kept only when the user chose to show it to the agent.

This module imports nothing from Hermes.
"""

from __future__ import annotations

import secrets
import time

from dataclasses import asdict
from dataclasses import dataclass
from dataclasses import fields
from dataclasses import replace
from typing import Any
from typing import Callable

from .store import JsonStore


# Not started yet. The card shows Start and Skip.
STATUS_WAITING = "waiting"
# The command is running and the user can type.
STATUS_RUNNING = "running"
# The command is over. The user has not handed back yet.
STATUS_ENDED = "ended"
# Handed back to the agent.
STATUS_DONE = "done"
STATUS_SKIPPED = "skipped"

OPEN_STATUSES = frozenset({STATUS_WAITING, STATUS_RUNNING, STATUS_ENDED})

DEFAULT_BUCKET = "default"
ID_BYTES = 8

# How long the agent waits. Hermes ends a tool call after seven
# minutes, so this is a little less.
WAIT_SECONDS = 390
WAIT_GRACE_SECONDS = 30

MAX_PER_SESSION = 50
MAX_COMMAND_CHARS = 4000
MAX_WHY_CHARS = 400
MAX_OUTPUT_CHARS = 20_000
MAX_AGE_SECONDS = 7 * 24 * 60 * 60


class CommandTooLong(ValueError):
    """A command cut short is another command. The user would read one
    thing on the card and run something else."""


@dataclass(frozen=True)
class Turn:
    number: int
    uid: str
    command: str
    why: str
    target: str
    cwd: str
    at: float
    status: str = STATUS_WAITING
    code: int | None = None
    output: str = ""
    # The user pressed Stop, so the exit code is not the command's own.
    stopped: bool = False
    # The agent has stopped waiting, so it has to be told in the chat.
    late: bool = False

    @property
    def is_open(self) -> bool:
        return self.status in OPEN_STATUSES


TURN_FIELDS = frozenset(field.name for field in fields(Turn))


def turn_from_record(record: Any) -> Turn | None:
    if not isinstance(record, dict):
        return None

    known = {
        name: value
        for name, value in record.items()
        if name in TURN_FIELDS
    }

    try:
        return Turn(**known)
    except TypeError:
        return None


def bucket_matches(key: str, bucket: Any, wanted: str) -> bool:
    if key == wanted:
        return True

    if not isinstance(bucket, dict):
        return False

    return wanted in (bucket.get("ids") or [])


def find_bucket(data: dict[str, Any], wanted: str) -> dict[str, Any] | None:
    for key, bucket in data.items():
        if bucket_matches(key, bucket, wanted):
            return bucket

    return None


def drop_old(data: dict[str, Any], now: float) -> None:
    for key in list(data):
        bucket = data[key]

        if not isinstance(bucket, dict):
            del data[key]
            continue

        if now - float(bucket.get("at") or 0.0) > MAX_AGE_SECONDS:
            del data[key]


def clean_ids(ids: tuple[str, ...]) -> list[str]:
    return sorted({item for item in ids if item})


class Turns:
    def __init__(
        self,
        store: JsonStore,
        clock: Callable[[], float] = time.time,
    ):
        self._store = store
        self._clock = clock

    def add(
        self,
        session: str,
        command: str,
        why: str = "",
        target: str = "",
        cwd: str = "",
        ids: tuple[str, ...] = (),
    ) -> Turn:
        """Store a command and return it with its number.

        `ids` are other names for the same session, such as its id,
        so a caller that knows only one of them still finds the list.
        """

        if len(command) > MAX_COMMAND_CHARS:
            raise CommandTooLong("the command is too long for a card")

        key = session or DEFAULT_BUCKET
        now = self._clock()

        def change(data: dict[str, Any]) -> Turn:
            drop_old(data, now)

            bucket = find_bucket(data, key)

            if bucket is None:
                bucket = {"next": 1, "items": [], "ids": []}
                data[key] = bucket

            turn = Turn(
                number=int(bucket.get("next") or 1),
                uid=secrets.token_hex(ID_BYTES),
                command=command,
                why=why[:MAX_WHY_CHARS],
                target=target,
                cwd=cwd,
                at=now,
            )

            items = list(bucket.get("items") or [])
            items.append(asdict(turn))

            bucket["items"] = items[-MAX_PER_SESSION:]
            bucket["next"] = turn.number + 1
            bucket["at"] = now
            bucket["ids"] = clean_ids((*bucket.get("ids", ()), *ids))

            return turn

        return self._store.update(change)

    def list(self, session: str) -> list[Turn]:
        bucket = find_bucket(self._store.read(), session or DEFAULT_BUCKET)

        if bucket is None:
            return []

        found = (
            turn_from_record(record)
            for record in bucket.get("items") or []
        )

        return [turn for turn in found if turn is not None]

    def get(self, session: str, number: int) -> Turn | None:
        for turn in self.list(session):
            if turn.number == number:
                return turn

        return None

    def _edit(
        self,
        session: str,
        number: int,
        decide: Callable[[Turn], Turn | None],
    ) -> Turn | None:
        """Replace one turn with what `decide` makes of it.

        `decide` sees the turn as it is on disk now. It answers with
        the new one, or with None to leave it. This answers with the
        turn that was written, or with None when nothing was.
        """

        key = session or DEFAULT_BUCKET

        def change(data: dict[str, Any]) -> Turn | None:
            bucket = find_bucket(data, key) or {}

            for index, record in enumerate(bucket.get("items") or []):
                turn = turn_from_record(record)

                if turn is None or turn.number != number:
                    continue

                wanted = decide(turn)

                if wanted is not None:
                    bucket["items"][index] = asdict(wanted)

                return wanted

            return None

        return self._store.update(change)

    def _move(
        self,
        session: str,
        number: int,
        before: str,
        **changes: Any,
    ) -> Turn | None:
        """Change a turn only if it still stands at `before`."""

        def decide(turn: Turn) -> Turn | None:
            if turn.status != before:
                return None

            return replace(turn, **changes)

        return self._edit(session, number, decide)

    def start(self, session: str, number: int) -> Turn | None:
        """Claim a waiting command. None when it is not waiting, so
        two windows that both press Start run it once."""

        return self._move(
            session,
            number,
            STATUS_WAITING,
            status=STATUS_RUNNING,
        )

    def put_back(self, session: str, number: int) -> Turn | None:
        """A claimed command that could not be started waits again."""

        return self._move(
            session,
            number,
            STATUS_RUNNING,
            status=STATUS_WAITING,
        )

    def note_stop(self, session: str, number: int) -> Turn | None:
        """Remember that the user is the one who ended it."""

        return self._move(
            session,
            number,
            STATUS_RUNNING,
            stopped=True,
        )

    def end(self, session: str, number: int, code: int) -> Turn | None:
        return self._move(
            session,
            number,
            STATUS_RUNNING,
            status=STATUS_ENDED,
            code=code,
        )

    def finish(
        self,
        session: str,
        number: int,
        output: str = "",
    ) -> Turn | None:
        """Hand an ended command back to the agent."""

        now = self._clock()

        def decide(turn: Turn) -> Turn | None:
            if turn.status != STATUS_ENDED:
                return None

            # A restart of Hermes ends the wait without a word. By
            # this time no agent can still be waiting.
            over = now - turn.at > WAIT_SECONDS + WAIT_GRACE_SECONDS

            return replace(
                turn,
                status=STATUS_DONE,
                output=output[-MAX_OUTPUT_CHARS:],
                late=turn.late or over,
            )

        return self._edit(session, number, decide)

    def skip(self, session: str, number: int) -> Turn | None:
        def decide(turn: Turn) -> Turn | None:
            if not turn.is_open:
                return None

            return replace(turn, status=STATUS_SKIPPED)

        return self._edit(session, number, decide)

    def stop_waiting(
        self,
        session: str,
        number: int,
        stopped: bool = False,
    ) -> Turn | None:
        """The agent gives up its wait. The answer is the turn as it
        stands after that.

        A command handed back in the meantime is left as it is, so its
        result is not lost. When the user stopped the agent, a card
        nobody has started goes away. A command that is running is the
        user's own, and is left to them.
        """

        def decide(turn: Turn) -> Turn | None:
            if not turn.is_open:
                return turn

            if stopped and turn.status == STATUS_WAITING:
                return replace(turn, status=STATUS_SKIPPED)

            return replace(turn, late=True)

        return self._edit(session, number, decide)
