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
