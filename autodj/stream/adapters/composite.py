"""Composite stream adapter.

Combines multiple platform adapters (Camfrog, YouTube, TikTok, Facebook) into
a single ``messages()`` iterator so AutoDJ's engine can treat all platforms
as one chat source.  Messages carry a ``platform`` field so responses can be
routed back to the right platform.

Ported from cvsz/streamdbc bounded protocol adapter pattern.
"""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Iterator

from .base import AdapterError, AdapterState, ChatMessage, StreamAdapter

_LOG = logging.getLogger("autodj.stream")


class CompositeStreamAdapter(StreamAdapter):
    """Combine multiple platform adapters into one chat source.

    Each adapter runs in its own thread, pushing messages into a shared
    queue.  ``messages()`` yields from that queue, so the engine sees a
    single stream of chat lines from all platforms.
    """

    def __init__(
        self,
        adapters: dict[str, StreamAdapter],
        send_callback,
    ) -> None:
        super().__init__("composite", "composite")
        self._adapters = dict(adapters)
        self._send_callback = send_callback
        self._queue: "queue.Queue[ChatMessage | None]" = queue.Queue()
        self._threads: list[threading.Thread] = []
        self._stop = threading.Event()

    # ------------------------------------------------------------------
    # StreamAdapter interface
    # ------------------------------------------------------------------
    def connect(self) -> None:
        """Connect all sub-adapters and start their message-pump threads."""
        for name, adapter in self._adapters.items():
            try:
                adapter.connect()
            except Exception:  # noqa: BLE001
                # One platform failing must not kill the others
                _LOG.exception("adapter %s connect failed", name)
                continue

        self._stop.clear()
        for name, adapter in self._adapters.items():
            t = threading.Thread(
                target=self._pump,
                args=(name, adapter),
                daemon=True,
                name=f"composite-{name}",
            )
            t.start()
            self._threads.append(t)

        self._set_state(AdapterState.CONNECTED)

    def _pump(self, platform: str, adapter: StreamAdapter) -> None:
        """Pull messages from one adapter and enqueue them.

        Loops until stop is set: when an adapter's ``messages()`` generator
        ends (re-prime failed or stream closed) we reconnect and resume
        consumption instead of letting the platform go permanently silent
        while still reporting CONNECTED.
        """
        while not self._stop.is_set():
            try:
                for msg in adapter.messages():
                    if self._stop.is_set():
                        return
                    # Tag with platform if not already set
                    if not msg.platform:
                        msg.platform = platform
                    self._queue.put(msg)
            except Exception:  # noqa: BLE001 - the reader thread must not die
                _LOG.warning("adapter %s message loop stopped", platform, exc_info=True)
            # EOF and exceptions both require a stop-aware reconnect backoff.
            while not self._stop.wait(2.0):
                try:
                    adapter.connect()
                    if self._stop.is_set():
                        # Shutdown may close the old resource while reconnect
                        # is still creating its replacement. Close it again.
                        adapter.close()
                        return
                    break
                except Exception:  # noqa: BLE001
                    _LOG.debug("adapter %s reconnect failed", platform, exc_info=True)

    def messages(self) -> Iterator[ChatMessage]:
        """Yield chat messages from all platforms."""
        self._set_state(AdapterState.CONNECTED)
        while not self._stop.is_set():
            try:
                msg = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            if msg is None:
                break
            yield msg

    @property
    def delivers(self) -> bool:
        return any(bool(getattr(adapter, "delivers", True)) for adapter in self._adapters.values())

    @property
    def room_ready(self) -> bool:
        if "camfrog" in self._adapters:
            return bool(getattr(self._adapters["camfrog"], "room_ready", True))
        return any(
            bool(getattr(adapter, "room_ready", True)) for adapter in self._adapters.values()
        )

    def apply_config(self, cfg) -> None:
        for adapter in self._adapters.values():
            apply = getattr(adapter, "apply_config", None)
            if callable(apply):
                apply(cfg)

    def send(self, text: str) -> None:
        """Send *text* to all connected platforms."""
        delivered = False
        for _name, adapter in self._adapters.items():
            if not getattr(adapter, "delivers", True):
                continue
            try:
                adapter.send(text)
                delivered = True
            except Exception:  # noqa: BLE001, S110
                # One platform failing must not block the others
                _LOG.exception("send to %s failed", _name)
        if not delivered:
            raise AdapterError("no platform accepted the message")

    def send_im(self, user: str, text: str) -> bool:
        """Send *text* as a private IM to *user* on the Camfrog adapter.

        IMs are platform-specific: they go only to Camfrog (the platform with
        a private IM channel). Returns True if the send was queued.
        """
        adapter = self._adapters.get("camfrog")
        send = getattr(adapter, "send_im", None)
        if not callable(send):
            return False
        try:
            return send(user, text) is not False
        except Exception:  # noqa: BLE001 - IM send failure must not crash
            _LOG.exception("send_im to %s via camfrog failed", user)
            return False

    def close(self) -> None:
        """Close all sub-adapters and stop pump threads."""
        self._stop.set()
        self._queue.put(None)  # unblock messages()
        for _name, adapter in self._adapters.items():
            try:
                adapter.close()
            except Exception:  # noqa: BLE001 - closing must reach every adapter
                _LOG.debug("adapter %s close failed", _name, exc_info=True)
        for t in self._threads:
            t.join(timeout=5.0)
        self._set_state(AdapterState.DISCONNECTED)

    def _is_closed(self) -> bool:
        return self._stop.is_set()
