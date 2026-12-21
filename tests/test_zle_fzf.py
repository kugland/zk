from harness import keys
from harness.session import Buffer


def test_insert_files_quotes_selection(zsh_session):
    s = zsh_session(plugins=["zle"], fakes=["fzf"],
                    env={"ZK_FAKE_FZF_OUTPUT": r"a b.txt\0c'd\0"})
    s.type("ls", keys.ctrl("f"))
    assert s.buffer().text == "ls 'a b.txt' 'c'\\''d' "


def test_insert_files_cancel_leaves_buffer(zsh_session):
    s = zsh_session(plugins=["zle"], fakes=["fzf"],
                    env={"ZK_FAKE_FZF_STATUS": "1", "ZK_FAKE_FZF_OUTPUT": ""})
    s.type("ls", keys.ctrl("f"))
    assert s.buffer() == Buffer("ls", 2)


def test_insert_files_without_fzf_shows_message(zsh_session):
    s = zsh_session(plugins=["zle"])
    s.type(keys.ctrl("f"))
    s.expect(b"fzf not found, file search widget is disabled.")


def test_dirstack_selects_new_top(zsh_session, sandbox):
    home = sandbox.home
    for name in ("d1", "d2", "d3"):
        (home / name).mkdir()
    s = zsh_session(plugins=["zle"], fakes=["fzf"],
                    env={"ZK_FAKE_FZF_OUTPUT": f"3 : {home}\\0"})
    s.run("pushd d1 >/dev/null; pushd ../d2 >/dev/null; pushd ../d3 >/dev/null")
    s.type(keys.ctrl("t"))
    s.wait_ready()
    s.run('print -rl -- "$PWD" $dirstack >$ZK_TEST_ROOT/state')
    assert (sandbox.root / "state").read_text().splitlines() == [str(home), str(home), f"{home}/d2", f"{home}/d1"]


def test_dirstack_empty_shows_message(zsh_session):
    s = zsh_session(plugins=["zle"], fakes=["fzf"])
    s.type(keys.ctrl("t"))
    s.expect(b"Directory stack is empty.")


def test_dirstack_path_containing_separator(zsh_session, sandbox):
    home = sandbox.home
    for name in ("a : b", "d2", "d3"):
        (home / name).mkdir()
    s = zsh_session(plugins=["zle"], fakes=["fzf"],
                    env={"ZK_FAKE_FZF_OUTPUT": f"2 : {home}/a : b\\0"})
    s.run("pushd 'a : b' >/dev/null; pushd ../d2 >/dev/null; pushd ../d3 >/dev/null")
    s.type(keys.ctrl("t"))
    s.wait_ready()
    s.run('print -rl -- "$PWD" $dirstack >$ZK_TEST_ROOT/state')
    assert (sandbox.root / "state").read_text().splitlines() == [
        f"{home}/a : b", f"{home}/a : b", f"{home}/d2", str(home),
    ]


def test_dirstack_does_not_leak_globals(zsh_session, sandbox):
    (sandbox.home / "d1").mkdir()
    s = zsh_session(plugins=["zle"], fakes=["fzf"],
                    env={"ZK_FAKE_FZF_OUTPUT": f"2 : {sandbox.home}\\0"})
    s.run("pushd d1 >/dev/null; pushd ~ >/dev/null")
    s.run("typeset -ga __before; __before=(${(k)parameters} __before)")
    s.type(keys.ctrl("t"))
    s.wait_ready()
    s.run("print -rl -- ${${(k)parameters}:|__before} >$ZK_TEST_ROOT/leaks")
    assert (sandbox.root / "leaks").read_text().split() == []
