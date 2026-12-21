"""Tier-1 runner: one non-interactive `zsh -f -c` per call, no controlling tty."""

import subprocess
import textwrap
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from .loader import preamble
from .sandbox import ZSH, Sandbox


@dataclass(frozen=True)
class Result:
    stdout: bytes
    stderr: bytes
    status: int

    @property
    def out(self) -> str:
        return self.stdout.decode()

    @property
    def err(self) -> str:
        return self.stderr.decode()


def zsh_run(
    sandbox: Sandbox,
    snippet: str,
    *,
    plugins: Sequence[str] = (),
    zstyles: Sequence[str] = (),
    setup: str = "",
    env: Mapping[str, str | None] | None = None,
    tools: Sequence[str] = (),
    fakes: Sequence[str] = (),
    gitstatus: Literal["fake", "real"] | None = None,
    timeout: float = 10.0,
) -> Result:
    sandbox.add_tools(tools)
    sandbox.add_fakes(fakes)
    script = preamble(sandbox, plugins=plugins, zstyles=zstyles, setup=setup, gitstatus=gitstatus)
    p = subprocess.run(
        [ZSH, "-f", "-c", script + "\n" + textwrap.dedent(snippet)],
        cwd=sandbox.home,
        env=sandbox.env_with(env),
        capture_output=True,
        timeout=timeout,
        start_new_session=True,
    )
    return Result(p.stdout, p.stderr, p.returncode)
