"""Player hang-timer and pause-accounting regressions.

* ``mpv_timeout = 0`` means "no timeout" (documented); the implementation used
  to turn it into a zero-second grace and killed tracks longer than metadata.
* ``set_pause`` never recorded paused time, so a long pause counted toward the
  hang limit and got the track terminated and blacklisted.
* a TTS clip ducked volume over the clip's pipe before that pipe existed.
"""

from __future__ import annotations

import time

import pytest

from autodj import player as player_mod
from autodj.player import MpvPlayer


class _Cfg:
    mpv_path = "mpv/mpv.exe"
    audio_device = ""
    audio_fade = False
    audio_fade_in_sec = 0.0
    mpv_timeout = 0.0
    volume = 70


class _Proc:
    def poll(self):
        return 0

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


@pytest.mark.parametrize(("timeout", "expected"), [(0.0, None), (30.0, 130.0)])
def test_zero_timeout_means_no_hang_limit(monkeypatch, timeout, expected):
    cfg = _Cfg()
    cfg.mpv_timeout = timeout
    p = MpvPlayer(cfg)
    seen: dict = {}

    monkeypatch.setattr(player_mod.subprocess, "Popen", lambda *a, **k: _Proc())
    monkeypatch.setattr(MpvPlayer, "_report", lambda *a: None)

    def wait_with_overrun(_p, _source, _started, limit, _duration):
        seen["limit"] = limit
        return 0, False

    monkeypatch.setattr(p, "_wait_with_overrun", wait_with_overrun)
    assert p.play("https://youtu.be/x", 70, duration=100.0) is True
    assert seen["limit"] == expected


def test_pause_time_is_excluded_from_played_time():
    p = MpvPlayer(_Cfg())
    p._ipc = "synthetic-pipe"
    p._cmd = lambda *a, **k: True  # type: ignore[method-assign]
    started = time.monotonic()
    assert p.set_pause(True) is True
    assert p._paused_since is not None
    time.sleep(0.05)
    assert p.set_pause(False) is True
    assert p._paused_since is None
    assert p._paused_total >= 0.04
    assert p._played(started) < 0.04


def test_repeated_pause_does_not_double_count():
    p = MpvPlayer(_Cfg())
    p._ipc = "synthetic-pipe"
    p._cmd = lambda *a, **k: True  # type: ignore[method-assign]
    p.set_pause(True)
    first = p._paused_since
    p.set_pause(True)  # already paused: must not reset the start time
    assert p._paused_since == first


def test_stop_fades_from_live_volume_not_config(monkeypatch):
    cfg = _Cfg()
    cfg.volume = 70
    cfg.audio_fade = True
    cfg.audio_fade_out_sec = 0.5
    p = MpvPlayer(cfg)
    p._ipc = "pipe"
    p.proc = _Proc()
    p._volume = 15
    seen: list[tuple[int, int]] = []
    monkeypatch.setattr(p, "_fade_volume", lambda start, end, _d, _ipc: seen.append((start, end)))
    monkeypatch.setattr(p, "_cmd", lambda *a, **k: True)
    p.stop()
    assert seen and seen[0] == (15, 0)


def test_play_file_ducks_over_the_music_pipe(monkeypatch):
    p = MpvPlayer(_Cfg())

    class _Fake:
        def __init__(self):
            self.pid = 1

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(player_mod.subprocess, "Popen", lambda *a, **k: _Fake())
    monkeypatch.setattr(player_mod, "kill_with_parent", lambda _p: None)
    p._ipc = r"\\.\pipe\music"
    calls: list[str] = []

    def cmd(*args, **kwargs):
        calls.append(args[2] if len(args) > 2 else "?")
        return True

    monkeypatch.setattr(p, "_cmd", cmd)
    p.play_file("clip.wav", duck_volume=20, restore_volume=70, timeout=1.0)
    assert calls == [20, 70]  # duck on the music pipe, then restore on it


def test_play_file_does_nothing_during_shutdown(monkeypatch):
    import threading

    ev = threading.Event()
    ev.set()
    p = MpvPlayer(_Cfg(), stop_evt=ev)
    monkeypatch.setattr(
        player_mod.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn")
    )
    p.play_file("clip.wav", duck_volume=20, restore_volume=70, timeout=1.0)


@pytest.mark.parametrize("binary", ["", "/tools/yt-dlp"])
def test_retry_options_reach_downloader(monkeypatch, binary):
    p = MpvPlayer(_Cfg())
    p.cfg.yt_retries = 4
    p.cfg.yt_fragment_retries = 7
    argv = []
    monkeypatch.setattr(player_mod, "find_ytdlp", lambda *_: binary)
    monkeypatch.setattr(player_mod, "kill_with_parent", lambda _: None)
    monkeypatch.setattr(
        player_mod.subprocess, "Popen", lambda cmd, **kw: argv.extend(cmd) or _Proc()
    )
    assert p.play("https://youtu.be/x", 70)
    assert "--ytdl-raw-options=retries=4,fragment-retries=7" in argv
    assert [a for a in argv if a.startswith("--script-opts=")] == (
        [f"--script-opts=ytdl_hook-ytdl_path={binary}"] if binary else []
    )


def test_failed_spawn_leaves_no_pipe(monkeypatch):
    p = MpvPlayer(_Cfg())

    def fail(*args, **kwargs):
        raise OSError

    monkeypatch.setattr(player_mod.subprocess, "Popen", fail)
    with pytest.raises(OSError):
        p.play("song", 70)
    assert p._ipc is None


def test_clip_keeps_controls_on_music_and_skips_restore_on_next_track(monkeypatch):
    p = MpvPlayer(_Cfg())
    p._ipc = "music"
    calls = []
    monkeypatch.setattr(player_mod, "kill_with_parent", lambda _: None)
    monkeypatch.setattr(player_mod.subprocess, "Popen", lambda *a, **k: _Proc())
    monkeypatch.setattr(p, "_cmd", lambda *a, **kw: calls.append(p._ipc) or True)

    def wait(*args):
        p.seek(10)
        p._ipc = "next"

    monkeypatch.setattr(p, "_wait_clip", wait)
    p.play_file("clip", 20, 70)
    assert calls == ["music", "music"]


def test_late_position_after_seek_is_discarded(monkeypatch):
    p = MpvPlayer(_Cfg())

    def query(*args, **kwargs):
        p._invalidate_pos_cache()
        return 5.0

    monkeypatch.setattr(p, "_cmd_get", query)
    assert p.get_time_pos() is None
    assert p._pos_cache is None


def test_stop_does_not_terminate_replacement_during_fade(monkeypatch):
    p = MpvPlayer(_Cfg())
    p.cfg.audio_fade = True
    p.cfg.audio_fade_out_sec = 0.2
    p.proc = _Proc()
    p._ipc = "first"

    def replace(*args):
        p.proc = _Proc()
        p._ipc = "next"

    monkeypatch.setattr(p, "_fade_volume", replace)
    p.stop()
    assert p._ipc == "next"
