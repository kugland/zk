import pytest
from harness import keys
from harness.session import Buffer


@pytest.mark.parametrize("left,right,home,end", [
    (keys.LEFT, keys.RIGHT, keys.HOME, keys.END),
    (keys.LEFT_SS3, keys.RIGHT_SS3, keys.HOME_SS3, keys.END_SS3)], ids=["csi", "ss3"])
def test_cursor_movement_edits_line(zsh_session, left, right, home, end):
    s = zsh_session(plugins=["zle"])
    s.type("!", left, "hi", right, "' 'how are you'", home, "echo '", end, "'?'")
    assert s.buffer() == Buffer("echo 'hi!' 'how are you''?'", 27)
    assert b"hi! how are you?\r\n" in s.run("")


@pytest.mark.parametrize("key", [keys.SHIFT_ENTER, keys.SHIFT_ENTER_SS3], ids=["csi-u", "ss3"])
def test_shift_enter_inserts_newline_at_cursor(zsh_session, key):
    s = zsh_session(plugins=["zle"])
    s.type("ab", keys.LEFT, key)
    assert s.buffer() == Buffer("a\nb", 2)


def test_line_init_sets_cursor_keys_mode_but_not_keypad_mode(zsh_session):
    # Keypad application mode (DECKPAM, ESC =) makes numpad Enter send ESC O M on
    # xterm/VTE/alacritty, which is bound to Shift+Enter (Konsole's sequence).
    s = zsh_session(plugins=["zle"], env={"TERM": "xterm-256color"})
    s.buffer()
    assert b"\x1b[?1h" in s.transcript
    assert b"\x1b=" not in s.transcript


@pytest.mark.parametrize("home,end", [
    (keys.CTRL_HOME, keys.CTRL_END),
    (keys.CTRL_HOME_ALT, keys.CTRL_END_ALT)], ids=["csi", "caret"])
def test_ctrl_home_end_move_across_lines(zsh_session, home, end):
    s = zsh_session(plugins=["zle"])
    s.type("ab", keys.SHIFT_ENTER, "cd", home)
    assert s.buffer() == Buffer("ab\ncd", 0)
    s.type(end)
    assert s.buffer().cursor == 5


def test_word_motion_stops_at_slash_and_dot(zsh_session):
    s = zsh_session(plugins=["zle"])
    s.type("ls a/b.c", keys.CTRL_LEFT)
    assert s.buffer().cursor == 7
    s.type(keys.CTRL_LEFT)
    assert s.buffer().cursor == 5
    s.type(keys.CTRL_RIGHT_CSI)
    assert s.buffer().cursor == 7


def test_insert_toggles_overwrite_mode(zsh_session):
    s = zsh_session(plugins=["zle"])
    s.type("abc", keys.HOME, keys.INSERT)
    s.expect(b"\x1b[3 q\x1b[?6c")
    s.type("X")
    assert s.buffer() == Buffer("Xbc", 1)
    s.type(keys.INSERT)
    s.expect(b"\x1b[5 q\x1b[?2c")
    s.type("Y")
    assert s.buffer() == Buffer("XYbc", 2)


def test_custom_cursor_shapes(zsh_session):
    s = zsh_session(plugins=["zle"], zstyles=[
        ":plugin:zk_zle insert_cursor INSCUR",
        ":plugin:zk_zle overwrite_cursor OVRCUR"])
    s.type(keys.INSERT)
    s.expect(b"OVRCUR")
    s.type(keys.INSERT)
    s.expect(b"INSCUR")


def test_ctrl_d_aborts_line(zsh_session):
    s = zsh_session(plugins=["zle"])
    s.type("echo x", keys.ctrl("d"))
    out = s.wait_ready()
    assert b"^D" in out
    assert s.buffer() == Buffer("", 0)


def test_ctrl_l_clears_scrollback(zsh_session):
    s = zsh_session(plugins=["zle"])
    s.type(keys.ctrl("l"))
    s.expect(b"\x1b[3J")


def test_undo_redo(zsh_session):
    s = zsh_session(plugins=["zle"])
    s.type("abc", keys.ctrl("z"))
    assert s.buffer() == Buffer("ab", 2)
    s.type(keys.ctrl("y"))
    assert s.buffer() == Buffer("abc", 3)
