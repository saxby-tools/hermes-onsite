"""What the desktop half is told about a session."""

from __future__ import annotations

import pytest

from onsite import api
from onsite import health
from onsite import mounts
from onsite import runtime
from onsite import seat


SETTINGS = {
    "default": "mac",
    "targets": {
        "laptop": {
            "kind": "ssh",
            "host": "laptop.example",
            "user": "dev",
            "prefixes": ["/home/dev/"],
        },
        "mac": {"kind": "local"},
    },
}


@pytest.fixture(autouse=True)
def mount_asks(monkeypatch):
    """Stand in for the mount. A list of machines asks for each one's
    disk, and a test must never start a real mount to answer."""

    asked = []

    def fake_ensure(spec, mount_root, data_dir, system=None):
        asked.append(spec.name)

        return mounts.Mounted(mount_root, "/home/dev")

    monkeypatch.setattr(mounts, "ensure", fake_ensure)

    return asked


def build(tmp_path, settings=SETTINGS, laptop_up=True):
    session = runtime.SessionReader(cwd=lambda: "", session_id=lambda: "")

    built = runtime.Runtime(
        load_settings=lambda: settings,
        data_dir=tmp_path,
        session=session,
        build_environment=lambda *args: object(),
    )

    if settings is not SETTINGS:
        return built

    spec = built.load_config().target("laptop")
    detail = "" if laptop_up else "connection refused"

    built._gates[
        (spec.name, spec.kind, spec.host, spec.user, spec.port)
    ] = health.Gate(
        spec,
        probe=lambda target: health.ProbeResult(laptop_up, detail, 12),
    )

    return built


def test_status_routes_by_the_folder_the_app_sends(tmp_path):
    payload = api.status_payload(build(tmp_path), {"cwd": "/home/dev/app"})

    assert payload["ok"] is True
    assert payload["target"] == "laptop"
    assert payload["connected"] is True
    assert payload["api_version"] == api.API_VERSION


def test_status_reports_a_dead_target(tmp_path):
    payload = api.status_payload(
        build(tmp_path, laptop_up=False),
        {"cwd": "/home/dev/app"},
    )

    assert payload["connected"] is False
    assert payload["detail"] == "connection refused"


def test_status_lists_every_target_when_asked(tmp_path):
    payload = api.status_payload(
        build(tmp_path),
        {"cwd": "/tmp"},
        with_targets=True,
    )

    assert [row["name"] for row in payload["rows"]] == ["laptop", "mac"]
    assert payload["rows"][1]["default"] is True


def test_a_session_under_a_mount_gets_its_mount_back(tmp_path, mount_asks):
    folder = mounts.default_root(tmp_path, "laptop") / "home" / "dev" / "app"
    payload = api.status_payload(
        build(tmp_path),
        {"cwd": str(folder), "rows": False},
        with_targets=False,
    )

    assert payload["reason"] == "mount"
    assert payload["cwd"] == "/home/dev/app"
    assert payload["mount_error"] == ""
    assert mount_asks == ["laptop"]


def test_a_mount_that_fails_is_named_in_the_status(tmp_path, monkeypatch):
    def refuse(spec, mount_root, data_dir, system=None):
        raise mounts.MountError("this server has no `sshfs`")

    monkeypatch.setattr(mounts, "ensure", refuse)

    payload = api.status_payload(
        build(tmp_path),
        {"cwd": str(mounts.default_root(tmp_path, "laptop") / "srv")},
        with_targets=False,
    )

    assert payload["ok"] is True
    assert payload["mount_error"] == "this server has no `sshfs`"


def test_a_started_session_under_a_mount_gets_it_back_too(
    tmp_path,
    mount_asks,
):
    """After its first message a session is routed by where it
    started. Its folder is still on the mount."""

    built = build(tmp_path)
    folder = mounts.default_root(tmp_path, "laptop") / "home" / "dev" / "app"

    built.pins.set(
        "session:key-1",
        "laptop",
        runtime.SOURCE_ROUTE,
        "/home/dev/app",
        "id-1",
    )

    payload = api.status_payload(
        built,
        {"cwd": str(folder), "session_ids": ["id-1"]},
        with_targets=False,
    )

    assert payload["reason"] != "mount"
    assert payload["target"] == "laptop"
    assert mount_asks == ["laptop"]


def test_a_target_that_is_away_is_not_asked_to_mount(tmp_path, mount_asks):
    folder = mounts.default_root(tmp_path, "laptop") / "home" / "dev" / "app"
    payload = api.status_payload(
        build(tmp_path, laptop_up=False),
        {"cwd": str(folder), "rows": True},
        with_targets=True,
    )

    assert payload["connected"] is False
    assert payload["mount_error"] == ""
    assert payload["rows"][0]["mount_error"] == ""
    assert mount_asks == []


def test_a_fault_of_set_up_is_still_said_while_the_target_is_away(
    tmp_path,
    monkeypatch,
):
    def refuse(spec, mount_root, data_dir, system=None):
        raise mounts.MountError("this server has no `sshfs`")

    monkeypatch.setattr(mounts, "ensure", refuse)

    built = build(tmp_path, laptop_up=False)
    spec = built.load_config().target("laptop")

    with pytest.raises(mounts.MountError):
        built.mount(spec)

    payload = api.status_payload(
        built,
        {"cwd": f"{spec.mount}/home/dev", "rows": True},
        with_targets=True,
    )

    assert payload["mount_error"] == "this server has no `sshfs`"
    assert payload["rows"][0]["mount_error"] == "this server has no `sshfs`"


def saving_runtime(tmp_path, monkeypatch):
    """A runtime whose settings can be saved, and the mounts it was
    asked to take down."""

    store = {
        "default": "mac",
        "targets": {
            "laptop": {
                "kind": "ssh",
                "host": "laptop.example",
                "user": "dev",
                "mount": "/mnt/old/laptop",
            },
            "mac": {"kind": "local"},
        },
    }
    stopped = []
    session = runtime.SessionReader(cwd=lambda: "", session_id=lambda: "")

    built = runtime.Runtime(
        load_settings=lambda: store,
        data_dir=tmp_path,
        session=session,
        build_environment=lambda *args: object(),
        save_settings=lambda new: store.update(new),
    )

    monkeypatch.setattr(
        mounts,
        "stop",
        lambda spec, root, data_dir, system=None: stopped.append(str(root)),
    )

    return built, store, stopped


def test_a_new_mount_place_takes_the_old_mount_down(tmp_path, monkeypatch):
    built, store, stopped = saving_runtime(tmp_path, monkeypatch)
    target = {**store["targets"]["laptop"], "mount": "/mnt/new/laptop"}

    answer = api.save_target_payload(built, {"name": "laptop", "target": target})

    assert answer["ok"] is True
    assert stopped == ["/mnt/old/laptop"]


def test_a_save_that_keeps_the_mount_place_leaves_the_mount_up(
    tmp_path,
    monkeypatch,
):
    built, store, stopped = saving_runtime(tmp_path, monkeypatch)
    target = {**store["targets"]["laptop"], "user": "other"}

    api.save_target_payload(built, {"name": "laptop", "target": target})

    assert stopped == []


def test_removing_a_machine_takes_its_mount_down(tmp_path, monkeypatch):
    built, store, stopped = saving_runtime(tmp_path, monkeypatch)

    answer = api.remove_target_payload(built, {"name": "laptop"})

    assert answer["ok"] is True
    assert stopped == ["/mnt/old/laptop"]


def test_a_folder_beside_a_mount_is_not_on_it(tmp_path):
    built = build(tmp_path)
    spec = built.load_config().target("laptop")

    assert api.under_mount(spec.mount, spec) is True
    assert api.under_mount(f"{spec.mount}/home/dev", spec) is True
    assert api.under_mount(f"{spec.mount}-old/home", spec) is False
    assert api.under_mount("", spec) is False


def test_a_session_elsewhere_mounts_nothing(tmp_path, mount_asks):
    payload = api.status_payload(
        build(tmp_path),
        {"cwd": "/home/dev/app"},
        with_targets=False,
    )

    assert payload["reason"] == "prefix"
    assert payload["mount_error"] == ""
    assert mount_asks == []


def count_probes(built):
    """Count the probes of the laptop from here on."""

    seen = []
    spec = built.load_config().target("laptop")

    built._gates[
        (spec.name, spec.kind, spec.host, spec.user, spec.port)
    ] = health.Gate(
        spec,
        probe=lambda target: (
            seen.append(target.name)
            or health.ProbeResult(True, "", 12)
        ),
    )

    return seen


def test_listing_the_targets_does_not_probe_the_session_target_twice(
    tmp_path,
):
    built = build(tmp_path)
    seen = count_probes(built)

    payload = api.status_payload(
        built,
        {"cwd": "/home/dev/app"},
        with_targets=True,
    )

    assert payload["target"] == "laptop"
    assert payload["rows"][0]["connected"] is True
    assert payload["rows"][0]["latency_ms"] == 12
    assert seen == ["laptop"]


def test_a_status_without_rows_probes_only_the_session_target(tmp_path):
    built = build(tmp_path)
    seen = count_probes(built)

    payload = api.status_payload(built, {"cwd": "/tmp"}, with_targets=False)

    assert payload["target"] == "mac"
    assert "rows" not in payload
    assert seen == []


def test_no_target_is_named_or_probed_when_another_backend_is_selected(
    tmp_path,
):
    session = runtime.SessionReader(cwd=lambda: "", session_id=lambda: "")
    probes = []

    built = runtime.Runtime(
        load_settings=lambda: SETTINGS,
        data_dir=tmp_path,
        session=session,
        build_environment=lambda *args: object(),
        backend_selected=lambda: False,
    )

    spec = built.load_config().target("laptop")

    built._gates[
        (spec.name, spec.kind, spec.host, spec.user, spec.port)
    ] = health.Gate(
        spec,
        probe=lambda target: (
            probes.append(target.name)
            or health.ProbeResult(True, "", 12)
        ),
    )

    payload = api.status_payload(
        built,
        {"cwd": "/home/dev/app"},
        with_targets=True,
    )

    assert payload["ok"] is False
    assert "terminal.backend onsite" in payload["error"]
    assert "target" not in payload
    assert probes == []


def test_an_off_profile_says_it_is_off_and_whether_it_can_go_on(tmp_path):
    session = runtime.SessionReader(cwd=lambda: "", session_id=lambda: "")

    built = runtime.Runtime(
        load_settings=lambda: SETTINGS,
        data_dir=tmp_path,
        session=session,
        build_environment=lambda *args: object(),
        backend_selected=lambda: False,
        backend_name=lambda: "docker",
    )

    payload = api.status_payload(built, {})

    assert payload["state"] == api.STATE_OFF
    assert payload["can_turn_on"] is True
    assert payload["backend"] == "docker"


def test_a_profile_with_no_machine_is_empty_not_off(tmp_path):
    session = runtime.SessionReader(cwd=lambda: "", session_id=lambda: "")

    built = runtime.Runtime(
        load_settings=lambda: None,
        data_dir=tmp_path,
        session=session,
        build_environment=lambda *args: object(),
        backend_selected=lambda: False,
    )

    payload = api.status_payload(built, {})

    assert payload["ok"] is False
    assert payload["state"] == api.STATE_EMPTY
    assert "No machine is set up yet" in payload["error"]


def test_a_working_session_is_in_the_on_state(tmp_path):
    payload = api.status_payload(build(tmp_path), {"cwd": "/home/dev/app"})

    assert payload["state"] == api.STATE_ON


def test_settings_that_do_not_parse_are_broken_not_empty(tmp_path):
    broken = {"default": "nope", "targets": {"mac": {"kind": "local"}}}

    payload = api.status_payload(build(tmp_path, broken), {})

    assert payload["ok"] is False
    assert payload["state"] == api.STATE_BROKEN


def test_a_runtime_with_nobody_to_ask_counts_as_in_use(tmp_path):
    assert build(tmp_path).in_use() is True


def test_rows_are_listed_unless_the_caller_declines_them():
    assert api.wants_rows(None) is True
    assert api.wants_rows({}) is True
    assert api.wants_rows({"rows": True}) is True
    assert api.wants_rows({"rows": "no"}) is True
    assert api.wants_rows({"rows": False}) is False


def test_status_follows_an_override_found_by_any_session_id(tmp_path):
    built = build(tmp_path)
    built.switch("session:a", "mac", "/home/dev/app", "stored-id")

    payload = api.status_payload(built, {
        "cwd": "/home/dev/app",
        "session_ids": ["runtime-id", "stored-id"],
    })

    assert payload["target"] == "mac"
    assert payload["pinned"] is True


def test_status_survives_a_junk_body(tmp_path):
    for body in (None, [], "text", {"cwd": 7, "session_ids": "x"}):
        payload = api.status_payload(build(tmp_path), body)

        assert payload["ok"] is True
        assert payload["target"] == "mac"


def test_status_passes_broken_settings_through(tmp_path):
    payload = api.status_payload(build(tmp_path, settings=None), {})

    assert payload["ok"] is False
    assert "hermes onsite init" in payload["error"]


# ---- commands handed to the user ---------------------------------------


class FakeSeat:
    """A terminal that records what it is told."""

    def __init__(self):
        self.live = True
        self.started = True
        self.typed = []
        self.stopped = False
        self.shows = "Registry token: "

    def text(self):
        return self.shows

    def answer(self, words):
        self.typed.append(words)

        return self.live

    def stop(self):
        self.stopped = True


class FakeSeats:
    def __init__(self, error=None):
        self.error = error
        self.opened = []
        self.seats = {}

    def open(self, uid, spec, command, folder, on_end):
        if self.error is not None:
            raise self.error

        self.opened.append((spec.name, command, folder))
        self.seats[uid] = FakeSeat()
        self.end = on_end

    def get(self, uid):
        return self.seats.get(uid)

    def close(self, uid):
        self.seats.pop(uid, None)


ASK = {"number": 1, "session_ids": ["nope", "id-1"]}


def with_turn(tmp_path, error=None, **options):
    built = build(tmp_path, **options)
    built.seats = FakeSeats(error)
    built.turns.add(
        "session:a",
        "sh login.sh",
        "asks for your token",
        target="laptop",
        cwd="/home/dev/app",
        ids=("id-1",),
    )

    return built


def test_turns_are_found_by_any_session_id(tmp_path):
    payload = api.turns_payload(with_turn(tmp_path), ASK)

    assert payload["items"] == [{
        "number": 1,
        "command": "sh login.sh",
        "why": "asks for your token",
        "status": "waiting",
        "code": None,
        "stopped": False,
        "label": "laptop",
        "cwd": "/home/dev/app",
    }]


def test_no_session_means_no_turns(tmp_path):
    assert api.turns_payload(build(tmp_path), {})["items"] == []
    assert api.turns_payload(build(tmp_path), None)["items"] == []


def test_an_app_that_asks_for_its_cards_is_remembered(tmp_path):
    built = build(tmp_path)

    assert built.app_draws_cards() is False

    api.turns_payload(built, {})

    assert built.app_draws_cards() is True


def test_start_runs_the_command_where_the_chat_is(tmp_path):
    built = with_turn(tmp_path)

    assert api.start_turn_payload(built, ASK)["ok"] is True
    assert built.seats.opened == [("laptop", "sh login.sh", "/home/dev/app")]
    assert built.turns.get("id-1", 1).status == "running"


def test_a_second_start_runs_nothing(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)

    assert api.start_turn_payload(built, ASK)["ok"] is False
    assert len(built.seats.opened) == 1


def test_a_sleeping_machine_leaves_the_card_to_try_again(tmp_path):
    built = with_turn(tmp_path, laptop_up=False)
    payload = api.start_turn_payload(built, ASK)

    assert "may be asleep" in payload["error"]
    assert built.seats.opened == []
    assert built.turns.get("id-1", 1).status == "waiting"


def test_a_terminal_that_will_not_open_leaves_the_card_too(tmp_path):
    built = with_turn(tmp_path, error=seat.SeatError("no terminal"))
    payload = api.start_turn_payload(built, ASK)

    assert payload["error"] == "no terminal"
    assert built.turns.get("id-1", 1).status == "waiting"


def test_what_is_typed_reaches_the_command_and_no_file(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)

    payload = api.type_turn_payload(built, {**ASK, "text": "s3cret-value"})
    uid = built.turns.get("id-1", 1).uid

    assert payload == {"ok": True, "api_version": api.API_VERSION}
    assert built.seats.get(uid).typed == ["s3cret-value"]

    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert "s3cret-value" not in path.read_text()


def test_the_card_hides_the_answer_to_a_secret(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)

    payload = api.look_turn_payload(built, ASK)

    assert payload["text"] == "Registry token: "
    assert payload["hidden"] is True
    assert payload["ready"] is True
    assert payload["lost"] is False


def test_a_command_cut_off_by_a_restart_says_so(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)
    built.seats = FakeSeats()

    assert api.look_turn_payload(built, ASK)["lost"] is True


def finish(built, **more):
    api.start_turn_payload(built, ASK)
    built.seats.end(0)

    return api.finish_turn_payload(built, {**ASK, **more})


def test_the_agent_is_not_shown_the_output_unasked(tmp_path):
    built = with_turn(tmp_path)

    assert finish(built)["say"] == ""

    done = built.turns.get("id-1", 1)

    assert (done.status, done.code, done.output) == ("done", 0, "")


def test_the_agent_is_shown_the_output_when_the_user_says_so(tmp_path):
    built = with_turn(tmp_path)

    finish(built, share=True)

    assert built.turns.get("id-1", 1).output == "Registry token:"


def test_an_agent_that_stopped_waiting_is_told_in_the_chat(tmp_path):
    built = with_turn(tmp_path)

    built.turns.stop_waiting("id-1", 1)

    assert "exit code 0" in finish(built)["say"]


def test_a_running_command_cannot_be_handed_back(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)

    assert api.finish_turn_payload(built, ASK)["ok"] is False


def test_stop_is_remembered_as_the_users_doing(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)
    api.stop_turn_payload(built, ASK)
    built.seats.end(130)

    assert api.look_turn_payload(built, ASK)["stopped"] is True

    api.finish_turn_payload(built, ASK)

    done = built.turns.get("id-1", 1)

    assert (done.status, done.stopped) == ("done", True)


def test_skip_ends_the_wait_and_the_command(tmp_path):
    built = with_turn(tmp_path)

    api.start_turn_payload(built, ASK)
    api.skip_turn_payload(built, ASK)

    assert built.turns.get("id-1", 1).status == "skipped"
    assert built.seats.seats == {}


TURN_ROUTES = [
    api.start_turn_payload,
    api.look_turn_payload,
    api.type_turn_payload,
    api.stop_turn_payload,
    api.skip_turn_payload,
    api.finish_turn_payload,
]


@pytest.mark.parametrize("route", TURN_ROUTES)
def test_another_chats_command_is_not_found(tmp_path, route):
    payload = route(
        with_turn(tmp_path),
        {"number": 1, "session_ids": ["someone-else"]},
    )

    assert payload["ok"] is False
    assert "no command #1" in payload["error"]


@pytest.mark.parametrize("route", TURN_ROUTES)
@pytest.mark.parametrize("body", [
    None,
    {},
    {"number": "1", "session_ids": ["id-1"]},
    {"number": True, "session_ids": ["id-1"]},
    {"number": 0, "session_ids": ["id-1"]},
    {"number": 1.0, "session_ids": ["id-1"]},
])
def test_a_command_has_to_be_named_by_its_number(tmp_path, route, body):
    payload = route(with_turn(tmp_path), body)

    assert payload["ok"] is False
    assert "by its number" in payload["error"]


class Switchboard:
    """A profile's terminal backend, standing in for Hermes' settings."""

    def __init__(self, name=""):
        self.name = name
        self.asked = []

    def select(self, name):
        self.asked.append(name)
        self.name = name


def fresh_runtime(tmp_path, board, store=None):
    """A runtime for a profile set up from the app: settings that can
    be saved, and a backend that can be read and switched."""

    store = {} if store is None else store
    session = runtime.SessionReader(cwd=lambda: "", session_id=lambda: "")

    built = runtime.Runtime(
        load_settings=lambda: store or None,
        data_dir=tmp_path,
        session=session,
        build_environment=lambda *args: object(),
        save_settings=lambda new: (store.clear(), store.update(new)),
        backend_selected=lambda: board.name == "onsite",
        backend_name=lambda: board.name,
        select_backend=board.select,
    )

    return built, store


LAPTOP = {"kind": "ssh", "host": "laptop.example", "user": "dev"}


def test_the_first_machine_brings_the_server_with_it_as_the_default(
    tmp_path,
):
    built, store = fresh_runtime(tmp_path, Switchboard())

    answer = api.save_target_payload(
        built,
        {"name": "laptop", "target": LAPTOP},
    )

    assert answer["ok"] is True
    assert answer["saved"] == "laptop"
    assert answer["added"] == "server"
    assert store["default"] == "server"
    assert store["targets"]["server"] == {"kind": "local"}


def test_a_first_machine_asked_to_be_the_default_stands_alone(tmp_path):
    built, store = fresh_runtime(tmp_path, Switchboard())

    answer = api.save_target_payload(
        built,
        {"name": "laptop", "target": LAPTOP, "default": True},
    )

    assert answer["added"] == ""
    assert store["default"] == "laptop"
    assert list(store["targets"]) == ["laptop"]


def test_a_first_machine_that_is_the_server_brings_no_second(tmp_path):
    built, store = fresh_runtime(tmp_path, Switchboard())

    answer = api.save_target_payload(
        built,
        {"name": "home", "target": {"kind": "local"}},
    )

    assert answer["added"] == ""
    assert store["default"] == "home"


def test_a_machine_named_server_does_not_lose_its_name(tmp_path):
    built, store = fresh_runtime(tmp_path, Switchboard())

    answer = api.save_target_payload(
        built,
        {"name": "server", "target": LAPTOP},
    )

    assert answer["added"] == "hermes-server"
    assert store["targets"]["server"]["kind"] == "ssh"
    assert store["default"] == "hermes-server"


def test_a_second_machine_adds_nothing_and_moves_no_default(tmp_path):
    board = Switchboard()
    built, store = fresh_runtime(tmp_path, board)

    api.save_target_payload(built, {"name": "laptop", "target": LAPTOP})

    answer = api.save_target_payload(
        built,
        {"name": "desk", "target": {**LAPTOP, "host": "desk.example"}},
    )

    assert answer["added"] == ""
    assert store["default"] == "server"
    assert sorted(store["targets"]) == ["desk", "laptop", "server"]


def test_saving_the_first_machine_turns_onsite_on(tmp_path):
    board = Switchboard()
    built, _ = fresh_runtime(tmp_path, board)

    answer = api.save_target_payload(
        built,
        {"name": "laptop", "target": LAPTOP},
    )

    assert answer["turned_on"] is True
    assert answer["in_use"] is True
    assert board.asked == ["onsite"]


def test_a_backend_somebody_chose_is_not_taken_from_them(tmp_path):
    board = Switchboard("docker")
    built, _ = fresh_runtime(tmp_path, board)

    answer = api.save_target_payload(
        built,
        {"name": "laptop", "target": LAPTOP},
    )

    assert answer["turned_on"] is False
    assert answer["in_use"] is False
    assert answer["backend"] == "docker"
    assert board.asked == []


def test_a_save_that_is_refused_switches_nothing(tmp_path):
    board = Switchboard()
    built, store = fresh_runtime(tmp_path, board)

    answer = api.save_target_payload(
        built,
        {"name": "laptop", "target": {"kind": "ssh"}},
    )

    assert answer["ok"] is False
    assert board.asked == []
    assert store == {}


def test_onsite_is_turned_on_and_off_by_request(tmp_path):
    board = Switchboard("local")
    built, _ = fresh_runtime(tmp_path, board, dict(SETTINGS))

    on = api.use_payload(built, {"on": True})
    off = api.use_payload(built, {"on": False})

    assert on == {
        "ok": True,
        "api_version": api.API_VERSION,
        "in_use": True,
        "backend": "onsite",
    }
    assert off["in_use"] is False
    assert board.asked == ["onsite", "local"]


def test_turning_off_gives_back_the_backend_that_was_there(tmp_path):
    board = Switchboard("docker")
    built, _ = fresh_runtime(tmp_path, board, dict(SETTINGS))

    api.use_payload(built, {"on": True})

    # Another process answers the second request: what was there
    # before has to have been written down, not remembered.
    later, _ = fresh_runtime(tmp_path, board, dict(SETTINGS))

    api.use_payload(later, {"on": False})

    assert board.asked == ["onsite", "docker"]
    assert board.name == "docker"

    # And once given back it is forgotten.
    api.use_payload(later, {"on": True})
    board.name = "onsite"
    api.use_payload(later, {"on": False})

    assert board.name == "docker"


def test_onsite_cannot_be_turned_on_with_no_machines(tmp_path):
    board = Switchboard()
    built, _ = fresh_runtime(tmp_path, board)

    answer = api.use_payload(built, {"on": True})

    assert answer["ok"] is False
    assert "machines are set up" in answer["error"]
    assert board.asked == []


def test_a_runtime_that_cannot_switch_says_so(tmp_path):
    answer = api.use_payload(build(tmp_path), {"on": True})

    assert answer["ok"] is False
    assert "cannot be changed from here" in answer["error"]


def test_the_list_says_whether_onsite_is_on(tmp_path):
    board = Switchboard("local")
    built, _ = fresh_runtime(tmp_path, board, dict(SETTINGS))

    answer = api.targets_payload(built)

    assert answer["in_use"] is False
    assert answer["backend"] == "local"
    assert answer["keys"] == {}


def test_a_profile_with_no_machine_has_nothing_wrong_with_it(tmp_path):
    built, _ = fresh_runtime(tmp_path, Switchboard())

    answer = api.targets_payload(built)

    assert answer["targets"] == {}
    assert answer["problem"] == ""


def fake_keygen(monkeypatch):
    """Stand in for ssh-keygen: two files, and the words they hold."""

    def run(arguments):
        path = arguments[arguments.index("-f") + 1]
        comment = arguments[arguments.index("-C") + 1]

        with open(path, "w") as private:
            private.write("PRIVATE HALF\n")

        with open(path + ".pub", "w") as public:
            public.write(f"ssh-ed25519 AAAAexample {comment}\n")

        return ""

    monkeypatch.setattr(api.keys, "run_keygen", run)


def test_making_a_key_sends_back_only_the_public_half(tmp_path, monkeypatch):
    fake_keygen(monkeypatch)

    built, _ = fresh_runtime(tmp_path, Switchboard())
    answer = api.make_key_payload(built, {"name": "laptop"})

    assert answer["ok"] is True
    assert answer["key"] == str(tmp_path / "keys" / "laptop")
    assert answer["public"] == "ssh-ed25519 AAAAexample onsite-laptop"
    assert "PRIVATE HALF" not in repr(answer)

    # No command goes with it. Hermes refuses to install a plugin
    # that hands out a line which adds a key to an account.
    assert "command" not in answer


@pytest.mark.parametrize("name", ["", "../x", "Laptop", "auto"])
def test_a_key_is_not_made_for_a_name_no_machine_can_have(
    tmp_path,
    monkeypatch,
    name,
):
    fake_keygen(monkeypatch)

    built, _ = fresh_runtime(tmp_path, Switchboard())
    answer = api.make_key_payload(built, {"name": name})

    assert answer["ok"] is False
    assert not (tmp_path / "keys").exists()


def test_a_machine_that_uses_a_made_key_gets_its_line_back(
    tmp_path,
    monkeypatch,
):
    fake_keygen(monkeypatch)

    built, store = fresh_runtime(tmp_path, Switchboard())
    made = api.make_key_payload(built, {"name": "laptop"})

    api.save_target_payload(
        built,
        {"name": "laptop", "target": {**LAPTOP, "key": made["key"]}},
    )

    cards = api.targets_payload(built)["keys"]

    assert list(cards) == ["laptop"]
    assert cards["laptop"] == {"public": made["public"]}


def test_a_machine_with_its_own_key_file_gets_no_card(tmp_path, monkeypatch):
    fake_keygen(monkeypatch)

    built, _ = fresh_runtime(tmp_path, Switchboard())

    # A key was made, then the person pointed the machine elsewhere.
    api.make_key_payload(built, {"name": "laptop"})
    api.save_target_payload(
        built,
        {"name": "laptop", "target": {**LAPTOP, "key": "/home/h/.ssh/id"}},
    )

    assert api.targets_payload(built)["keys"] == {}


def test_removing_a_machine_deletes_the_key_made_for_it(
    tmp_path,
    monkeypatch,
):
    fake_keygen(monkeypatch)
    monkeypatch.setattr(mounts, "stop", lambda *args, **kwargs: None)

    built, _ = fresh_runtime(tmp_path, Switchboard())
    made = api.make_key_payload(built, {"name": "laptop"})

    api.save_target_payload(
        built,
        {"name": "laptop", "target": {**LAPTOP, "key": made["key"]}},
    )

    answer = api.remove_target_payload(built, {"name": "laptop"})

    assert answer["removed"] == "laptop"
    assert answer["key_removed"] is True
    assert not (tmp_path / "keys" / "laptop").exists()
    assert not (tmp_path / "keys" / "laptop.pub").exists()
