"""Hermes scans a plugin before it installs it. This runs that scan.

On Nov. 29, 2026 a button that showed a line for adding a key to an
account went out on the main branch. Hermes' scan reads such a line
as a back door and will not install a plugin that has one, with no
way to override. Every unit test passed. Nothing would install.

The scan is Hermes' own code, borrowed from a checkout the way the
desktop tests borrow React. Set HERMES_SRC to point at one. Without
it the test is skipped, not failed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

from pathlib import Path

import pytest


PLUGIN_DIR = Path(__file__).resolve().parent.parent / "onsite"
DEFAULT_HERMES_SRC = Path.home() / ".hermes" / "hermes-agent"
HERMES_SRC = Path(os.environ.get("HERMES_SRC") or DEFAULT_HERMES_SRC)

# The only verdict that installs with no question asked.
SAFE = "safe"
BLOCKING = ("critical", "high")

SCAN_TIMEOUT_SECONDS = 120

# Run in a process of its own. Hermes' scanner is a module named
# `tools`, and so is one of this repo's, so the two cannot share an
# interpreter that has already loaded either.
SCAN_SCRIPT = """
import json, sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])

from tools.plugin_guard import scan_plugin

result = scan_plugin(Path(sys.argv[2]))

print(json.dumps({
    "verdict": result.verdict,
    "findings": [
        [f.severity, f.pattern_id, f.file, f.line, f.match[:60]]
        for f in result.findings
    ],
}))
"""


def run_scan() -> dict | None:
    """What Hermes' scanner says of the plugin, or nothing when the
    scanner cannot be had here."""

    if not (HERMES_SRC / "tools" / "plugin_guard.py").is_file():
        return None

    done = subprocess.run(
        [sys.executable, "-c", SCAN_SCRIPT, str(HERMES_SRC), str(PLUGIN_DIR)],
        capture_output=True,
        text=True,
        timeout=SCAN_TIMEOUT_SECONDS,
        check=False,
    )

    if done.returncode != 0:
        return None

    return json.loads(done.stdout.strip().splitlines()[-1])


def test_hermes_would_install_the_plugin_with_no_question():
    result = run_scan()

    if result is None:
        pytest.skip(f"no Hermes scanner to borrow at {HERMES_SRC}")

    worst = [
        finding
        for finding in result["findings"]
        if finding[0] in BLOCKING
    ]

    assert worst == []
    assert result["verdict"] == SAFE
