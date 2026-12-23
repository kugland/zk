import re

import pytest
from harness import keys


def test_ls_alias_without_eza(zsh_run):
    r = zsh_run("alias ls", plugins=["aliases"])
    assert r.out == ("ls='command ls -h -p --color=auto --group-directories-first "
                     "--time-style=long-iso'\n")


def test_ls_alias_with_eza(zsh_run):
    r = zsh_run("alias ls", plugins=["aliases"], fakes=["eza"])
    assert r.out == ("ls='command eza -h --icons=auto --color=auto "
                     "--group-directories-first --no-quotes --smart-group'\n")


def test_grep_aliases_only_for_present_tools(zsh_run):
    r = zsh_run("alias grep; print ${+aliases[zstdgrep]}", plugins=["aliases"], tools=["grep"])
    assert r.out == "grep='command grep --color=auto'\n0\n"


def test_python_alias(zsh_run, sandbox):
    sandbox.link("python3", sandbox.bin / "true")
    r = zsh_run("alias python", plugins=["aliases"])
    assert r.out == "python=python3\n"


def test_no_python_alias_when_python_present(zsh_run, sandbox):
    sandbox.link("python3", sandbox.bin / "true")
    sandbox.link("python", sandbox.bin / "true")
    r = zsh_run("print ${+aliases[python]}", plugins=["aliases"])
    assert r.out == "0\n"


@pytest.mark.parametrize("have, alias", [
    (["passage"], "pass=passage\n"),
    (["passage", "pass"], ""),
    ([], ""),
])
def test_pass_alias_only_when_passage_replaces_missing_pass(zsh_run, sandbox, have, alias):
    for name in have:
        sandbox.link(name, sandbox.bin / "true")
    r = zsh_run("alias pass", plugins=["aliases"])
    assert r.out == alias


def test_fixed_aliases(zsh_run):
    r = zsh_run("alias rm diff ip", plugins=["aliases"])
    assert r.out.splitlines() == [
        "rm='command rm -I'",
        "diff='command diff --color=auto'",
        "ip='command ip --color=auto'",
    ]


def test_ls_colors_and_functions(zsh_run):
    r = zsh_run(
        'print -r -- "${#LS_COLORS}"; print ${+functions[detach]} ${+functions[nmed]} '
        '${+functions[__zk_dircolors]}',
        plugins=["aliases"],
    )
    length, flags = r.out.splitlines()
    assert int(length) > 0
    assert flags == "1 1 0"


# --- nmed ---------------------------------------------------------------------------------------

NMED_SETUP = r"""
setopt prompt_sp  # Its bold/inverse `%` marker must not count as nmed's reset.
mv() { print -r -- "MV-CALLED $*"; command mv "$@" }
"""
FIRST_SGR_RE = re.compile(rb"\x1b\[[0-9;]*m")


def _nmed(zsh_session, sandbox, *edit_keys):
    """Run `nmed a` on an existing file `a`, type `edit_keys` into vared, return what follows."""
    (sandbox.home / "a").write_text("")
    s = zsh_session(plugins=["aliases"], setup=NMED_SETUP)
    s.run(": warm-up")  # Let deferred plugin setup settle.
    s.type("nmed a; print -r -- STATUS=$?", keys.ENTER)
    s.wait_ready()  # vared's line-init.
    s.type(*edit_keys)
    return s.wait_ready().split(b"\x1b[?2004l", 1)[1]  # Output after vared leaves zle.


def _first_sgr(out):
    m = FIRST_SGR_RE.search(out)
    return m and m.group()


@pytest.mark.parametrize("edit", ["", keys.ctrl("u")], ids=["unchanged", "emptied"])
def test_nmed_skips_mv_for_unchanged_or_empty_name(zsh_session, sandbox, edit):
    out = _nmed(zsh_session, sandbox, edit, keys.ENTER)
    assert b"MV-CALLED" not in out
    assert b"STATUS=0" in out
    assert (sandbox.home / "a").exists()


def test_nmed_renames(zsh_session, sandbox):
    out = _nmed(zsh_session, sandbox, "b", keys.ENTER)
    assert b"MV-CALLED -i -v -- a ab" in out
    assert b"STATUS=0" in out
    assert (sandbox.home / "ab").exists()


def test_nmed_resets_attributes_and_fails_when_vared_fails(zsh_session, sandbox):
    out = _nmed(zsh_session, sandbox, keys.ctrl("u"), keys.ctrl("d"))  # EOF on empty line.
    assert _first_sgr(out) in (b"\x1b[0m", b"\x1b[m")
    assert b"MV-CALLED" not in out
    assert b"STATUS=1" in out


def test_nmed_resets_attributes_when_interrupted(zsh_session, sandbox):
    out = _nmed(zsh_session, sandbox, keys.ctrl("c"))
    assert _first_sgr(out) in (b"\x1b[0m", b"\x1b[m")
    assert b"MV-CALLED" not in out
    assert (sandbox.home / "a").exists()
