import pytest

MARK = "MARK:"


def title(text: str) -> str:
    return f"\x1b]0;{text}\x1b\\"


def after_mark(out: str) -> str:
    # Loading the plugin already prints one title; only look at what follows MARK.
    return out.split(MARK, 1)[1]


@pytest.mark.parametrize("path,expected", [
    ("/usr/local/bin", "/usr/local/bin"),
    ("/home/user/Projects/Development/zk/windowtitle/tests",
     "/home/user/Projects/…/zk/windowtitle/tests"),
    ("relative/path/that/is/quite/long/for/the/title/bar",
     "relative/path/that/is/…/for/the/title/bar"),
    ("/a/averyveryverylongdirectorynamethatexceeds/b", "/a/averyveryverylongdir…/b"),
    ("/aaaaaaaaaa/bbbbbbbbbb/cccccccccc/dddddddddd/eeeeeeeeee/ffffffffff",
     "/aaaaaaaaaa/bbbbbbbbbb/…/ffffffffff"),
    ("/one/two/three/four/five/six/seven/eight/nine/ten/x",
     "/one/two/three/four/…/eight/nine/ten/x"),
], ids=["short", "long-absolute", "long-relative", "long-element", "wide-elements", "many-elements"])
def test_ellipsize(zsh_run, path, expected):
    r = zsh_run(
        f'print -rn -- {MARK}; __zk_windowtitle__ellipsize {path}; print -r -- "$REPLY"',
        plugins=["windowtitle"],
    )
    assert after_mark(r.out) == expected + "\n"


@pytest.mark.parametrize("path,expected", [
    ("/usr/local/share/applications", "/usr/local/…/appli…"),
    ("/home/user/Documents/projects", "/home/user/…/projects"),
])
def test_ellipsize_custom_maxlen(zsh_run, path, expected):
    r = zsh_run(
        f'print -rn -- {MARK}; __zk_windowtitle__ellipsize {path}; print -r -- "$REPLY"',
        plugins=["windowtitle"],
        zstyles=[":plugin:zk_windowtitle dir_maxlen 20", ":plugin:zk_windowtitle elm_maxlen 5"],
    )
    assert after_mark(r.out) == expected + "\n"


def test_replace_cntl_maps_control_pictures(zsh_run):
    r = zsh_run(
        f'''
        print -rn -- {MARK}
        for i in {{0..31}} 127; do
          __zk_windowtitle__replace_cntl "a${{(#)i}}b"
          print -r -- "$REPLY"
        done
        ''',
        plugins=["windowtitle"],
    )
    expected = [f"a{chr(0x2400 + i)}b" for i in range(32)] + [f"a{chr(0x2421)}b"]
    assert after_mark(r.out).split("\n")[:-1] == expected


@pytest.mark.parametrize("pre,call,expected", [
    ("", "__zk_windowtitle__print_title cmd", "cmd • ~"),
    ("__zk_prompt__ssh_session=1", "__zk_windowtitle__print_title cmd", "🌎 cmd • ~"),
    ("", "() { local -h UID=0; __zk_windowtitle__print_title cmd }", "🔓 cmd • ~"),
    ("TMUX=x", "__zk_windowtitle__print_title cmd", "cmd"),
    ("zstyle :plugin:zk_windowtitle format '%d|%c'", "__zk_windowtitle__print_title cmd", "~|cmd"),
    ("", "__zk_windowtitle__print_title $'a\\tb'", "a␉b • ~"),
], ids=["plain", "ssh", "root", "tmux", "custom-format", "control-char"])
def test_print_title(zsh_run, pre, call, expected):
    r = zsh_run(f"{pre}\nprint -rn -- {MARK}\n{call}", plugins=["windowtitle"])
    assert after_mark(r.out) == title(expected)


def test_title_at_prompt(zsh_session):
    s = zsh_session(plugins=["windowtitle"])
    assert title("zsh • ~").encode() in s.startup


def test_title_during_command(zsh_session):
    s = zsh_session(plugins=["windowtitle"])
    out = s.run("true")
    running, prompt = title("true • ~").encode(), title("zsh • ~").encode()
    assert running in out
    assert prompt in out[out.index(running):]


def test_long_command_is_truncated(zsh_session):
    s = zsh_session(plugins=["windowtitle"])
    out = s.run("true " + "a" * 60)
    assert title("true " + "a" * 26 + "… • ~").encode() in out


def test_replace_cntl_whole_ascii_range_and_c1_untouched(zsh_run):
    # One string holding every code point 0x00-0x7f (NUL included), C1 controls
    # (which must pass through unchanged), and some non-ASCII text.
    cps = [*range(0x80), 0x80, 0x85, 0x9b, 0x9f, 0xe9, 0x2603]
    r = zsh_run(
        f'''
        s=
        for i in {" ".join(map(str, cps))}; do s+=${{(#)i}}; done
        print -rn -- {MARK}
        __zk_windowtitle__replace_cntl "$s"
        print -rn -- "$REPLY"
        ''',
        plugins=["windowtitle"],
    )

    def picture(cp: int) -> str:
        if cp < 0x20:
            return chr(0x2400 + cp)
        if cp == 0x7f:
            return chr(0x2421)
        return chr(cp)

    assert after_mark(r.out) == "".join(map(picture, cps))


def test_replace_cntl_example(zsh_run):
    r = zsh_run(
        f'''print -rn -- {MARK}; __zk_windowtitle__replace_cntl $'a\\x01b\\x7fc\\x1b'; print -rn -- "$REPLY"''',
        plugins=["windowtitle"],
    )
    assert after_mark(r.out) == "a␁b␡c␛"


def test_functions_do_not_leak_globals(zsh_run):
    long = "/aaaaaaaaaa/bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/cccccccccc/dddddddddd"
    r = zsh_run(
        f'''
        before=(${{(k)parameters}} before)
        __zk_windowtitle__ellipsize {long}
        __zk_windowtitle__replace_cntl $'a\\tb'
        __zk_windowtitle__preexec x {"y" * 60} z
        __zk_windowtitle__precmd
        print -rn -- {MARK}
        print -rl -- ${{${{(k)parameters}}:|before}}
        ''',
        plugins=["windowtitle"],
    )
    # REPLY is the documented return channel of ellipsize/replace_cntl.
    assert sorted(after_mark(r.out).split()) == ["REPLY"]
