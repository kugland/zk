"""The repo's .zshrc (the file install.zsh drops into ~/.zshrc), loaded with a fake antidote."""

import shlex

import pytest

from harness.sandbox import REPO

FAKE_ANTIDOTE = r"""
antidote() { print -r -- "antidote $*" >> $ZK_TEST_ROOT/calls }
zsh-defer() { print -r -- "zsh-defer $*" >> $ZK_TEST_ROOT/calls }
promptinit() { prompt() { print -r -- "prompt $*" >> $ZK_TEST_ROOT/calls } }
"""


@pytest.fixture
def load_zshrc(sandbox, zsh_run):
    antidote = sandbox.root / "data" / "antidote"
    antidote.mkdir(parents=True)
    (antidote / "antidote.zsh").write_text(FAKE_ANTIDOTE)

    def load(**kwargs):
        r = zsh_run(f"source {shlex.quote(str(REPO / '.zshrc'))}", **kwargs)
        assert r.status == 0, r.err
        return (sandbox.root / "calls").read_text().splitlines()

    return load


def test_zshrc_skips_nix_shell_plugin_without_nix_shell(load_zshrc):
    assert load_zshrc() == ["antidote load", "prompt zk fancy"]


def test_zshrc_defers_nix_shell_plugin_with_nix_shell(load_zshrc, sandbox):
    plugin = sandbox.home / ".cache/antidote/chisui/zsh-nix-shell/nix-shell.plugin.zsh"
    assert load_zshrc(fakes=["nix-shell"]) == [
        "antidote load",
        f"zsh-defer source {plugin}",
        "prompt zk fancy",
    ]
