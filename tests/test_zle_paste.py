import pytest
from harness import keys
from harness.session import Buffer

SSH = {"SSH_CONNECTION": "1 2 3 4"}


def _session(zsh_session, **kwargs):
    s = zsh_session(plugins=["zle"], **kwargs)
    s.type("ab", keys.LEFT)
    return s


def test_wayland_paste_inserts_at_cursor(zsh_session):
    s = _session(zsh_session, env={"WAYLAND_DISPLAY": "w", "ZK_FAKE_CLIPBOARD": "XY"},
                 fakes=["wl-paste"])
    s.type(keys.ctrl("v"))
    assert s.buffer() == Buffer("aXYb", 3)


def test_x11_paste_inserts_at_cursor(zsh_session):
    s = _session(zsh_session, env={"DISPLAY": ":0", "ZK_FAKE_CLIPBOARD": "XY"},
                 fakes=["xclip"])
    s.type(keys.ctrl("v"))
    assert s.buffer() == Buffer("aXYb", 3)


def test_ssh_uses_osc52_even_with_wayland(zsh_session):
    s = _session(zsh_session, env={**SSH, "WAYLAND_DISPLAY": "w"}, fakes=["wl-paste"])
    s.type(keys.ctrl("v"))
    s.expect(b"\x1b]52;c;?\x1b\\")


def test_osc52_query_is_tmux_wrapped(zsh_session):
    s = _session(zsh_session, env={**SSH, "TMUX": "x"})
    s.type(keys.ctrl("v"))
    s.expect(b"\x1bPtmux;\x1b\x1b]52;c;?\x07\x1b\\")


@pytest.mark.parametrize("term", ["\x1b\\", "\x07"], ids=["st", "bel"])
def test_osc52_reply_is_decoded(zsh_session, term):
    s = _session(zsh_session, env=SSH)
    s.type(keys.ctrl("v"))
    s.expect(b"\x1b]52;c;?\x1b\\")
    s.type("\x1b]52;c;aGVsbG8=" + term)
    assert s.buffer() == Buffer("ahellob", 6)


def test_osc52_invalid_base64_inserts_nothing(zsh_session):
    s = _session(zsh_session, env=SSH)
    s.type(keys.ctrl("v"))
    s.expect(b"\x1b]52;c;?\x1b\\")
    s.type("\x1b]52;c;A\x1b\\")
    s.type("z")
    assert s.buffer() == Buffer("azb", 2)
