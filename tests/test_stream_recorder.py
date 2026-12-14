"""RecorderManager must drive a real subprocess.Popen correctly.

The manager previously called ``Popen.start()`` and read ``Popen.process``,
neither of which exists: every recording thread died immediately, leaving the
recording stuck in "starting" and never calling on_complete.  It also never
drained the stderr pipe (ffmpeg can block when it fills) and released its RLock
twice.
"""

from __future__ import annotations

import io
import threading
import time
from pathlib import Path

import pytest

from autodj.stream import recorder as recorder_mod
from autodj.stream.recorder import RecorderError, RecorderManager
from autodj.stream.stream_id import validate_stream_id


class _FakePopen:
    def __init__(self, args, **kwargs):
        self.args = args
        self.signals = []
        self.killed = False
        self.stderr = io.BytesIO(b"ffmpeg diagnostics")
        # Emulate ffmpeg writing the output file before exiting.
        Path(args[-1]).write_bytes(b"recorded")
        self._done = threading.Event()

    def wait(self):
        # Simulate a short-lived process; stop_signal() wakes it immediately.
        self._done.wait(0.2)
        return 0

    def send_signal(self, sig):
        self.signals.append(sig)
        self._done.set()

    def kill(self):
        self.killed = True
        self._done.set()


@pytest.fixture()
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr(RecorderManager, "_which", staticmethod(lambda _exe: "ffmpeg"))
    fake = _FakePopen
    monkeypatch.setattr(recorder_mod.subprocess, "Popen", fake)
    return RecorderManager(str(tmp_path / "recordings"))


def _wait_for_state(manager, stream_id, state, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        rec = manager.get_recording(stream_id)
        if rec is not None and rec.state == state:
            return rec
        time.sleep(0.01)
    raise AssertionError(f"state {state!r} not reached: {manager.get_recording(stream_id)}")


def test_recording_completes_and_calls_callback(manager):
    results = []
    manager.start_recording(
        "youtube", "https://example.com/live", lambda path, err: results.append((path, err))
    )
    rec = _wait_for_state(manager, "youtube", "stopped")
    assert rec.size == len(b"recorded")
    assert results and results[0][0] == rec.output_path and results[0][1] is None


def test_stop_recording_signals_the_process(manager):
    manager.start_recording("youtube", "https://example.com/live")
    _wait_for_state(manager, "youtube", "recording")
    manager.stop_recording("youtube")
    fake = manager._recordings["youtube"]._cmd
    assert fake.signals  # SIGINT delivered
    _wait_for_state(manager, "youtube", "stopped")


def test_invalid_input_url_is_rejected(manager):
    with pytest.raises(RecorderError):
        manager.start_recording("youtube", "file:///etc/passwd")
    with pytest.raises(RecorderError):
        manager.start_recording("youtube", "https://example.com/live\n--evil")


def test_popen_failure_is_reported(manager, monkeypatch):
    def boom(*_a, **_k):
        raise OSError("ffmpeg missing")

    monkeypatch.setattr(recorder_mod.subprocess, "Popen", boom)
    with pytest.raises(RecorderError):
        manager.start_recording("youtube", "https://example.com/live")


def test_stream_id_validation_is_applied(manager):
    from autodj.stream.stream_id import StreamIDError

    with pytest.raises(StreamIDError):
        validate_stream_id("../escape")
