import os
import stat
import time

import pytest

SETUP = "autoload -Uz compinit; zmodload -F zsh/stat b:zstat"


def mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def test_dump_and_cache_permissions(zsh_run, sandbox):
    zsh_run("true", plugins=["completion"], setup=SETUP)
    assert mode(sandbox.root / "cache" / "zcompdump") == 0o600
    assert mode(sandbox.root / "cache" / "zcompcache") == 0o700


def test_git_user_commands(zsh_run, sandbox):
    sandbox.link("git-foo", sandbox.bin / "true")
    r = zsh_run("zstyle -L ':completion:*:*:git:*' user-commands",
                plugins=["completion"], setup=SETUP)
    assert "foo" in r.out


def test_ssh_hosts_from_config(zsh_run, sandbox):
    ssh = sandbox.home / ".ssh"
    ssh.mkdir()
    (ssh / "config").write_text("Host alpha beta\nHost *.wild\n")
    r = zsh_run("zstyle -a ':completion:x:ssh:y' hosts reply; print -rl -- $reply",
                plugins=["completion"], setup=SETUP)
    lines = r.out.splitlines()
    assert "alpha" in lines
    assert "beta" in lines


def test_loads_standalone(zsh_run, sandbox):
    r = zsh_run("true", plugins=["completion"])
    assert r.stderr == b""
    assert (sandbox.root / "cache" / "zcompdump").exists()


def test_stale_dump_is_refreshed(zsh_run, sandbox):
    dump = sandbox.root / "cache" / "zcompdump"
    dump.write_text("")
    old = time.time() - 2 * 86400
    os.utime(dump, (old, old))
    zsh_run(
        "true", plugins=["completion"],
        setup=SETUP + '; compinit() { print -r -- "compinit $*" >> $ZK_TEST_ROOT/compinit.log }',
    )
    calls = (sandbox.root / "compinit.log").read_text().splitlines()
    assert any("-d" in c.split() and "-C" not in c.split() for c in calls)


def test_full_compinit_refreshes_dump_mtime(zsh_run, sandbox):
    dump = sandbox.root / "cache" / "zcompdump"
    zsh_run("true", plugins=["completion"])
    assert dump.stat().st_size > 0
    old = time.time() - 3 * 86400
    os.utime(dump, (old, old))
    zsh_run("true", plugins=["completion"])
    assert dump.stat().st_mtime > time.time() - 600


def test_fresh_dump_skips_full_compinit(zsh_run, sandbox):
    (sandbox.root / "cache" / "zcompdump").write_text("")
    zsh_run(
        "true", plugins=["completion"],
        setup=SETUP + '; compinit() { print -r -- "compinit $*" >> $ZK_TEST_ROOT/compinit.log }',
    )
    calls = (sandbox.root / "compinit.log").read_text().splitlines()
    assert calls and all("-C" in c.split() for c in calls)
