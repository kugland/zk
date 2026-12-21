"""Terminal key sequences as zsh receives them."""

LEFT = "\x1b[D"
RIGHT = "\x1b[C"
HOME = "\x1b[H"
END = "\x1b[F"
LEFT_SS3 = "\x1bOD"
RIGHT_SS3 = "\x1bOC"
HOME_SS3 = "\x1bOH"
END_SS3 = "\x1bOF"
CTRL_HOME = "\x1b[1;5H"
CTRL_END = "\x1b[1;5F"
CTRL_HOME_ALT = "\x1b[7^"
CTRL_END_ALT = "\x1b[8^"
CTRL_LEFT = "\x1bOd"
CTRL_RIGHT = "\x1bOc"
CTRL_RIGHT_CSI = "\x1b[1;5C"
SHIFT_ENTER = "\x1b[27;2;13~"
SHIFT_ENTER_SS3 = "\x1bOM"
INSERT = "\x1b[2~"
DELETE = "\x1b[3~"
ENTER = "\r"


def ctrl(c: str) -> str:
    return chr(ord(c.upper()) & 0x1F)
