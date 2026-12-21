import pytest


def test_run_returns_stdout_and_status(zsh_run):
    r = zsh_run("print -r -- hi; exit 3")
    assert (r.out, r.status) == ("hi\n", 3)

def test_env_is_hermetic(zsh_run, sandbox):
    r = zsh_run('print -rl -- "$PATH" "$HOME" "$PWD" "${+commands[eza]}" "$LANG"; print -rl -- $fpath')
    path, home, pwd, has_eza, lang, *fpath = r.out.splitlines()
    assert (path, home, pwd, has_eza, lang) == (str(sandbox.bin), str(sandbox.home), str(sandbox.home), "0", "C.UTF-8")
    assert not any("profile" in p or "/run/current-system" in p for p in fpath)

def test_run_has_no_controlling_tty(zsh_run):
    assert zsh_run("{ : </dev/tty } 2>/dev/null && print tty || print notty").out == "notty\n"

def test_fakes_extend_path(zsh_run):
    assert zsh_run("print ${+commands[eza]}", fakes=["eza"]).out == "1\n"

def test_env_override_none_unsets(zsh_run):
    assert zsh_run("print ${+LANG}", env={"LANG": None}).out == "0\n"

def test_zsh_defer_runs_immediately(zsh_run):
    assert zsh_run("zsh-defer -1 print a; print b").out == "a\nb\n"

def test_plugin_is_loaded(zsh_run):
    assert zsh_run("print ${+functions[__zk_windowtitle__ellipsize]} >&2", plugins=["windowtitle"]).err == "1\n"

def test_setup_runs_before_plugins(zsh_run):
    assert zsh_run("print $X >&2", setup="X=early", plugins=["windowtitle"]).err == "early\n"

def test_unknown_plugin_raises(zsh_run):
    with pytest.raises(ValueError):
        zsh_run("true", plugins=["nope"])
