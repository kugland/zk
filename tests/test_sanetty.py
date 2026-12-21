import re

import pytest

SNIPPET = ("print -n '<<'; __zk_sanetty__reset; print -n '>>'; "
           "[[ -o combining_chars ]] && print -n on || print -n off")


def reset_output(out: str) -> tuple[str, str]:
    """Return (bytes between the markers, text after them)."""
    body, tail = out.split("<<", 1)[1].split(">>", 1)
    return body, tail


def test_reset_sequences_xterm(zsh_run):
    body, tail = reset_output(zsh_run(SNIPPET, plugins=["sanetty"]).out)
    for seq in ("\x1b[?2004h", "\x1b[?25h", "\x1b%G", "\x1b[?1000l", "\x1b*A\x1b+A"):
        assert seq in body


def test_combining_chars_enabled_on_xterm(zsh_run):
    _, tail = reset_output(zsh_run(SNIPPET, plugins=["sanetty"]).out)
    assert tail == "on"


def test_reset_sequences_linux(zsh_run):
    # Start with the option on, so "off" proves the reset turned it off.
    snippet = "setopt combining_chars; " + SNIPPET
    body, tail = reset_output(zsh_run(snippet, plugins=["sanetty"], env={"TERM": "linux"}).out)
    # Positive checks first: an empty body would satisfy the negative one trivially.
    assert "\x1b%G" in body
    assert "\x1b[?25h" in body
    assert "\x1b*A\x1b+A" not in body
    # The reset must switch combining_chars off in the caller's shell on linux.
    assert tail == "off"


def test_reset_extra_appended(zsh_run):
    r = zsh_run(SNIPPET, plugins=["sanetty"], zstyles=[":plugin:zk_sanetty reset-extra X1 X2"])
    body, _ = reset_output(r.out)
    assert body.endswith("X1X2")


# --- Interactive behaviour: sanitize once, then let zsh's `ttyctl -f` restore the tty ---

def stty_flags(out: bytes) -> set[str]:
    """Flag tokens from `stty -a` output (e.g. {'icanon', '-echo', ...})."""
    return {t for t in out.decode().replace(";", " ").split() if re.fullmatch(r"-?[a-z0-9]+", t)}


def logging_stty(sandbox):
    """Replace the sandbox's stty with a wrapper that logs each invocation."""
    real = (sandbox.bin / "stty").resolve()
    log = sandbox.root / "stty.log"
    wrapper = sandbox.bin / "stty"
    wrapper.unlink()
    wrapper.write_text(f'#!{(sandbox.bin / "zsh").resolve()} -f\n'
                       f'print -r -- "$*" >> {log}\nexec {real} "$@"\n')
    wrapper.chmod(0o755)
    return log


def test_stty_not_run_on_every_prompt(zsh_session, sandbox):
    log = logging_stty(sandbox)
    s = zsh_session(plugins=["sanetty"])
    for _ in range(3):
        s.run("true")
    assert log.read_text().splitlines() == ["sane -imaxbel -brkint ixoff iutf8"]


def test_tty_is_frozen(zsh_session):
    assert b"tty is frozen" in zsh_session(plugins=["sanetty"]).run("ttyctl")


def test_startup_sanitizes_tty(zsh_session):
    s = zsh_session(plugins=["sanetty"], setup="stty -iutf8 imaxbel -ixoff brkint")
    flags = stty_flags(s.run("stty -a"))
    assert {"iutf8", "-imaxbel", "ixoff", "-brkint"} <= flags


@pytest.mark.parametrize("breakage", ["stty raw", "stty -opost -isig -icrnl", "stty -iutf8"])
def test_tty_restored_after_command_breaks_it(zsh_session, breakage):
    s = zsh_session(plugins=["sanetty"])
    before = stty_flags(s.run("stty -a"))
    assert {"opost", "isig", "icrnl", "iutf8"} <= before
    s.run(breakage)
    assert stty_flags(s.run("stty -a")) == before


def test_deliberate_change_survives_with_unfreeze(zsh_session):
    # The workaround documented in the plugin for keeping a setting such as -ixon.
    s = zsh_session(plugins=["sanetty"])
    s.run("ttyctl -u; stty -ixon; ttyctl -f")
    s.run("true")
    assert "-ixon" in stty_flags(s.run("stty -a"))


def test_escape_sequences_sent_on_every_prompt(zsh_session):
    s = zsh_session(plugins=["sanetty"], zstyles=[":plugin:zk_sanetty reset-extra XRESETX"])
    for _ in range(3):
        assert b"XRESETX" in s.run("true")
