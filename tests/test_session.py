import time

import pytest
from harness import keys
from harness.session import Buffer, SessionTimeout


def test_buffer_reflects_typed_text(zsh_session):
    s = zsh_session(); s.type("echo hi")
    assert s.buffer() == Buffer("echo hi", 7)

def test_buffer_twice_returns_fresh_state(zsh_session):
    s = zsh_session(); s.type("a"); s.buffer(); s.type("b")
    assert s.buffer() == Buffer("ab", 2)

def test_buffer_cursor_counts_characters(zsh_session):
    s = zsh_session(); s.type("é€x", keys.LEFT)
    assert s.buffer() == Buffer("é€x", 2)

def test_run_returns_command_output(zsh_session):
    assert b"42\r\n" in zsh_session().run("print -r -- $((6*7))")

def test_session_starts_in_home(zsh_session, sandbox):
    assert f"{sandbox.home}|{sandbox.home}".encode() in zsh_session().run('print -r -- "$PWD|$HOME"')

def test_expect_times_out_with_transcript(zsh_session):
    s = zsh_session(timeout=0.5); t0 = time.monotonic()
    with pytest.raises(SessionTimeout, match="never-appears"):
        s.expect(b"never-appears")
    assert time.monotonic() - t0 < 3

def test_close_terminates_process(zsh_session):
    s = zsh_session(); s.close()
    assert not s.alive
    s.close()  # idempotent

def test_run_ignores_unconsumed_prompt(zsh_session):
    s = zsh_session(); s.type("true", keys.ENTER)
    assert b"42\r\n" in s.run("print -r -- $((6*7))")

def test_startup_failure_reports_transcript(zsh_session):
    with pytest.raises(SessionTimeout) as excinfo:
        zsh_session(setup="print -r -- STARTUP-BYTES; exit 3")
    msg = str(excinfo.value)
    assert "transcript tail" in msg
    assert "STARTUP-BYTES" in msg

def test_expect_across_ready_marker_keeps_counter(zsh_session):
    s = zsh_session()
    s.type("print -r -- one", keys.ENTER, "print -r -- two", keys.ENTER)
    s.expect(b"two\r\n")  # consumes the prompt marker printed after "one"
    assert s._last["ready"] == 2
    s.wait_ready()
    assert b"42\r\n" in s.run("print -r -- $((6*7))")
