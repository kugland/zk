"""Tier-1 runner: one non-interactive `zsh -f -c` per call, no controlling tty."""

import os
import signal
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
    with subprocess.Popen(
        [ZSH, "-f", "-c", script + "\n" + textwrap.dedent(snippet)],
        cwd=sandbox.home,
        env=sandbox.env_with(env),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    ) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            # The shell leads its own session/group; kill background children too.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.communicate()
            raise subprocess.TimeoutExpired(exc.cmd, timeout, exc.output, exc.stderr) from None
    return Result(out, err, proc.returncode)
