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


SSH_HOSTS = "zstyle -a ':completion:x:ssh:y' hosts reply; print -rl -- $reply"


def ssh_hosts(zsh_run, sandbox, config, **files):
    ssh = sandbox.home / ".ssh"
    ssh.mkdir(exist_ok=True)
    (ssh / "config").write_text(config)
    for name, text in files.items():
        path = ssh / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    r = zsh_run(SSH_HOSTS, plugins=["completion"], setup=SETUP)
    assert r.stderr == b""
    return r.out.splitlines()


def test_ssh_hosts_skip_junk_and_match_any_case(zsh_run, sandbox):
    config = (
        "Host foo bar\n"
        "HostName foo.example.com\n"
        "Host *.corp !bad\n"
        "host lower\n"
        "Host\tTabbed\n"
        "HostKeyAlgorithms +ssh-rsa\n"
    )
    assert sorted(ssh_hosts(zsh_run, sandbox, config)) == ["Tabbed", "bar", "foo", "lower"]


def test_ssh_hosts_equals_separator_and_indent(zsh_run, sandbox):
    config = "Host=eq1\n  Host = eq2 \"quoted\"\nMatch host nope\n# Host commented\n"
    assert sorted(ssh_hosts(zsh_run, sandbox, config)) == ["eq1", "eq2", "quoted"]


def test_ssh_hosts_follow_include(zsh_run, sandbox):
    config = ("Include conf.d/*.conf\nInclude ~/.ssh/abs\nInclude config\n"
              "Include conf.d/[a\nHost main # trailing comment\n")
    hosts = ssh_hosts(zsh_run, sandbox, config,
                      **{"conf.d/a.conf": "Host inc-a\n", "conf.d/b.conf": "host inc-b\n",
                         "abs": "Host inc-abs\nInclude missing-*\n"})
    assert sorted(hosts) == ["inc-a", "inc-abs", "inc-b", "main"]


def test_ssh_hosts_include_does_not_run_glob_qualifiers(zsh_run, sandbox):
    config = ("Include x(e:print>$HOME/pwned:)\nInclude y(#qe:print>$HOME/pwned:)\n"
              "Include z(+print>$HOME/pwned)\nHost ok\n")
    for name in "xyz":
        (sandbox.home / ".ssh" / name).parent.mkdir(exist_ok=True)
        (sandbox.home / ".ssh" / name).write_text("")
    assert ssh_hosts(zsh_run, sandbox, config) == ["ok"]
    assert not (sandbox.home / "pwned").exists()


# Each fake completer offers one word naming itself, so the completed buffer shows which ran.
FAKE_COMPLETERS = {"_pass": "#compdef pass\ncompadd from-pass\n",
                   "_passage": "#compdef passage\ncompadd from-passage\n"}


@pytest.mark.parametrize("complete_aliases", [False, True])
def test_pass_alias_completes_with_passage(zsh_session, sandbox, complete_aliases):
    funcs = sandbox.root / "site-functions"
    funcs.mkdir()
    for name, text in FAKE_COMPLETERS.items():
        (funcs / name).write_text(text)
    sandbox.link("passage", sandbox.bin / "true")
    s = zsh_session(
        plugins=["aliases", "completion"],
        setup=f"fpath=({funcs} $fpath)" + ("; setopt complete_aliases" if complete_aliases else ""),
    )
    s.type("pass ", "\t")
    assert s.buffer().text == "pass from-passage "
