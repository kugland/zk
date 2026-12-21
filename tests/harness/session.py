"""Tier-2 runner: an interactive zsh on a pty, synchronised via OSC markers."""

import io
from collections.abc import Mapping
from dataclasses import dataclass

import pexpect

from .sandbox import ZSH, Sandbox

DUMP_KEY = "\x1b[9999~"


class SessionTimeout(AssertionError):
    pass


@dataclass(frozen=True)
class Buffer:
    text: str
    cursor: int


def _marker(kind: str, n: int) -> bytes:
    return f"\x1b]9999;{kind};{n}\x07".encode()


class ZshSession:
    def __init__(
        self,
        sandbox: Sandbox,
        preamble: str,
        *,
        env: Mapping[str, str | None] | None = None,
        columns: int = 80,
        rows: int = 24,
        timeout: float = 5.0,
    ):
        self._sandbox = sandbox
        self._timeout = timeout
        self._log = io.BytesIO()
        self._ready = 0
        self._dumps = 0
        (sandbox.zdotdir / ".zshrc").write_text(preamble)
        self._child = pexpect.spawn(
            ZSH,
            ["-d", "-i"],
            env=sandbox.env_with(env),
            cwd=str(sandbox.home),
            dimensions=(rows, columns),
            timeout=timeout,
        )
        self._child.logfile_read = self._log
        self.startup = self.wait_ready()

    @property
    def transcript(self) -> bytes:
        return self._log.getvalue()

    @property
    def alive(self) -> bool:
        return self._child.isalive()

    def type(self, *keys: str | bytes) -> None:
        for key in keys:
            self._child.send(key.encode() if isinstance(key, str) else key)

    def expect(self, data: bytes) -> bytes:
        try:
            self._child.expect_exact(data)
        except (pexpect.TIMEOUT, pexpect.EOF) as exc:
            reason = "timed out" if isinstance(exc, pexpect.TIMEOUT) else "hit EOF"
            raise SessionTimeout(
                f"{reason} after {self._timeout}s waiting for {data!r}\n"
                f"--- transcript tail ---\n{self.transcript[-2000:]!r}"
            ) from None
        return self._child.before

    def wait_ready(self) -> bytes:
        self._ready += 1
        return self.expect(_marker("ready", self._ready))

    def run(self, cmd: str) -> bytes:
        self.type(cmd, "\r")
        return self.wait_ready()

    def buffer(self) -> Buffer:
        self._dumps += 1
        self.type(DUMP_KEY)
        self.expect(_marker("dump", self._dumps))
        raw = (self._sandbox.root / "dump").read_bytes().decode()
        cursor, _, text = raw.partition("\0")
        return Buffer(text, int(cursor))

    def close(self) -> None:
        self._child.close(force=True)
