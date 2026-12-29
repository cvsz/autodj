"""Camfrog adapter wrapper.

Wraps AutoDJ's existing UIA chat adapter as a platform adapter so Camfrog
participates in the multi-platform stream registry with the same interface
as YouTube, TikTok, and Facebook.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any, Optional

from ..adapters.base import AdapterError, AdapterState, ChatMessage, StreamAdapter


class CamfrogAdapter(StreamAdapter):
    """Camfrog room adapter wrapping the existing UIA chat pipeline.

    Reuses AutoDJ's UIA-based chat reader/sender. The stream_id is the
    Camfrog room name (sanitized to a safe identifier).
    """

    def __init__(
        self,
        stream_id: str,
        chat_reader,
        chat_sender,
        probe_account: dict | None = None,
    ) -> None:
        super().__init__("camfrog", stream_id, probe_account)
        self._reader = chat_reader
        self._sender = chat_sender
        self._iterator: Optional[Any] = None

    def connect(self) -> None:
        """The UIA adapter is already connected via AutoDJ's engine startup."""
        self._set_state(AdapterState.CONNECTED)
        # Prime the message iterator
        try:
            self._iterator = iter(self._reader.messages())
        except Exception as exc:  # noqa: BLE001
            self._set_state(AdapterState.ERROR)
            raise AdapterError(f"camfrog connect failed: {exc}") from exc

    def messages(self) -> Iterator[ChatMessage]:
        """Yield incoming Camfrog chat lines."""
        self._set_state(AdapterState.CONNECTED)
        while not self._is_closed():
            try:
                iterator = self._iterator
                if iterator is None:
                    raise StopIteration
                msg = next(iterator)
            except StopIteration:
                # Let the owning manager reconnect with backoff.
                return
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
                continue

            # Normalize into ChatMessage
            user = getattr(msg, "user", "unknown")
            text = getattr(msg, "text", str(msg))
            is_im = getattr(msg, "is_im", False)
            yield ChatMessage(
                user=user,
                text=text,
                platform="camfrog",
                stream_id=self.stream_id,
                is_im=is_im,
                is_admin=False,
                event=getattr(msg, "event", ""),
                timestamp=time.time(),
                raw={},
            )

    @property
    def delivers(self) -> bool:
        return self._sender is not None and bool(getattr(self._sender, "delivers", True))

    @property
    def room_ready(self) -> bool:
        return self._sender is not None and bool(getattr(self._sender, "room_ready", True))

    def apply_config(self, cfg) -> None:
        targets = (self._reader,) if self._reader is self._sender else (self._reader, self._sender)
        for target in targets:
            apply = getattr(target, "apply_config", None)
            if callable(apply):
                apply(cfg)

    def send(self, text: str) -> None:
        """Send *text* into the Camfrog room via UIA."""
        if not self.delivers or not self.room_ready:
            raise AdapterError("camfrog sender or room not available")
        try:
            self._sender.send(text)
        except Exception as exc:  # noqa: BLE001
            raise AdapterError(f"camfrog send failed: {exc}") from exc

    def send_im(self, user: str, text: str) -> bool:
        """Delegate to the real private-message channel, never room send()."""
        send = getattr(self._sender, "send_im", None)
        if not callable(send):
            return False
        return send(user, text) is not False

    def close(self) -> None:
        """Release the owned reader/sender once, even if both managers close."""
        with self._lock:
            if self._is_closed():
                return
            self._mark_closed()
            self._set_state(AdapterState.DISCONNECTED)
        targets = (self._reader,) if self._reader is self._sender else (self._reader, self._sender)
        failure = None
        for target in targets:
            close = getattr(target, "close", None)
            if callable(close):
                try:
                    close()
                except Exception as exc:  # noqa: BLE001 - close every owned adapter
                    failure = exc
        if failure is not None:
            raise AdapterError("Camfrog adapter cleanup failed") from failure

    def _is_closed(self) -> bool:
        return self._closed
