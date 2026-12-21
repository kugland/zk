"""Shared gitstatus zstyles and status-segment formatting for the gitstatus test modules."""

STYLES = [
    ":plugin:zk_git identifier git",
    ":plugin:zk_git styles WHERE_TAG '#' WHERE_COMMIT '@' STASHES '*' NUM_STAGED + "
    "NUM_UNSTAGED '~' NUM_UNTRACKED '?' NUM_CONFLICTED '!' COMMITS_BEHIND '<' "
    "COMMITS_AHEAD '>' PUSH_COMMITS_BEHIND '{' PUSH_COMMITS_AHEAD '}' ACTION A: "
    "LARGE_REPO '(large)'",
]


def seg(style, value):
    return f" {style}{value}%b%f%{{\x1b[0m%}}"
