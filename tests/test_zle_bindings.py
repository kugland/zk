"""Every key binding in the zle plugin's `bindkey -M main` table."""

import pytest

TERMS = ("xterm-256color", "linux")


def lit(name, seq, widget):
    return (f"{name}:{seq}", f"'{seq}'", widget)


def ti(name, cap, widget):
    return (f"{name}:{cap}", f'"$terminfo[{cap}]"', widget)


ROWS: list[tuple[str, str, str]] = [
    ti("tab", "ht", "expand-or-complete"),
    lit("tab", "^I", "expand-or-complete"),
    ti("bksp", "kbs", "backward-delete-char"),
    lit("bksp", "^?", "backward-delete-char"),
    ti("ctrl-bksp", "cub1", "backward-delete-word"),
    lit("ctrl-bksp", "^H", "backward-delete-word"),
    ti("ins", "kich1", "__zk_zle__overwrite_mode_toggle"),
    ti("ins", "kIC", "__zk_zle__overwrite_mode_toggle"),
    lit("ins", "^[[2~", "__zk_zle__overwrite_mode_toggle"),
    ti("del", "kdch1", "delete-char"),
    ti("del", "kDC", "delete-char"),
    lit("del", "^[[3~", "delete-char"),
    ti("ctrl-del", "kDC5", "delete-word"),
    lit("ctrl-del", "^[[3^", "delete-word"),
    ti("home", "khome", "beginning-of-line"),
    # Never runs: kHOME is not a terminfo capability (Known bug #7); kept as documentation.
    ti("home", "kHOME", "beginning-of-line"),
    lit("home", "^[OH", "beginning-of-line"),
    lit("home", "^[[H", "beginning-of-line"),
    lit("home", "^[[1;2H", "beginning-of-line"),
    ti("end", "kend", "end-of-line"),
    ti("end", "kEND", "end-of-line"),
    lit("end", "^[OF", "end-of-line"),
    lit("end", "^[[F", "end-of-line"),
    lit("end", "^[[1;2F", "end-of-line"),
    lit("ctrl-home", "^[[1;5H", "__zk_zle__move_to_beginning_of_buffer"),
    lit("ctrl-home", "^[[7^", "__zk_zle__move_to_beginning_of_buffer"),
    lit("ctrl-end", "^[[1;5F", "__zk_zle__move_to_end_of_buffer"),
    lit("ctrl-end", "^[[8^", "__zk_zle__move_to_end_of_buffer"),
    ti("up", "kcuu1", "up-line-or-history"),
    ti("up", "kUP", "up-line-or-history"),
    lit("up", "^[[A", "up-line-or-history"),
    ti("down", "kcud1", "down-line-or-history"),
    ti("down", "kDN", "down-line-or-history"),
    lit("down", "^[[B", "down-line-or-history"),
    ti("right", "kcuf1", "forward-char"),
    ti("right", "kRIT", "forward-char"),
    lit("right", "^[[C", "forward-char"),
    ti("left", "kcub1", "backward-char"),
    ti("left", "kLFT", "backward-char"),
    lit("left", "^[[D", "backward-char"),
    ti("ctrl-left", "kLFT5", "backward-word"),
    lit("ctrl-left", "^[Od", "backward-word"),
    ti("ctrl-right", "kRIT5", "forward-word"),
    pytest.param(
        *lit("ctrl-right", "^[Oc", "forward-word"),
        marks=pytest.mark.xfail(reason="Known bug #1: Ctrl+→ ^[Oc bound to forward-char"),
    ),
    lit("ctrl-alt-left", "^[[1;7D", "beginning-of-line"),
    lit("ctrl-alt-left", "^[^[Od", "beginning-of-line"),
    lit("ctrl-alt-right", "^[[1;7C", "end-of-line"),
    lit("ctrl-alt-right", "^[^[Oc", "end-of-line"),
    lit("ctrl-d", "^D", "__zk_zle__send_break"),
    lit("ctrl-f", "^F", "__zk_zle__insert_files"),
    lit("ctrl-l", "^L", "__zk_zle__clear_screen"),
    lit("ctrl-p", "^P", "copy-prev-shell-word"),
    lit("ctrl-r", "^R", "history-incremental-search-backward"),
    lit("ctrl-t", "^T", "__zk_zle__dirstack"),
    lit("ctrl-u", "^U", "kill-whole-line"),
    lit("ctrl-v", "^V", "__zk_zle__paste"),
    lit("ctrl-y", "^Y", "redo"),
    lit("ctrl-z", "^Z", "undo"),
    lit("space", " ", "magic-space"),
    lit("paste", "^[[200~", "bracketed-paste"),
    lit("enter", "^M", "accept-line"),
    lit("enter", "^J", "accept-line"),
    lit("ctrl-enter", "^[[27;5;13~", "accept-and-hold"),
    lit("shift-enter", "^[[27;2;13~", "__zk_zle__add_eol"),
    lit("shift-enter", "^[OM", "__zk_zle__add_eol"),
    lit("ctrl-quote", "^[[27;5;39~", "quote-line"),
    ("esc-quote:^['", '"^[\'"', "quote-line"),
]

PG_WORDS = {
    "up": ("'^[[5~'", "'^[[5;5~'", "'^[[5^'"),
    "down": ("'^[[6~'", "'^[[6;5~'", "'^[[6^'"),
}

_cache: dict[tuple, dict[str, str | None]] = {}


def _row(row):
    return row.values if hasattr(row, "values") else row


def widgets(zsh_run, term: str, zstyles=()) -> dict[str, str | None]:
    key = (term, tuple(zstyles))
    if key in _cache:
        return _cache[key]
    lines = []
    for rid, word, _ in map(_row, ROWS):
        query = '${${(z)"$(bindkey -M main -- %s)"}[2]}' % word
        if word.startswith('"$terminfo['):
            cap = word[len('"$terminfo['):-2]
            lines.append(f'if (( ! ${{+terminfo[{cap}]}} )); then print -r -- "{rid}"$TAB"-"; '
                         f'else print -r -- "{rid}"$TAB{query}; fi')
        else:
            lines.append(f'print -r -- "{rid}"$TAB{query}')
    r = zsh_run("TAB=$'\\t'\n" + "\n".join(lines), plugins=["zle"], zstyles=zstyles, env={"TERM": term})
    result: dict[str, str | None] = {}
    for line in r.out.splitlines():
        rid, _, widget = line.partition("\t")
        result[rid] = None if widget == "-" else widget
    _cache[key] = result
    return result


def _ids():
    return [_row(r)[0] for r in ROWS]


def test_row_ids_are_unique():
    ids = _ids()
    assert len(ids) == len(set(ids))


@pytest.mark.parametrize("term,rid,expected", [
    pytest.param(t, _row(r)[0], _row(r)[2], id=f"{t}-{_row(r)[0]}",
                 marks=getattr(r, "marks", ()))
    for t in TERMS for r in ROWS
])
def test_binding(zsh_run, term, rid, expected):
    got = widgets(zsh_run, term)
    assert rid in got, f"no output for {rid}"
    if got[rid] is None:
        pytest.skip(f"{term} lacks the terminfo capability for {rid}")
    assert got[rid] == expected


@pytest.mark.parametrize(
    "zstyles,up,down",
    [
        pytest.param((), "history-beginning-search-backward", "history-beginning-search-forward", id="default"),
        pytest.param(
            (":plugin:zk_zle use-history-substring-search yes",),
            "history-substring-search-up",
            "history-substring-search-down",
            id="substring",
        ),
    ],
)
def test_history_search_widgets(zsh_run, zstyles, up, down):
    expected = {**{w: up for w in PG_WORDS["up"]}, **{w: down for w in PG_WORDS["down"]}}
    snippet = "\n".join(
        'print -r -- %s$\'\\t\'${${(z)"$(bindkey -M main -- %s)"}[2]}' % (w, w) for w in expected
    )
    r = zsh_run(snippet, plugins=["zle"], zstyles=zstyles)
    got = dict(line.split("\t") for line in r.out.splitlines())
    assert got == {w.strip("'"): v for w, v in expected.items()}


def test_wordchars_exclude_slash_and_dot(zsh_run):
    out = zsh_run('print -r -- "$WORDCHARS"', plugins=["zle"]).out
    assert "/" not in out
    assert "." not in out
