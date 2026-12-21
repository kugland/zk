"""install.zsh, piped into zsh as the README says, with fake git/curl and no tty."""

import subprocess

import pytest

from harness.sandbox import REPO, ZSH

SCRIPT = (REPO / "install.zsh").read_bytes()

FAKE_ANTIDOTE = r"""
antidote() { print -r -- "antidote $*" >> $ZK_TEST_ROOT/calls }
promptinit() { prompt() { print -r -- "prompt $*" >> $ZK_TEST_ROOT/calls } }
"""


@pytest.fixture
def install(sandbox):
    # No `ps` on PATH: the script must not depend on it (BSD ps lacks `-o exe`).
    sandbox.add_tools(["cp", "mktemp", "cmp"])
    sandbox.add_fakes(["git", "curl"])
    fake = sandbox.root / "antidote-fake.zsh"
    fake.write_text(FAKE_ANTIDOTE)

    def run(shell=ZSH, env=None):
        return subprocess.run(
            [shell],
            input=SCRIPT,
            capture_output=True,
            cwd=sandbox.home,
            env=sandbox.env_with({"ZK_FAKE_ANTIDOTE": str(fake),
                                  "ZK_FAKE_CURL_ROOT": str(REPO), **(env or {})}),
            start_new_session=True,  # no controlling tty, like a CI or ssh -T run
            timeout=20,
        )

    return run


@pytest.fixture
def antidote_dir(sandbox):
    return sandbox.root / "data" / "antidote"


def backups(path):
    return sorted(path.parent.glob(path.name + ".bak.*"))


def test_fresh_install_bundles_plugins_without_a_tty(install, sandbox, antidote_dir):
    r = install()
    assert r.returncode == 0, r.stderr.decode()
    assert (sandbox.home / ".zshrc").read_bytes() == (REPO / ".zshrc").read_bytes()
    assert (sandbox.home / ".zsh_plugins.txt").read_bytes() == \
        (REPO / ".zsh_plugins.txt").read_bytes()
    assert (antidote_dir / "antidote.zsh").is_file()
    # The new ~/.zshrc ran once, so antidote cloned the plugins during install.
    assert (sandbox.root / "calls").read_text().splitlines() == ["antidote load", "prompt zk fancy"]
    assert list(sandbox.home.glob("*.bak.*")) == []
    assert list((sandbox.root / "tmp").iterdir()) == []


def test_existing_files_are_backed_up(install, sandbox, antidote_dir):
    (sandbox.home / ".zshrc").write_text("old zshrc\n")
    (sandbox.home / ".zsh_plugins.txt").write_text("old plugins\n")
    antidote_dir.mkdir(parents=True)
    (antidote_dir / "mine").write_text("keep me\n")  # not a git clone: replaced, not updated

    r = install()
    assert r.returncode == 0, r.stderr.decode()
    [zshrc_bak] = backups(sandbox.home / ".zshrc")
    [plugins_bak] = backups(sandbox.home / ".zsh_plugins.txt")
    [antidote_bak] = backups(antidote_dir)
    assert zshrc_bak.read_text() == "old zshrc\n"
    assert plugins_bak.read_text() == "old plugins\n"
    assert (antidote_bak / "mine").read_text() == "keep me\n"
    assert (sandbox.home / ".zshrc").read_bytes() == (REPO / ".zshrc").read_bytes()
    assert (antidote_dir / "antidote.zsh").is_file()


def test_existing_antidote_clone_is_updated_in_place(install, sandbox, antidote_dir):
    (antidote_dir / ".git").mkdir(parents=True)
    (antidote_dir / "antidote.zsh").write_text((sandbox.root / "antidote-fake.zsh").read_text())

    r = install()
    assert r.returncode == 0, r.stderr.decode()
    assert (sandbox.root / "git.calls").read_text() == \
        f"git -C {antidote_dir} pull --ff-only --quiet\n"
    assert backups(antidote_dir) == []


def test_unchanged_files_are_not_backed_up_again(install, sandbox):
    assert install().returncode == 0
    r = install()
    assert r.returncode == 0, r.stderr.decode()
    assert list(sandbox.home.glob("*.bak.*")) == []


def test_failed_download_leaves_home_untouched(install, sandbox, antidote_dir):
    (sandbox.home / ".zshrc").write_text("old zshrc\n")
    r = install(env={"ZK_FAKE_CURL_FAIL": "1"})
    assert r.returncode != 0
    assert (sandbox.home / ".zshrc").read_text() == "old zshrc\n"
    assert sorted(p.name for p in sandbox.home.iterdir()) == [".zshrc"]
    assert not antidote_dir.exists()
    assert list((sandbox.root / "tmp").iterdir()) == []


def test_refuses_to_run_under_sh(install, sandbox):
    sandbox.add_tools(["sh"])
    r = install(shell=str(sandbox.bin / "sh"))
    assert (r.returncode, r.stderr) == (1, b"Please run this script with zsh.\n")
    assert not (sandbox.root / "git.calls").exists()
