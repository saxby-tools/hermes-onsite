"""The words shown to a person and to the model."""

from __future__ import annotations

from onsite import config
from onsite import messages
from onsite import moves
from onsite import proposals
from onsite import rfb
from onsite import routing
from onsite import screen
from onsite import screenshare


PARSED = config.parse_config({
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
})

UP = {
    "ok": True,
    "target": "laptop",
    "kind": "ssh",
    "label": "laptop (dev@laptop.example)",
    "connected": True,
    "detail": "",
    "latency_ms": 41,
    "cwd": "/home/dev/app",
    "reason": routing.REASON_PREFIX,
    "pinned": True,
    "default": "mac",
    "targets": ["laptop", "mac"],
}

PROPOSAL = proposals.Proposal(
    number=3,
    command="make deploy",
    why="ships the build",
    status=proposals.STATUS_PENDING,
    at=0.0,
)


def test_status_names_the_target_state_folder_and_reason():
    text = messages.format_status(UP)

    assert "Onsite:  laptop (dev@laptop.example)" in text
    assert "State:   connected (41 ms)" in text
    assert "Folder:  /home/dev/app" in text
    assert "under one of its prefixes" in text
    assert "Targets: laptop, mac (default)" in text


def test_status_shouts_when_the_target_is_down():
    down = {**UP, "connected": False, "detail": "connection refused"}

    assert "NOT REACHABLE (connection refused)" in messages.format_status(down)


def test_status_admits_when_the_folder_is_not_known():
    unknown = {**UP, "folder_known": False}

    assert "may change" in messages.format_status(unknown)
    assert "may change" not in messages.format_status(UP)


def test_status_passes_a_settings_error_through():
    broken = {"ok": False, "error": "the settings are not usable."}

    assert messages.format_status(broken) == "the settings are not usable."


def test_a_switch_says_where_the_next_call_starts():
    route = routing.Route("laptop", "~", routing.REASON_OVERRIDE)
    text = messages.format_switch(
        route,
        PARSED.target("laptop"),
        UP,
        cleared=False,
    )

    assert "now runs on laptop (dev@laptop.example)" in text
    assert "starts in ~" in text
    assert "The agent is told with your next message" in text
    assert "Warning" not in text


def test_a_move_note_says_who_wrote_it_and_where_tools_run_now():
    move = moves.Move("mac", "laptop", "/home/dev/app")
    text = messages.format_move_note(move, PARSED)

    assert text.startswith("[Note from the onsite plugin, not typed")
    assert "moved this session to `laptop` with `/onsite`" in text
    assert "now run on `laptop`, a remote machine" in text
    assert "start in `/home/dev/app`" in text
    assert "Until now they ran on `mac`" in text
    assert text.endswith("may not exist on `laptop`.]")


def test_a_move_note_is_one_paragraph():
    # It rides inside the user's message. A blank line would make
    # the rest read as something the user wrote.
    move = moves.Move("mac", "laptop", "~")
    text = messages.format_move_note(move, PARSED)

    assert "\n" not in text
    assert "start in its home folder" in text


def test_a_move_note_can_say_that_the_screen_stayed_behind():
    move = moves.Move("mac", "laptop", "~")
    text = messages.format_move_note(move, PARSED, screen_note=True)

    assert "`computer_use` tool did not move" in text
    assert "screen of `mac`" in text
    assert "start a new chat" in text
    assert text.endswith("screen of `laptop`.]")
    assert "\n" not in text


def test_a_move_note_says_nothing_of_a_screen_it_does_not_run():
    move = moves.Move("mac", "laptop", "~")

    assert "computer_use" not in messages.format_move_note(move, PARSED)


def test_a_move_note_for_a_cleared_override_says_so():
    move = moves.Move("mac", "laptop", "~", cleared=True)
    text = messages.format_move_note(move, PARSED)

    assert "back to `laptop`" in text
    assert "`/onsite auto`" in text


def test_a_switch_to_a_dead_target_warns():
    route = routing.Route("laptop", "~", routing.REASON_OVERRIDE)
    down = {**UP, "connected": False, "detail": "timed out"}

    text = messages.format_switch(
        route,
        PARSED.target("laptop"),
        down,
        cleared=False,
    )

    assert "Warning: it is not reachable right now (timed out)." in text


def test_the_block_is_numbered_and_says_how_to_run_it():
    text = messages.format_block(PROPOSAL)

    assert text.startswith("Proposed command #3")
    assert "```bash\nmake deploy\n```" in text
    assert "Why: ships the build" in text
    assert text.endswith("Run it with /run 3")


def test_a_copied_block_holds_the_command_and_no_prompt_sign():
    text = messages.format_block(PROPOSAL)

    assert "$" not in text


def test_a_command_with_backticks_cannot_end_its_own_block():
    ticks = "echo ```done```"

    assert messages.fenced(ticks) == ["````bash", ticks, "````"]


def test_the_tool_result_says_the_command_has_not_run():
    text = messages.format_proposal_result(PROPOSAL, with_card=False)

    assert "It has NOT run." in text
    assert "::onsite-run" not in text
    assert "make deploy" in text


def test_only_the_desktop_gets_the_card_directive():
    text = messages.format_proposal_result(PROPOSAL, with_card=True)

    assert "It has NOT run." in text
    assert '\n::onsite-run{n="3"}\n' in text


def test_the_card_is_not_followed_by_the_command_again():
    text = messages.format_proposal_result(PROPOSAL, with_card=True)

    assert "make deploy" not in text
    assert "do not write the command out again" in text


def test_an_app_with_no_card_still_says_how_to_run_it():
    text = messages.format_proposal_result(PROPOSAL, with_card=True)

    assert text.endswith("Or type `/run 3`.")


def test_the_run_request_carries_the_exact_command():
    text = messages.format_run_request(PROPOSAL, output_shown=False)

    assert "terminal tool" in text
    assert text.endswith("```bash\nmake deploy\n```")


def test_where_output_is_shown_the_reply_does_not_repeat_it():
    text = messages.format_run_request(PROPOSAL, output_shown=True)

    assert "two lines or more, do not repeat them" in text
    assert "report what it printed" not in text


def test_where_output_is_not_shown_the_reply_carries_it_fenced():
    text = messages.format_run_request(PROPOSAL, output_shown=False)

    assert "report what it printed, once, in a code fence" in text
    assert "tagged `bash`" in text
    assert "do not repeat" not in text


def test_in_the_app_one_line_of_output_is_quoted():
    text = messages.format_run_request(PROPOSAL, output_shown=True)

    assert "If it printed one line, quote that line" in text
    assert "the app hides it" in text


def test_in_the_app_a_failed_run_still_quotes_the_error():
    text = messages.format_run_request(PROPOSAL, output_shown=True)

    assert "such as the error when it failed" in text
    assert "code fence tagged `bash`" in text


def test_a_run_report_skips_a_clean_exit_and_the_folder():
    for shown in (True, False):
        text = messages.format_run_request(PROPOSAL, output_shown=shown)

        assert "exit code only when it is not 0" in text
        assert "leave out the working folder" in text


def test_a_blocked_run_explains_the_setting():
    text = messages.format_run_blocked(PROPOSAL)

    assert "allow_gateway_injection" in text
    assert "make deploy" in text


def test_a_missing_number_lists_what_exists():
    assert "Known: #3." in messages.format_no_proposal(9, [PROPOSAL])
    assert "Nothing has been proposed" in messages.format_no_proposal(9, [])


def test_the_prompt_note_names_a_remote_target():
    route = routing.Route("laptop", "/home/dev/app", routing.REASON_PREFIX)
    text = messages.format_prompt_section(route, PARSED)

    assert "`laptop`, a remote machine reached over SSH" in text
    assert "as user `dev`" in text
    assert "`/home/dev/app`" in text
    assert "[onsite:" in text
    assert "propose_command" in text


def test_the_prompt_note_names_the_local_target():
    route = routing.Route("mac", "~", routing.REASON_DEFAULT)
    text = messages.format_prompt_section(route, PARSED)

    assert "the same machine Hermes runs on" in text
    assert "its home folder" in text


def test_the_cli_status_marks_the_default_target():
    rows = [
        {"name": "laptop", "kind": "ssh", "state": "up (41 ms)"},
        {"name": "mac", "kind": "local", "state": "up"},
    ]

    text = messages.format_cli_status("/Users/dev/app", UP, rows)

    assert "Folder    /Users/dev/app" in text
    assert "Target    laptop (dev@laptop.example)" in text
    assert " * mac     local  up" in text
    assert "   laptop  ssh    up (41 ms)" in text


# ---- the screen report ------------------------------------------------


SEAT = screen.Seat(
    system="Linux",
    user="dev",
    driver="",
    variables={"DISPLAY": ":0"},
)
ANSWERED = screenshare.Answer(
    hello=rfb.Hello((3, 8), rfb.SECURITY_NONE, 1280, 800, "desk"),
)
SILENT = screenshare.Answer(problem="Connection refused")


def test_the_screen_report_says_which_way_was_picked_and_why():
    text = messages.format_screen_report(
        PARSED.target("laptop"),
        SEAT,
        ANSWERED,
        config.SCREEN_SHARING,
        [],
        [],
    )

    assert "Driver   not installed" in text
    assert "Sharing  answers on port 5900: 1280 by 800" in text
    assert "no password asked" in text
    assert "Route    screen sharing, by position only" in text
    assert "(`screen: auto`)" in text
    assert "It can be driven." in text


def test_the_screen_report_says_when_a_password_was_used():
    signed_in = screenshare.Answer(
        hello=rfb.Hello((3, 8), rfb.SECURITY_PASSWORD, 1280, 800, "desk"),
    )

    text = messages.format_screen_report(
        PARSED.target("laptop"),
        SEAT,
        signed_in,
        config.SCREEN_SHARING,
        [],
        [],
    )

    assert "password accepted" in text


def test_the_screen_report_lists_what_stands_in_the_way():
    text = messages.format_screen_report(
        PARSED.target("laptop"),
        SEAT,
        SILENT,
        config.SCREEN_SHARING,
        ["screen sharing did not answer on port 5900: refused."],
        [],
    )

    assert "Sharing  no answer on port 5900" in text
    assert "It cannot be driven yet:" in text
    assert "  - screen sharing did not answer" in text


def test_a_failed_start_names_the_port_and_how_to_check():
    text = messages.format_sharing_failed(
        PARSED.target("laptop"),
        "Connection refused",
        driver_missing=False,
    )

    assert "screen sharing on port 5900: Connection refused." in text
    assert "`hermes onsite screen laptop`" in text
    assert "driver" not in text


def test_a_failed_start_with_no_driver_either_gives_both_ways_out():
    text = messages.format_sharing_failed(
        PARSED.target("laptop"),
        "Connection refused",
        driver_missing=True,
    )

    assert "driver is not installed there either" in text
    assert "Turn on screen sharing" in text
    assert "`hermes computer-use install`" in text
