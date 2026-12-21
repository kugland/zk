import functools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from harness import run  # noqa: E402
from harness.loader import preamble  # noqa: E402
from harness.session import ZshSession  # noqa: E402
from harness.sandbox import Sandbox  # noqa: E402


@pytest.fixture
def sandbox(tmp_path):
    return Sandbox.create(tmp_path)


@pytest.fixture
def zsh_run(sandbox):
    return functools.partial(run.zsh_run, sandbox)


@pytest.fixture
def zsh_session(sandbox):
    sessions = []

    def make(*, plugins=(), zstyles=(), setup="", env=None, tools=(), fakes=(),
             gitstatus=None, columns=80, rows=24, timeout=5.0):
        sandbox.add_tools(tools)
        sandbox.add_fakes(fakes)
        script = preamble(sandbox, plugins=plugins, zstyles=zstyles, setup=setup,
                          gitstatus=gitstatus, interactive=True)
        session = ZshSession(sandbox, script, env=env, columns=columns, rows=rows,
                             timeout=timeout)
        sessions.append(session)
        return session

    yield make
    for session in sessions:
        session.close()
