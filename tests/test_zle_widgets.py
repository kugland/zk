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
