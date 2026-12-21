"""Hermetic sandbox: private HOME/ZDOTDIR/XDG dirs and a PATH holding only symlinks."""

import functools
import os
import shutil
from collections.abc import Iterable, Mapping
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
STUBS = Path(__file__).resolve().parent / "stubs"
ZSH = shutil.which("zsh") or ""
BASE_TOOLS = ("zsh", "base64", "cat", "ls", "mkdir", "rm", "mv", "date", "sed",
              "sort", "uniq", "env", "true", "false", "stty")


@functools.cache
def _host_tool(name: str) -> str | None:
    return shutil.which(name, path=os.environ["PATH"])


class Sandbox:
    def __init__(self, root: Path):
        self.root = root
        self.home = root / "home"
        self.zdotdir = root / "zdotdir"
        self.bin = root / "bin"
        self.env: dict[str, str] = {}

    @classmethod
    def create(cls, root: Path) -> "Sandbox":
        sb = cls(root)
        for d in ("home", "zdotdir", "bin", "cache", "data", "tmp"):
            (root / d).mkdir(parents=True, exist_ok=True)
        run = root / "run"
        run.mkdir(exist_ok=True)
        run.chmod(0o700)
        for name in BASE_TOOLS:
            path = _host_tool(name)
            if path is None:
                raise RuntimeError(f"base tool {name!r} not found on PATH")
            sb.link(name, Path(path))
        sb.env = {
            "HOME": str(sb.home),
            "ZDOTDIR": str(sb.zdotdir),
            "XDG_CACHE_HOME": str(root / "cache"),
            "XDG_DATA_HOME": str(root / "data"),
            "XDG_RUNTIME_DIR": str(run),
            "TMPDIR": str(root / "tmp"),
            "TERM": "xterm-256color",
            "LANG": "C.UTF-8",
            "PATH": str(sb.bin),
            "__ETC_ZSHENV_SOURCED": "1",
            "ZK_TEST_ROOT": str(root),
            "ZK_TEST_DUMP": str(root / "dump"),
        }
        if "ZK_TEST_GITSTATUS" in os.environ:
            sb.env["ZK_TEST_GITSTATUS"] = os.environ["ZK_TEST_GITSTATUS"]
        return sb

    def link(self, name: str, target: Path) -> None:
        dest = self.bin / name
        dest.unlink(missing_ok=True)
        dest.symlink_to(target)

    def add_tools(self, names: Iterable[str]) -> None:
        for name in names:
            path = _host_tool(name)
            if path is None:
                pytest.skip(f"{name} not installed")
            self.link(name, Path(path))

    def add_fakes(self, names: Iterable[str]) -> None:
        for name in names:
            self.link(name, STUBS / "bin" / name)

    def env_with(self, overrides: Mapping[str, str | None] | None = None) -> dict[str, str]:
        env = dict(self.env)
        for key, value in (overrides or {}).items():
            if value is None:
                env.pop(key, None)
            else:
                env[key] = value
        return env
