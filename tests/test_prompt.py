import os

import pytest
from harness import keys
from harness.sandbox import REPO

MARK = "MARK:"
NUL = "\0"
OSC_I = "%{\x1b]133;P;k=i\x1b\\%}"
OSC_B = "%{\x1b]133;B\x1b\\%}"


def wrap(kind, s):
    return f"%{{\x1b]133;P;k={kind}\x1b\\%}}{s}%{{\x1b]133;B\x1b\\%}}"


def requires_no_sshd_ancestor():
    pid = os.getpid()
    while pid > 1:
        try:
            with open(f"/proc/{pid}/stat") as f:
                pid = int(f.read().rpartition(")")[2].split()[1])
            exe = os.path.basename(os.readlink(f"/proc/{pid}/exe"))
        except OSError:
            return
        if exe == "sshd":
            pytest.skip("running under sshd")


# Literals copied from prompt/prompt_zk_setup (private-use glyphs written as escapes).
SIMPLE = {
    "PS1": "%B%F{%(!.1.2)}%(!..%n@)%m%f:%F{blue}%~%f%b%# ",
    "RPROMPT": "%(0?.. %K{1}%B%7F %? %f%b%k )${__zk_git__status:-}",
    "PS2": "%(1_.».)%(2_.».)%(3_.».)%(4_.».)%(5_.».)%(6_.».)%(7_.».)%(8_.».) ",
    "RPS2": "%B%F{black}[%f%b${${(%):-%^}/#%/cont}%B%F{black}]%f%b",
    "PROMPT_EOL_MARK": "%B%F{243}¤%f%b",
}
FANCY = {
    "PS1": (
        "%K{%(!.167.28)}%B%F{255} %(!..%n@)%m%b%F{%(!.167.28)}%K{67}\ue0b4 "
        "%B%F{255}%~%b%F{67}%K{%(!.167.28)}\ue0b4%k%F{%(!.167.28)}\ue0b4%f "
    ),
    "RPROMPT": "%(0?.. %1F\ue0b6%K{1}%B%7F%?%f%b%k%1F\ue0b4%f )${__zk_git__status:-}",
    "PS2": "%(1_.\u27e9.)%(2_.\u27e9.)%(3_.\u27e9.)%(4_.\u27e9.)"
           "%(5_.\u27e9.)%(6_.\u27e9.)%(7_.\u27e9.)%(8_.\u27e9.) ",
    "RPS2": "%B%F{black}[%f%b${${(%):-%^}/#%/cont}%B%F{black}]%f%b",
    "PROMPT_EOL_MARK": "%B%F{243}¤%f%b",
}
MINIMAL = {
    "PS1": "%B%F{%(!.1.2)}%#%b%f ",
    "RPROMPT": "",
    "PS2": "%_> ",
    "RPS2": "",
    "PROMPT_EOL_MARK": "%S%%%s",
}
PRESETS = {"simple": SIMPLE, "fancy": FANCY, "minimal": MINIMAL}
VARS = ("PS1", "RPROMPT", "PS2", "RPS2", "PROMPT_EOL_MARK")


@pytest.mark.parametrize("preset", PRESETS)
def test_preset_strings(zsh_run, preset):
    r = zsh_run(
        f'print -rn -- {MARK}; print -rn -- "$PS1"$\'\\0\'"$RPROMPT"$\'\\0\'"$PS2"$\'\\0\'"$RPS2"$\'\\0\'"$PROMPT_EOL_MARK"',
        plugins=[f"prompt:{preset}"],
    )
    want = dict(PRESETS[preset])
    want["PS2"] = wrap("s", want["PS2"])
    want["RPS2"] = wrap("r", want["RPS2"])
    got = r.out.split(MARK, 1)[1].split(NUL)
    assert dict(zip(VARS, got)) == want


def test_invalid_preset(zsh_run):
    r = zsh_run(
        # promptinit's `prompt` wrapper always returns 0, so call the setup function directly.
        f"fpath=({REPO}/prompt $fpath); autoload -Uz prompt_zk_setup; "
        'prompt_zk_setup bogus; print "rc=$?"'
    )
    assert "prompt_zk_setup: valid presets are 'simple', 'fancy', and 'minimal'." in r.out
    assert "rc=1" in r.out


@pytest.mark.parametrize("env,start", [
    ({"TERM": "xterm"}, "%K{%(!.red.green)}"),
    ({"TERM": "xterm-256color"}, "%K{%(!.167.28)}"),
    # Direct-color terminfo maps numeric colors to RGB (167 -> #0000a7), so the
    # 256-color palette must not be used there.
    ({"TERM": "xterm-direct"}, "%K{%(!.red.green)}"),
    ({"TERM": "xterm-256color", "COLORTERM": "truecolor"}, "%K{%(!.#b24742.#47a730)}"),
], ids=["8", "256", "direct", "truecolor"])
def test_fancy_colors(zsh_run, env, start):
    r = zsh_run(f'print -rn -- {MARK}; print -rn -- "$PS1"', plugins=["prompt:fancy"], env=env)
    assert r.out.split(MARK, 1)[1].startswith(start)


@pytest.mark.parametrize("env,user_bg,root_bg", [
    ({"TERM": "xterm"}, "\x1b[42m", "\x1b[41m"),
    ({"TERM": "xterm-256color"}, "\x1b[48;5;28m", "\x1b[48;5;167m"),
    ({"TERM": "xterm-direct"}, "\x1b[42m", "\x1b[41m"),
    ({"TERM": "xterm-256color", "COLORTERM": "truecolor"},
     "\x1b[48;2;71;167;48m", "\x1b[48;2;178;71;66m"),
], ids=["8", "256", "direct", "truecolor"])
def test_preview_fancy_colors_match_setup(zsh_run, env, user_bg, root_bg):
    r = zsh_run(
        f"before=(${{(k)parameters}} before); print -r -- {MARK}; prompt_zk_preview; "
        f"print -r -- {MARK}; print -rl -- ${{${{(k)parameters}}:|before}}",
        plugins=["prompt:simple"], env=env,
    )
    _, preview, leaked = r.out.split(MARK)
    user = next(l for l in preview.splitlines() if l.startswith("user: ") and "\x1b[4" in l)
    root = next(l for l in preview.splitlines() if l.startswith("root: ") and "\x1b[4" in l)
    assert user.startswith("user: " + user_bg)
    assert root.startswith("root: " + root_bg)
    assert leaked.split() == []


def test_switch_to_minimal_cleans_up(zsh_run):
    r = zsh_run(
        f"zstyle -L ':plugin:zk_git*'; print -r -- {MARK}; "
        f"prompt zk minimal; zstyle -L ':plugin:zk_git*'; print -r -- {MARK}",
        plugins=["prompt:fancy"],
    )
    before, after, _ = r.out.split(MARK)
    assert "zstyle :plugin:zk_git" in before  # precondition: fancy configured the git styles
    assert "zstyle" not in after


def test_prompt_off_cleans_up(zsh_run):
    r = zsh_run(
        f"prompt off; print -r -- {MARK}; "
        "print -rl -- $precmd_functions $preexec_functions $chpwd_functions; "
        f"print -r -- {MARK}; zstyle -L ':plugin:zk_git*'; print -r -- {MARK}; "
        "print -r -- ${+__zk_prompt__preset}",
        plugins=["prompt:fancy"],
    )
    _, hooks, styles, preset = r.out.split(MARK)
    assert not [h for h in hooks.split() if h.startswith("__zk")]
    assert "zstyle" not in styles
    assert preset.strip() == "0"


def test_extrainfo_wraps_ps1(zsh_run):
    requires_no_sshd_ancestor()
    r = zsh_run(
        f"print -rn -- {MARK}; orig=$PS1; __zk_prompt__extrainfo__precmd; "
        "print -rn -- \"$PS1\"$'\\0'; __zk_prompt__extrainfo__preexec; "
        "[[ $PS1 == $orig ]] && print -n restored",
        plugins=["prompt"],
    )
    first, _, rest = r.out.split(MARK, 1)[1].partition(NUL)
    assert first == OSC_I + SIMPLE["PS1"] + OSC_B
    assert rest == "restored"


@pytest.mark.parametrize("preset,badge", [
    ("simple", "%B%F{black}[%b%fssh%B%F{black}]%b%f "),
    ("fancy", "%K{yellow}%B%F{white} ssh %f%b%k"),
])
def test_ssh_badge(zsh_run, preset, badge):
    r = zsh_run(
        f'print -rn -- {MARK}; __zk_prompt__extrainfo__precmd; print -rn -- "$PS1"',
        plugins=[f"prompt:{preset}"],
        env={"SSH_CONNECTION": "1 2 3 4"},
    )
    assert r.out.split(MARK, 1)[1].startswith(OSC_I + badge)


def test_ssh_badge_survives_preset_switch(zsh_run):
    # Re-running the setup reassigns __zk_prompt__ssh_session, so it must not be readonly.
    r = zsh_run(
        f'prompt zk fancy; print -rn -- {MARK}; __zk_prompt__extrainfo__precmd; '
        'print -rn -- "$PS1"',
        plugins=["prompt:simple"],
        env={"SSH_CONNECTION": "1 2 3 4"},
    )
    assert r.err == ""
    assert r.out.split(MARK, 1)[1].startswith(OSC_I + "%K{yellow}%B%F{white} ssh %f%b%k")


SIMPLE_NIX = "  %K{blue}%B %F{cyan}nix%F{white} %b%f%k"
FANCY_NIX = "  %F{blue}\ue0b6%K{blue}%B%F{cyan}\U000f1105%F{white}%b%k%F{blue}\ue0b4%f"


@pytest.mark.parametrize("pkgs", ["", "git python3"], ids=["empty", "pkgs"])
@pytest.mark.parametrize("preset,badge", [("simple", SIMPLE_NIX), ("fancy", FANCY_NIX)])
def test_nix_badge(zsh_run, preset, pkgs, badge):
    r = zsh_run(
        f'print -rn -- {MARK}; __zk_prompt__extrainfo__precmd; print -rn -- "$RPROMPT"',
        plugins=[f"prompt:{preset}"],
        fakes=["nix-shell"],
        env={"IN_NIX_SHELL": "impure", "NIX_SHELL_PACKAGES": pkgs},
    )
    assert r.out.split(MARK, 1)[1].endswith(badge + OSC_B)


def test_osc7_percent_encodes(zsh_run, sandbox):
    (sandbox.home / "a b%c" / "é").mkdir(parents=True)
    r = zsh_run(
        "HOST=h; cd 'a b%c/é'; __zk_prompt__osc7__send",
        plugins=["prompt"],
    )
    assert r.stdout.endswith(
        b"\x1b]7;file://h" + f"{sandbox.home}/a%20b%25c/%C3%A9".encode() + b"\x1b\\"
    )


OSC133_C = b"\x1b]133;C\x1b\\"


def test_osc133_command_start(zsh_session):
    s = zsh_session(plugins=["zle", "prompt"])
    assert OSC133_C in s.run("true")


def test_osc133_command_start_omits_command_line(zsh_session):
    # Without zk_zle, ^V is quoted-insert, so a literal ESC lands in the command line.
    s = zsh_session(plugins=["prompt"])
    s.type(": 'x", keys.ctrl("v"), "\x1b", "[31mINJECTED'\r")
    out = s.wait_ready()
    assert OSC133_C in out
    assert b"\x1b[31mINJECTED" not in out  # zle echoes ESC as ^[; a raw ESC means it leaked


def test_osc133_command_end(zsh_session):
    s = zsh_session(plugins=["zle", "prompt"])
    out = s.run("true")
    assert b"\x1b]133;D;err=0;aid=" in out[out.index(OSC133_C):]
    assert b"\x1b]133;D;err=1;aid=" in s.run("false")


def test_osc133_cancel(zsh_session):
    s = zsh_session(plugins=["zle", "prompt"])
    s.type("abc", keys.ctrl("d"))
    assert b"\x1b]133;D;err=CANCEL;aid=" in s.wait_ready()


def test_osc7_sent_at_every_prompt(zsh_session):
    # Re-sent without a cd, so the terminal recovers after ssh or a nested shell set its own.
    s = zsh_session(plugins=["zle", "prompt"])
    assert b"\x1b]7;file://" in s.run("true")
