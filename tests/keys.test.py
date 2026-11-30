"""Keys the server makes for a machine set up from the app."""

from __future__ import annotations

import shutil
import stat
import subprocess

import pytest

from onsite import keys


needs_keygen = pytest.mark.skipif(
    shutil.which(keys.KEYGEN) is None,
    reason="no ssh-keygen on this machine",
)


@needs_keygen
def test_a_made_key_is_the_account_s_alone(tmp_path):
    path = keys.make(tmp_path, "laptop")

    assert path == tmp_path / "keys" / "laptop"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


@needs_keygen
def test_the_public_half_ends_in_words_that_name_the_machine(tmp_path):
    keys.make(tmp_path, "laptop")

    public = keys.read_public(tmp_path, "laptop")

    assert public.startswith("ssh-ed25519 ")
    assert public.endswith(" onsite-laptop")


@needs_keygen
def test_a_key_that_is_there_is_never_made_again(tmp_path):
    first = keys.make(tmp_path, "laptop").read_bytes()
    second = keys.make(tmp_path, "laptop").read_bytes()

    assert first == second


@needs_keygen
def test_a_made_key_has_no_passphrase(tmp_path):
    path = keys.make(tmp_path, "laptop")

    # With a passphrase this would stop to ask, and fail with no
    # terminal to ask on.
    done = subprocess.run(
        [keys.KEYGEN, "-y", "-P", "", "-f", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert done.returncode == 0


@needs_keygen
def test_a_lost_public_half_is_worked_out_again(tmp_path):
    path = keys.make(tmp_path, "laptop")
    before = keys.read_public(tmp_path, "laptop")

    path.with_name("laptop.pub").unlink()
    keys.make(tmp_path, "laptop")

    assert keys.read_public(tmp_path, "laptop") == before


@pytest.mark.parametrize(
    "name",
    ["", "../etc", "a/b", "Laptop", "-x", "a.pub", "a b", None],
)
def test_a_name_that_is_not_a_machine_s_makes_no_file(tmp_path, name):
    with pytest.raises(keys.KeyProblem):
        keys.make(tmp_path, name)

    assert not (tmp_path / "keys").exists()


def test_a_hermes_with_no_data_folder_says_so():
    with pytest.raises(keys.KeyProblem, match="no folder to keep a key"):
        keys.make(None, "laptop")


def test_a_server_with_no_keygen_says_what_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(keys.shutil, "which", lambda name: None)

    with pytest.raises(keys.KeyProblem, match="not installed"):
        keys.make(tmp_path, "laptop")


def test_only_a_file_in_the_keys_folder_counts_as_made_here(tmp_path):
    ours = str(tmp_path / "keys" / "laptop")

    assert keys.is_ours(tmp_path, ours) is True
    assert keys.is_ours(tmp_path, "/home/hermes/.ssh/id_ed25519") is False
    assert keys.is_ours(tmp_path, str(tmp_path / "keys" / "a" / "b")) is False
    assert keys.is_ours(tmp_path, "") is False
    assert keys.is_ours(None, ours) is False


def test_the_line_to_run_adds_the_public_half_and_nothing_else():
    line = keys.authorize_command("ssh-ed25519 AAAAexample onsite-laptop")

    assert "echo 'ssh-ed25519 AAAAexample onsite-laptop'" in line
    assert line.count(">> ~/.ssh/authorized_keys") == 1
    assert "chmod 600 ~/.ssh/authorized_keys" in line


def test_a_public_half_that_could_break_out_of_its_quotes_gets_no_line():
    assert keys.authorize_command("ssh-ed25519 AAAA'; rm -rf ~ #") == ""
    assert keys.authorize_command("") == ""


@needs_keygen
def test_removing_a_key_deletes_both_halves(tmp_path):
    path = keys.make(tmp_path, "laptop")

    assert keys.remove(tmp_path, "laptop") is True
    assert not path.exists()
    assert not path.with_name("laptop.pub").exists()
    assert keys.remove(tmp_path, "laptop") is False


def test_nothing_is_read_for_a_machine_with_no_key(tmp_path):
    assert keys.read_public(tmp_path, "laptop") == ""
    assert keys.read_public(tmp_path, "../x") == ""
