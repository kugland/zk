import pytest
from harness.gitfmt import STYLES, seg

START = "start -e -s-1 -u-1 -c-1 -d-1 -m5000 MY"
PRECMD = "__zk_git__precmd"


def write_vcs(sandbox, **fields):
    fields = {"RESULT": "ok-sync", **fields}
    (sandbox.root / "vcs_status").write_text("".join(f"{k}={v}\n" for k, v in fields.items()))


def calls(sandbox):
    log = sandbox.root / "gitstatus.log"
    return log.read_text().splitlines() if log.exists() else []


@pytest.fixture
def run_in_repo(sandbox, zsh_run):
    (sandbox.home / "repo" / ".git").mkdir(parents=True)

    def run(snippet, **kw):
        kw.setdefault("setup", "")
        return zsh_run(snippet, plugins=["gitstatus"], zstyles=STYLES, gitstatus="fake", **kw)

    return run


def status_of(run_in_repo, sandbox, **fields):
    write_vcs(sandbox, **fields)
    r = run_in_repo(f'cd repo; {PRECMD}; print -rn -- "$__zk_git__status"')
    assert r.status == 0, r.err
    return r.out


@pytest.mark.parametrize("fields,expected", [
    pytest.param({"LOCAL_BRANCH": "main"}, " git main", id="branch"),
    pytest.param({"TAG": "v1.0"}, " git #v1.0", id="tag"),
    pytest.param({"COMMIT": "0123456789abcdef"}, " git @01234567", id="commit"),
    pytest.param({"LOCAL_BRANCH": "abcdefghijkl" + "X" * 20 + "mnopqrstuvwx"},
                 " git abcdefghijkl…mnopqrstuvwx", id="long_name"),
    pytest.param({"LOCAL_BRANCH": "b" * 32}, " git " + "b" * 32, id="32_chars_kept"),
    pytest.param({"LOCAL_BRANCH": "100%"}, " git 100%%", id="percent_escaped"),
    pytest.param(
        {"LOCAL_BRANCH": "main", "STASHES": 1, "NUM_STAGED": 2, "NUM_UNSTAGED": 3,
         "NUM_UNTRACKED": 4, "NUM_CONFLICTED": 5, "COMMITS_BEHIND": 6, "COMMITS_AHEAD": 7,
         "PUSH_COMMITS_BEHIND": 8, "PUSH_COMMITS_AHEAD": 9, "ACTION": "merge"},
        " git main" + seg("*", 1) + seg("+", 2) + seg("~", 3) + seg("?", 4) + seg("!", 5)
        + seg("<", 6) + seg(">", 7) + seg("{", 8) + seg("}", 9) + seg("A:", "merge"),
        id="counters"),
    pytest.param({"LOCAL_BRANCH": "main", "STASHES": 0, "NUM_STAGED": 0}, " git main",
                 id="zero_counters_hidden"),
    pytest.param({"LOCAL_BRANCH": "main", "HAS_UNSTAGED": -1}, " git main (large)",
                 id="large_repo"),
    pytest.param({"RESULT": "tout", "LOCAL_BRANCH": "main"}, "", id="not_ok_result"),
])
def test_status_formatting(run_in_repo, sandbox, fields, expected):
    assert status_of(run_in_repo, sandbox, **fields) == expected


def test_starts_once(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f"cd repo; {PRECMD}; {PRECMD}; {PRECMD}")
    assert r.status == 0, r.err
    assert calls(sandbox) == [START, "query MY", "query MY", "query MY"]


def test_failed_start_is_retried(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f'cd repo; : >| $ZK_TEST_ROOT/start_fails; {PRECMD}; '
                    f'rm $ZK_TEST_ROOT/start_fails; {PRECMD}; print -rn -- "$__zk_git__status"')
    assert r.status == 0, r.err
    assert calls(sandbox) == [START, START, "query MY"]
    assert r.out == " git main"


def test_not_started_outside_repo(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f'{PRECMD}; print -rn -- "$__zk_git__status"')
    assert calls(sandbox) == []
    assert r.out == ""


def test_starts_without_gitstatusd_on_path(run_in_repo, sandbox):
    # Upstream gitstatus finds its daemon via GITSTATUS_DAEMON, its usrbin/ or its cache dir;
    # it is never required to be on $PATH.
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f'rm -f -- $ZK_TEST_ROOT/bin/gitstatusd; rehash; cd repo; {PRECMD}; '
                    'print -rn -- "$__zk_git__status"')
    assert r.status == 0, r.err
    assert calls(sandbox) == [START, "query MY"]
    assert r.out == " git main"


def test_noop_without_gitstatus_plugin(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f"unfunction gitstatus_start gitstatus_stop gitstatus_query; cd repo; {PRECMD}")
    assert r.status == 0, r.err
    assert r.err == ""
    assert calls(sandbox) == []


def test_worktree_git_file_is_a_repo(sandbox, zsh_run):
    repo = sandbox.home / "repo"
    repo.mkdir()
    (repo / ".git").write_text("gitdir: /nowhere\n")
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = zsh_run(f"cd repo; {PRECMD}", plugins=["gitstatus"], zstyles=STYLES, gitstatus="fake")
    assert r.status == 0, r.err
    assert calls(sandbox)[0].startswith("start")


def test_stops_when_styles_removed(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f'cd repo; {PRECMD}; zstyle -d :plugin:zk_git; {PRECMD}; '
                    'print -rn -- "$__zk_git__status"')
    assert r.status == 0, r.err
    assert calls(sandbox)[-1] == "stop MY"
    assert r.out == ""


def at(t, cmd):
    """Run cmd with EPOCHSECONDS frozen at 1000000 + t, so idle boundaries are exact."""
    return f"() {{ local -h EPOCHSECONDS=$(( 1000000 + {t} )); {cmd} }}; "


@pytest.mark.parametrize("idle,stops", [(601, True), (600, False)], ids=["601-stop", "600-keep"])
def test_stops_after_idle_outside_repo(run_in_repo, sandbox, idle, stops):
    # Driven by precmd alone: zsh never runs periodic hooks unless $PERIOD is set.
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo("unset PERIOD; cd repo; " + at(0, PRECMD) + "cd ..; " + at(idle, PRECMD)
                    + "true")
    assert r.status == 0, r.err
    if stops:
        assert calls(sandbox) == [START, "query MY", "stop MY"]
    else:
        assert calls(sandbox) == [START, "query MY"]


def test_restarts_after_idle_stop(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo("cd repo; " + at(0, PRECMD) + "cd ..; " + at(601, PRECMD)
                    + at(602, PRECMD) + "cd repo; " + at(603, PRECMD))
    assert r.status == 0, r.err
    assert calls(sandbox) == [START, "query MY", "stop MY", START, "query MY"]


def test_kept_while_idle_inside_repo(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo("cd repo; " + at(0, PRECMD) + at(3600, PRECMD))
    assert r.status == 0, r.err
    assert calls(sandbox) == [START, "query MY", "query MY"]


def test_idle_check_without_gitstatus_stop(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo("cd repo; " + at(0, PRECMD) + "unfunction gitstatus_stop; cd ..; "
                    + at(601, PRECMD) + "true")
    assert r.status == 0, r.err
    assert r.err == ""


def test_restarts_daemon_when_repo_replaced(run_in_repo, sandbox):
    write_vcs(sandbox, LOCAL_BRANCH="main")
    r = run_in_repo(f"cd repo; {PRECMD}; cd ..; mkdir repo.new; rm -rf repo/.git; "
                    f"mv repo.new repo/.git; cd repo; {PRECMD}")
    assert r.status == 0, r.err
    assert calls(sandbox) == [START, "query MY", "stop MY", START, "query MY"]
