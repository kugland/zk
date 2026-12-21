"""Builds the zsh preamble that loads zk plugins inside a sandbox."""

import shlex
from collections.abc import Sequence
from typing import Literal

from .sandbox import REPO, STUBS, Sandbox

PLUGINS = ("zle", "history", "gitstatus", "windowtitle", "aliases", "sanetty", "completion")


def _load(name: str) -> str:
    if name in PLUGINS:
        d = shlex.quote(str(REPO / name))
        f = shlex.quote(str(REPO / name / f"zk_{name}.plugin.zsh"))
        return f"fpath=({d} $fpath); source {f}"
    if name == "prompt" or name.startswith("prompt:"):
        preset = name.partition(":")[2] or "simple"
        d = shlex.quote(str(REPO / "prompt"))
        return f"fpath=({d} $fpath); autoload -Uz promptinit; promptinit; prompt zk {shlex.quote(preset)}"
    raise ValueError(f"unknown plugin: {name!r}")


def preamble(
    sandbox: Sandbox,
    *,
    plugins: Sequence[str] = (),
    zstyles: Sequence[str] = (),
    setup: str = "",
    gitstatus: Literal["fake", "real"] | None = None,
    interactive: bool = False,
) -> str:
    if gitstatus == "real":
        raise NotImplementedError("real gitstatus arrives in a later task")
    gitstatus_lines: list[str] = []
    if gitstatus == "fake":
        sandbox.add_fakes(["gitstatusd"])
        gitstatus_lines = [f"source {shlex.quote(str(STUBS / 'gitstatus-fake.zsh'))}"]
    lines = [
        f"export PATH={shlex.quote(str(sandbox.bin))}",
        f"source {shlex.quote(str(STUBS / 'zsh-defer.zsh'))}",
        *gitstatus_lines,
        *(f"zstyle {line}" for line in zstyles),
        setup,
        *(_load(p) for p in plugins),
        *([f"source {shlex.quote(str(STUBS / 'session-hooks.zsh'))}"] if interactive else []),
    ]
    return "\n".join(lines)
