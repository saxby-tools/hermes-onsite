"""Pins survive a restart and stay per session."""

from __future__ import annotations

import subprocess
import sys

from onsite import pins
from onsite import store


class FakeClock:
    def __init__(self):
        self.now = 5000.0

    def __call__(self) -> float:
        return self.now


def test_a_missing_file_reads_as_empty(tmp_path):
    assert store.JsonStore(tmp_path / "none.json").read() == {}


def test_a_corrupt_file_reads_as_empty(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json")

    assert store.JsonStore(path).read() == {}


def test_a_write_is_private_and_leaves_no_temp_file(tmp_path):
    path = tmp_path / "nested" / "data.json"

    store.JsonStore(path).update(lambda data: data.update(a=1))

    assert store.JsonStore(path).read() == {"a": 1}
    assert path.stat().st_mode & 0o777 == store.FILE_MODE
    assert sorted(item.name for item in path.parent.iterdir()) == [
        "data.json",
        "data.json.lock",
    ]


def test_a_session_pin_outlives_the_process(tmp_path):
    path = tmp_path / "pins.json"
    first = pins.Pins(store.JsonStore(path))

    first.set("session:abc", "laptop", pins.SOURCE_ROUTE, "/work", "id-1")

    second = pins.Pins(store.JsonStore(path))
    pin = second.get("session:abc")

    assert pin.target == "laptop"
    assert pin.is_override is False
    assert second.find("id-1").target == "laptop"


def test_a_sessionless_pin_is_never_written(tmp_path):
    path = tmp_path / "pins.json"
    first = pins.Pins(store.JsonStore(path))

    first.set("default", "laptop", pins.SOURCE_OVERRIDE)

    assert first.get("default").target == "laptop"
    assert pins.Pins(store.JsonStore(path)).get("default") is None
    assert not path.exists()


def test_clearing_a_pin_removes_it(tmp_path):
    kept = pins.Pins(store.JsonStore(tmp_path / "pins.json"))

    kept.set("session:abc", "laptop", pins.SOURCE_OVERRIDE)

    assert kept.clear("session:abc") is True
    assert kept.get("session:abc") is None
    assert kept.clear("session:abc") is False


def test_old_pins_are_dropped_on_the_next_write(tmp_path):
    clock = FakeClock()
    kept = pins.Pins(store.JsonStore(tmp_path / "pins.json"), clock)

    kept.set("session:old", "laptop", pins.SOURCE_ROUTE)
    clock.now += pins.MAX_AGE_SECONDS + 1
    kept.set("session:new", "mac", pins.SOURCE_ROUTE)

    assert kept.get("session:old") is None
    assert kept.get("session:new").target == "mac"


def test_a_folder_is_found_by_any_name_it_was_noted_under(tmp_path):
    path = tmp_path / "folders.json"
    kept = pins.Folders(store.JsonStore(path))

    kept.note("/home/dev/app", "session:a", "id-1", "")

    again = pins.Folders(store.JsonStore(path))

    assert again.find("id-1") == "/home/dev/app"
    assert again.find("", "session:a") == "/home/dev/app"
    assert again.find("id-9") == ""


def test_an_empty_folder_is_not_noted(tmp_path):
    path = tmp_path / "folders.json"

    pins.Folders(store.JsonStore(path)).note("", "id-1")

    assert not path.exists()


# Loads the store by its path, as it needs nothing else of the plugin,
# and counts up in a file that others are counting up in too.
COUNT_UP = """
import importlib.util, pathlib, sys

spec = importlib.util.spec_from_file_location("store", sys.argv[1])
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)

kept = store.JsonStore(pathlib.Path(sys.argv[2]))

for _ in range(50):
    kept.update(lambda data: data.update(n=data.get("n", 0) + 1))
"""


def test_processes_that_write_at_once_lose_nothing(tmp_path):
    path = tmp_path / "shared.json"

    children = [
        subprocess.Popen(
            [sys.executable, "-c", COUNT_UP, store.__file__, str(path)],
        )
        for _ in range(4)
    ]

    assert [child.wait() for child in children] == [0, 0, 0, 0]
    assert store.JsonStore(path).read() == {"n": 200}
