"""Regression tests for malformed persisted state and invalid config."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from autodj.config import Config
from autodj.config_watcher import _ConfigFileHandler
from autodj.exceptions import ConfigError
from autodj.favorites import FavoritesStore
from autodj.library import METADATA_CACHE_FILENAME, SCAN_STATE_FILENAME, MetadataCache, ScanState
from autodj.models import Track
from autodj.playlist import load_playlist


@pytest.mark.parametrize(
    "raw",
    [
        b"\xff",
        b'{"users":{"alice":null}}',
        b'{"users":{"alice":[42]}}',
        b'{"users":{"alice":[{"title":"missing source"}]}}',
        b"[]",
    ],
)
def test_corrupt_favorites_shape_preserved(tmp_path, raw):
    path = tmp_path / "favorites.json"
    path.write_bytes(raw)
    store = FavoritesStore(str(tmp_path / "config.toml"))
    assert store.add("alice", Track("fake.wav", "Fixture"))
    assert list(tmp_path.glob("favorites.json.corrupt-*"))[0].read_bytes() == raw
    assert store.list_for("alice")[0]["source"] == "fake.wav"


@pytest.mark.parametrize("operation", ["add", "remove", "clear"])
def test_failed_favorites_write_reports_failure(tmp_path, monkeypatch, operation):
    path = tmp_path / "favorites.json"
    raw = '{"users":{"alice":[{"source":"old.wav","title":"Old"}]}}'
    path.write_text(raw, encoding="utf-8")
    store = FavoritesStore(str(tmp_path / "config.toml"))

    def fail(*args, **kwargs):
        raise OSError("simulated replacement failure")

    monkeypatch.setattr(Path, "replace", fail)
    args = {
        "add": ("alice", Track("new.wav", "New")),
        "remove": ("alice", 1),
        "clear": ("alice",),
    }
    assert not getattr(store, operation)(*args[operation])
    assert path.read_text(encoding="utf-8") == raw
    assert not list(tmp_path.glob(".favorites.json.*.tmp"))


def test_config_watcher_atomic_move_schedules_reload(monkeypatch):
    watcher = SimpleNamespace(config_path=Path("config.toml"))
    handler = _ConfigFileHandler(watcher)
    scheduled = []
    monkeypatch.setattr(handler, "_schedule_reload", lambda: scheduled.append(True))
    handler.on_moved(
        SimpleNamespace(is_directory=False, src_path="config.toml.tmp", dest_path="config.toml")
    )
    assert scheduled == [True]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("auth", True),
        ("auth", {"jwt_secret": 42}),
        ("registry_ttl_seconds", float("nan")),
        ("registry_ttl_seconds", float("inf")),
        ("registry_ttl_seconds", True),
        ("max_concurrent_streams", True),
        ("recorder", True),
        ("recorder", {"max_active": True}),
        ("transcoder", True),
        ("transcoder", {"worker_count": True}),
    ],
)
def test_invalid_stream_values_raise_config_error(name, value):
    with pytest.raises(ConfigError, match="streams"):
        Config.validate_values({"streams": {"enabled": True, name: value}})


@pytest.mark.parametrize(
    "raw",
    [b"[]", b'{"version":2,"entries":null}', b'{"version":2,"entries":{"x":null}}', b"\xff"],
)
def test_invalid_metadata_cache_ignored(tmp_path, raw):
    path = tmp_path / METADATA_CACHE_FILENAME.lstrip(".")
    path.write_bytes(raw)
    cache = MetadataCache([], cache_dir=tmp_path)
    assert cache.get_all_mtimes() == {}


@pytest.mark.parametrize(
    "raw",
    [b"[]", b'{"version":1,"file_mtimes":null}', b'{"version":1,"dir_mtimes":null}', b"\xff"],
)
def test_invalid_scan_state_ignored(tmp_path, raw):
    path = tmp_path / SCAN_STATE_FILENAME
    path.write_bytes(raw)
    state = ScanState([str(tmp_path)])
    state.set_file_mtime(tmp_path / "fake.wav", 1.0)
    state.save()
    assert json.loads(path.read_text(encoding="utf-8"))["version"] == 1


@pytest.mark.parametrize("duration", [float("nan"), float("inf"), True, -1])
def test_invalid_persisted_duration_becomes_unknown(tmp_path, duration):
    path = tmp_path / "playlist.json"
    path.write_text(
        json.dumps({"tracks": [{"source": "fixture.wav", "duration": duration}]}), encoding="utf-8"
    )
    track = load_playlist(str(path))[0]
    assert track.duration is None
    assert track.dur == "?"
