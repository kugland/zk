"""Plugin hooks must not create global parameters in the user's shell.

`setopt warn_create_global` can't catch these: every zk function starts with
`emulate -L zsh`, which turns the option back off. Diff `$parameters` instead.
"""

ALL = ["zle", "history", "gitstatus", "windowtitle", "aliases", "sanetty", "completion", "prompt:fancy"]


def test_session_hooks_do_not_leak_globals(zsh_session, sandbox):
    # Longer than windowtitle's dir_maxlen, so ellipsize does real work.
    deep = sandbox.home / "aaaaaaaaaa" / ("b" * 40) / "cccccccccc" / "dddddddddd"
    deep.mkdir(parents=True)
    s = zsh_session(plugins=ALL, gitstatus="fake")
    s.run("typeset -ga __before; __before=(${(k)parameters} __before)")
    s.run(f"cd {deep}")
    s.run("true " + "x" * 60)
    s.run("cd; pushd /tmp >/dev/null; popd >/dev/null")
    s.run("print -rl -- ${${(k)parameters}:|__before} >$ZK_TEST_ROOT/leaks")
    assert (sandbox.root / "leaks").read_text().split() == []
