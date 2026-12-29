"""Correlated acknowledgements for MPV mutating IPC calls."""

from __future__ import annotations

import json
import socket

import pytest

from autodj import player as player_mod
from autodj import winpipe
from autodj.config import Config
from autodj.player import MpvPlayer


@pytest.mark.parametrize("windows", [True, False])
@pytest.mark.parametrize(
    "response", ["success", "error", "uncorrelated", "silent", "missing_error"]
)
def test_command_requires_its_own_success_reply(monkeypatch, windows, response):
    p = MpvPlayer(Config())
    p._ipc = "synthetic-pipe"
    # No actual socket/named pipe is created in these transport-independent tests.
    monkeypatch.setattr(player_mod, "_is_windows", lambda: windows)
    monkeypatch.setattr(winpipe, "request", lambda *_args: b"")

    class NoNetwork:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def settimeout(self, _timeout):
            pass

        def connect(self, _name):
            pass

        def sendall(self, _data):
            pass

    monkeypatch.setattr(socket, "socket", lambda *_args: NoNetwork())
    calls = []

    def reply(ipc, data, timeout, request_id):
        calls.append((ipc, timeout, request_id))
        request = json.loads(data)
        assert request["request_id"] == request_id
        assert request["command"] == ["set_property", "pause", True]
        if response == "silent":
            return None
        if response == "uncorrelated":
            request_id += 1
        result = {"request_id": request_id}
        if response != "missing_error":
            result["error"] = "property unavailable" if response == "error" else "success"
        return b'{"event":"tick"}\n' + json.dumps(result).encode() + b"\n"

    monkeypatch.setattr(p, "_ipc_read_windows", reply)
    monkeypatch.setattr(p, "_ipc_read_unix", reply)
    assert p.set_pause(True) is (response == "success")
    assert len(calls) == 1
    assert (p._paused_since is not None) is (response == "success")


@pytest.mark.parametrize("command", ["pause", "volume", "seek"])
def test_late_success_cannot_update_replacement_player(monkeypatch, command):
    p = MpvPlayer(Config())
    p._ipc = "old"
    p._volume = 70

    def replacement(*_args, **_kwargs):
        p._ipc = "new"
        p._pos_cache = (42.0, 123.0)
        return True

    monkeypatch.setattr(p, "_cmd", replacement)
    if command == "pause":
        result = p.set_pause(True)
    elif command == "volume":
        result = p.set_volume(5)
    else:
        result = p.seek(1)
    assert result is False
    assert p._volume == 70
    assert p._paused_since is None
    assert p._pos_cache == (42.0, 123.0)


@pytest.mark.parametrize("clip", [True, False])
def test_quiet_mpv_child_does_not_inherit_parent_stdio(monkeypatch, clip):
    import subprocess

    p = MpvPlayer(Config(audio_fade=False))
    received = {}

    class Child:
        def wait(self, timeout=None):
            return 0

    def spawn(_argv, **kwargs):
        received.update(kwargs)
        return Child()

    monkeypatch.setattr(player_mod.subprocess, "Popen", spawn)
    monkeypatch.setattr(player_mod, "kill_with_parent", lambda *_args: None)
    if clip:
        p.play_file("synthetic.wav")
    else:
        assert p.play("synthetic.wav", 0)
    assert received["stdout"] == subprocess.DEVNULL
    assert received["stderr"] == subprocess.DEVNULL
