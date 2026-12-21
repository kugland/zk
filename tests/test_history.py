import os
import stat

import pytest

ENABLED = ("extended_history hist_ignore_all_dups hist_ignore_space "
           "hist_no_functions hist_reduce_blanks hist_verify share_history hist_fcntl_lock").split()


@pytest.mark.parametrize("option", ENABLED)
def test_options_set(zsh_run, option):
    r = zsh_run(f"print -r -- $options[{option}]", plugins=["history"])
    assert r.out == "on\n"


def test_hist_beep_off(zsh_run):
    r = zsh_run("print -r -- $options[hist_beep]", plugins=["history"])
    assert r.out == "off\n"


# share_history already appends incrementally; the manual calls it mutually exclusive with these.
@pytest.mark.parametrize("option", ["inc_append_history", "inc_append_history_time"])
def test_exclusive_incremental_options_off_even_if_inherited(zsh_run, option):
    r = zsh_run(f"print -r -- $options[{option}]", plugins=["history"], setup=f"setopt {option}")
    assert r.out == "off\n"


def test_sizes_and_histfile(zsh_run, sandbox):
    r = zsh_run('print -r -- "$HISTSIZE $SAVEHIST $HISTFILE"', plugins=["history"])
    assert r.out.split() == ["10000", "99999", f"{sandbox.root}/cache/zsh-history"]


def test_histfile_permissions(zsh_run, sandbox):
    zsh_run("true", plugins=["history"])
    cache = sandbox.root / "cache"
    assert stat.S_IMODE(os.stat(cache / "zsh-history").st_mode) == 0o600
    assert stat.S_IMODE(os.stat(cache).st_mode) == 0o700


def test_opts_not_leaked(zsh_run):
    r = zsh_run("print ${+OPTS}", plugins=["history"])
    assert r.out == "0\n"
