"""Regression tests for GUI playback ownership and process lifecycle."""

from __future__ import annotations

import ctypes
import sys
import threading
import types

import pytest
from test_gui_logic import _app

import autodj
from autodj.models import Track


@pytest.fixture
def gui_app(monkeypatch):
    instance = _app(monkeypatch)
    try:
        yield instance
    finally:
        sys.modules.pop("autodj.gui", None)
        autodj.__dict__.pop("gui", None)


def test_double_click_does_not_restore_stale_queue_entry(monkeypatch, gui_app):
    _gui, e, app = gui_app
    stale = app._q_tracks[0]
    assert e.queue.remove_track(stale)
    monkeypatch.setattr(app.lb, "curselection", lambda: (0,))
    said = []
    monkeypatch.setattr(e, "say", lambda text: said.append(text))
    app._on_queue_double_click(None)
    assert not e.queue.requests and not said


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 mutex API")
def test_mutex_creation_error_is_not_permission_to_start(monkeypatch):
    from autodj import __main__ as main_mod

    class FailedCreate:
        def __call__(self, *_args):
            return None

    monkeypatch.setattr(
        ctypes, "WinDLL", lambda *_a, **_k: types.SimpleNamespace(CreateMutexW=FailedCreate())
    )
    monkeypatch.setattr(ctypes, "get_last_error", lambda: 5)
    with pytest.raises(OSError):
        main_mod._create_mutex("synthetic-mutex")


def test_gui_constructor_failure_stops_started_engine(monkeypatch):
    from autodj import __main__ as main_mod

    class Engine:
        def __init__(self):
            self.calls = []
            self.stop_evt = threading.Event()

        def start(self):
            self.calls.append("start")

        def shutdown(self):
            self.calls.append("shutdown")
            self.stop_evt.set()

    class BrokenApp:
        def __init__(self, _eng):
            raise RuntimeError("synthetic GUI initialization failure")

    fake = types.ModuleType("autodj.gui")
    fake.App = BrokenApp
    monkeypatch.setitem(sys.modules, "autodj.gui", fake)
    eng = Engine()
    with pytest.raises(RuntimeError, match="synthetic GUI initialization"):
        main_mod._run_gui(eng)
    assert eng.calls == ["start", "shutdown"]


def test_gui_position_poll_is_not_on_tk_thread(monkeypatch, gui_app):
    _gui, e, app = gui_app
    e.current = Track("synthetic", "Synthetic", 100, "tester")
    caller = []
    done = threading.Event()

    def position():
        caller.append(threading.current_thread())
        done.set()
        return 2.0

    monkeypatch.setattr(e.player, "get_time_pos", position)
    app._refresh()
    assert done.wait(2)
    assert caller and all(t is not threading.main_thread() for t in caller)
    app._position_worker.join(2)


def test_gui_poll_does_not_overlap_or_publish_replaced_track(monkeypatch, gui_app):
    _gui, e, app = gui_app
    original = Track("first", "First synthetic", 100, "tester")
    e.current = original
    entered = threading.Event()
    release = threading.Event()
    caller = []

    def position():
        caller.append(threading.current_thread())
        entered.set()
        assert release.wait(2)
        return 25.0

    monkeypatch.setattr(e.player, "get_time_pos", position)
    app._refresh()
    try:
        assert entered.wait(2)
        app._refresh()
        assert len(caller) == 1
        e.current = Track("second", "Second synthetic", 100, "tester")
        app._refresh()
        assert len(caller) == 1
    finally:
        release.set()
        app._position_worker.join(2)
    assert app._position_sample is None


def test_voteskip_callback_after_close_is_dropped(monkeypatch, gui_app):
    _gui, e, app = gui_app
    monkeypatch.setattr(e, "voteskip", lambda _who: (True, "synthetic"))
    monkeypatch.setattr(app, "_off_thread", lambda fn: fn())
    app._closing = True
    called = []
    monkeypatch.setattr(app, "after", lambda *_a: called.append("after"))
    app._on_voteskip()
    assert not called
