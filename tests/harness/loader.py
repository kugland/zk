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
    if gitstatus is not None:
        raise NotImplementedError("gitstatus modes arrive in a later task")
    if interactive:
        raise NotImplementedError("interactive preamble arrives in a later task")
    lines = [
        f"export PATH={shlex.quote(str(sandbox.bin))}",
        f"source {shlex.quote(str(STUBS / 'zsh-defer.zsh'))}",
        *(f"zstyle {line}" for line in zstyles),
        setup,
        *(_load(p) for p in plugins),
    ]
    return "\n".join(lines)
