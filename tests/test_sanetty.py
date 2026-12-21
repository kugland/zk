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


@pytest.mark.xfail(reason="Known bug #8: sanetty sets combining_chars under emulate -L, "
                          "so the option is restored when the reset returns")
def test_combining_chars_enabled_on_xterm(zsh_run):
    _, tail = reset_output(zsh_run(SNIPPET, plugins=["sanetty"]).out)
    assert tail == "on"


def test_reset_sequences_linux(zsh_run):
    body, tail = reset_output(zsh_run(SNIPPET, plugins=["sanetty"], env={"TERM": "linux"}).out)
    assert "\x1b*A\x1b+A" not in body
    assert tail == "off"


def test_reset_extra_appended(zsh_run):
    r = zsh_run(SNIPPET, plugins=["sanetty"], zstyles=[":plugin:zk_sanetty reset-extra X1 X2"])
    body, _ = reset_output(r.out)
    assert body.endswith("X1X2")
