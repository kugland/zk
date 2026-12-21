import functools
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from harness import run  # noqa: E402
from harness.sandbox import Sandbox  # noqa: E402


@pytest.fixture
def sandbox(tmp_path):
    return Sandbox.create(tmp_path)


@pytest.fixture
def zsh_run(sandbox):
    return functools.partial(run.zsh_run, sandbox)
