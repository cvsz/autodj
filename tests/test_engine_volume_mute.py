"""Two !mute commands must not overwrite the saved volume with 0."""

from __future__ import annotations

from autodj.adapters import NullAdapter
from autodj.config import Config
from autodj.engine import Engine


def _engine(volume: int = 70) -> Engine:
    cfg = Config()
    cfg.volume = volume
    eng = Engine(cfg, NullAdapter())
    # Avoid mpv IPC in a unit test; keep Engine.volume in sync like the real method.
    eng.set_volume = lambda v: setattr(eng, "volume", max(0, min(100, int(v))))  # type: ignore[method-assign]
    eng.volume = volume
    return eng


def test_double_mute_and_unmute_restores_original_volume():
    eng = _engine(70)
    eng.mute_mic(True)
    eng.mute_mic(True)
    assert eng._mic_prev_volume == 70
    eng.mute_mic(False)
    assert eng.volume == 70


def test_first_mute_records_current_volume():
    eng = _engine(42)
    eng.set_volume(15)
    eng.mute_mic(True)
    assert eng._mic_prev_volume == 15
    eng.mute_mic(False)
    assert eng.volume == 15
