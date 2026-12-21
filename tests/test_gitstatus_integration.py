import os
import shutil
import subprocess
import time

import pytest
from harness.gitfmt import STYLES, seg

pytestmark = pytest.mark.integration

GIT_ENV = {
    **{k: v for k, v in os.environ.items()
       if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")},
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
}


def git(repo, *args):
    if shutil.which("git") is None:
        pytest.skip("git not installed")
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=zk", "-c", "user.email=zk@example.invalid", *args],
        check=True, capture_output=True, env=GIT_ENV,
    )


def make_repo(repo, branch, *, staged=(), untracked=()):
    repo.mkdir()
    git(repo, "init", "-q", "-b", branch)
    git(repo, "commit", "-q", "--allow-empty", "-m", "init")
    for name in (*staged, *untracked):
        (repo / name).write_text(name)
    if staged:
        git(repo, "add", "--", *staged)


@pytest.fixture
def session(zsh_session):
    return zsh_session(plugins=["gitstatus"], zstyles=STYLES, gitstatus="real", timeout=10)


def status(s, sandbox, timeout=5.0):
    # The status is computed in precmd, so run a no-op first to refresh it. The daemon
    # starts on the first precmd with a short handshake timeout, so poll until it answers.
    out = sandbox.root / "gitstatus.out"
    deadline = time.monotonic() + timeout
    while True:
        s.run("true")
        s.run('print -rn -- "$__zk_git__status" >| $ZK_TEST_ROOT/gitstatus.out')
        value = out.read_text()
        if value or time.monotonic() >= deadline:
            return value


def test_clean_repo(session, sandbox):
    make_repo(sandbox.home / "repo", "main")
    session.run("cd repo")
    assert status(session, sandbox) == " git main"


def test_dirty_repo(session, sandbox):
    make_repo(sandbox.home / "repo", "main", staged=["a"], untracked=["b", "c"])
    session.run("cd repo")
    assert status(session, sandbox) == " git main" + seg("+", 1) + seg("?", 2)


# Regression guard for 555708f: tests/test_gitstatus.py::test_restarts_daemon_when_repo_replaced.
def test_replaced_repo_at_same_path(session, sandbox):
    repo = sandbox.home / "repo"
    make_repo(repo, "main", untracked=["a"])
    session.run("cd repo")
    assert status(session, sandbox) == " git main" + seg("?", 1)
    shutil.rmtree(repo)
    make_repo(repo, "other", staged=["a"], untracked=["b", "c"])
    # The shell's cwd is the deleted directory; re-enter the new one at the same path.
    session.run('cd -- "$PWD"')
    assert status(session, sandbox) == " git other" + seg("+", 1) + seg("?", 2)


def test_daemon_exits_with_session(session, sandbox):
    make_repo(sandbox.home / "repo", "main")
    session.run("cd repo")
    status(session, sandbox)
    session.run("print -r -- $GITSTATUS_DAEMON_PID_MY >| $ZK_TEST_ROOT/pid.out")
    # The plugin reports the daemon's process *group* id; the group leader is a
    # short-lived wrapper, so liveness is checked on the group, not on the pid.
    pgid = int((sandbox.root / "pid.out").read_text())
    os.killpg(pgid, 0)
    session.close()
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.05)
    pytest.fail(f"gitstatusd group {pgid} still running 5 s after the session closed")
