"""Tier-2 runner: an interactive zsh on a pty, synchronised via OSC markers."""

import io
import re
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


def _marker_re(kind: str) -> re.Pattern[bytes]:
    return re.compile(rb"\x1b\]9999;" + kind.encode() + rb";(\d+)\x07")


READY_RE = _marker_re("ready")
DUMP_RE = _marker_re("dump")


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
        self._last = {"ready": 0, "dump": 0}
        (sandbox.zdotdir / ".zshrc").write_text(preamble)
        self._child = pexpect.spawn(
            ZSH,
            ["-d", "-i"],
            env=sandbox.env_with(env),
            cwd=str(sandbox.home),
            dimensions=(rows, columns),
            timeout=timeout,
        )
        # Marker sync makes pexpect's default 50 ms pre-send delay pointless.
        self._child.delaybeforesend = None
        self._child.logfile_read = self._log
        try:
            self.startup = self.wait_ready()
        except BaseException:
            self._child.close(force=True)
            raise

    @property
    def transcript(self) -> bytes:
        return self._log.getvalue()

    @property
    def alive(self) -> bool:
        return self._child.isalive()

    def type(self, *keys: str | bytes) -> None:
        for key in keys:
            self._child.send(key.encode() if isinstance(key, str) else key)

    def _fail(self, what: object, reason: str = "timed out") -> SessionTimeout:
        return SessionTimeout(
            f"{reason} after {self._timeout}s waiting for {what!r}\n"
            f"--- transcript tail ---\n{self.transcript[-2000:]!r}"
        )

    def expect(self, data: bytes) -> bytes:
        try:
            self._child.expect_exact(data)
        except pexpect.TIMEOUT:
            raise self._fail(data) from None
        except pexpect.EOF:
            raise self._fail(data, "hit EOF") from None
        before: bytes = self._child.before
        # Ready markers consumed here must still advance the counter.
        for m in READY_RE.finditer(before):
            self._last["ready"] = max(self._last["ready"], int(m.group(1)))
        return before

    def _wait_marker(self, kind: str) -> bytes:
        """Wait for a `kind` marker newer than any seen; stale ones are skipped.

        Ready markers inside the consumed output also advance the ready counter.
        """
        pattern = READY_RE if kind == "ready" else DUMP_RE
        seen = b""
        while True:
            try:
                self._child.expect(pattern)
            except pexpect.TIMEOUT:
                raise self._fail(f"{kind} marker > {self._last[kind]}") from None
            except pexpect.EOF:
                raise self._fail(f"{kind} marker > {self._last[kind]}", "hit EOF") from None
            seen += self._child.before
            n = int(self._child.match.group(1))
            if n > self._last[kind]:
                self._last[kind] = n
                for m in READY_RE.finditer(seen):
                    self._last["ready"] = max(self._last["ready"], int(m.group(1)))
                return self._child.before

    def wait_ready(self) -> bytes:
        return self._wait_marker("ready")

    def _barrier(self) -> None:
        """Round-trip the dump key so every earlier prompt's marker is consumed."""
        self.type(DUMP_KEY)
        self._wait_marker("dump")

    def run(self, cmd: str) -> bytes:
        self._barrier()
        self.type(cmd, "\r")
        return self.wait_ready()

    def buffer(self) -> Buffer:
        self._barrier()
        raw = (self._sandbox.root / "dump").read_bytes().decode()
        cursor, _, text = raw.partition("\0")
        return Buffer(text, int(cursor))

    def close(self) -> None:
        # force=True signals only the zsh pid. That suffices: monitor-mode jobs get their own
        # process groups and zsh HUPs them on exit (test_daemon_exits_with_session covers
        # gitstatusd).
        self._child.close(force=True)
