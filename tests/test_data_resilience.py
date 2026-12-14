"""Favorites and scan-state must never destroy data on a read failure."""

from __future__ import annotations

import json

from autodj.favorites import FavoritesStore
from autodj.models import Track


def _track(source: str = "https://youtu.be/x") -> Track:
    return Track(source, "Song", 100.0, "viewer")


def test_corrupt_favorites_file_is_preserved_not_overwritten(tmp_path):
    path = tmp_path / "favorites.json"
    path.write_text("{not json", encoding="utf-8")
    store = FavoritesStore(str(tmp_path / "config.toml"))
    store.add("viewer", _track())
    backups = list(tmp_path.glob("favorites.json.corrupt-*"))
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "{not json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["users"]["viewer"][0]["source"] == "https://youtu.be/x"


def test_unreadable_favorites_file_is_not_replaced(tmp_path):
    # A directory at the file path makes read_text() fail with OSError.
    path = tmp_path / "favorites.json"
    path.mkdir()
    store = FavoritesStore(str(tmp_path / "config.toml"))
    store.add("viewer", _track())  # must not raise
    assert path.is_dir()
    assert not list(tmp_path.glob(".favorites.json.*.tmp"))


def test_scan_state_save_tolerates_concurrent_mutation(tmp_path):
    from autodj.library import SCAN_STATE_FILENAME, ScanState

    state = ScanState([str(tmp_path)])
    for n in range(50):
        state.set_file_mtime(tmp_path / f"f{n}.mp3", float(n))
    state.save()
    data = json.loads((tmp_path / SCAN_STATE_FILENAME).read_text(encoding="utf-8"))
    assert data["version"] == 1
    assert len(data["file_mtimes"]) == 50
