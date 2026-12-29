"""AdapterManager: auth must cover every message the command router would run.

Router.handle() strips leading whitespace before checking the command prefix,
so a message like "  !play ..." is a command. The adapter auth gate must strip
identically or that spelling bypasses stream authentication.
"""

from __future__ import annotations

import threading

from autodj.stream.adapter_manager import AdapterManager
from autodj.stream.adapters.base import ChatMessage
from autodj.stream.auth import AuthManager

SECRET = "s" * 32
API_KEY = "k" * 16


class _FakeAdapter:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, text: str) -> None:
        self.sent.append(text)


class _Config:
    prefix = "!"


def _manager(
    auth_manager: AuthManager | None,
) -> tuple[AdapterManager, list[ChatMessage], _FakeAdapter]:
    mgr = AdapterManager.__new__(AdapterManager)
    mgr.config = _Config()
    mgr.auth_manager = auth_manager
    mgr._lock = threading.RLock()
    adapter = _FakeAdapter()
    mgr._adapters = {"youtube": adapter}
    received: list[ChatMessage] = []
    mgr.command_callback = received.append
    return mgr, received, adapter


def _message(text: str) -> ChatMessage:
    return ChatMessage(user="viewer", text=text, platform="youtube", stream_id="youtube")


def test_whitespace_before_prefix_cannot_bypass_auth():
    mgr, received, adapter = _manager(AuthManager(SECRET, "24h", [API_KEY]))
    mgr._dispatch_message("youtube", _message("  !play song"))
    assert received == []  # never reached the command router
    assert adapter.sent and "Not authorized" in adapter.sent[0]


def test_authorized_command_reaches_router():
    mgr, received, _adapter = _manager(AuthManager(SECRET, "24h", [API_KEY]))
    token = mgr.auth_manager.generate_publish_token("youtube", API_KEY)
    mgr._dispatch_message("youtube", _message(f"!play song token={token}"))
    assert len(received) == 1


def test_plain_chat_is_not_gated():
    mgr, received, _adapter = _manager(AuthManager(SECRET, "24h", [API_KEY]))
    mgr._dispatch_message("youtube", _message("hello there"))
    assert len(received) == 1


def test_injected_login_manager_is_kept_without_probe_store():
    sentinel = object()
    mgr = AdapterManager.__new__(AdapterManager)
    assert mgr  # keep linters quiet about the sentinel below
    from autodj.config import Config

    manager = AdapterManager(
        config=Config(),
        registry=object(),  # unused during construction
        command_callback=lambda _m: None,
        login_manager=sentinel,
    )
    assert manager.login_manager is sentinel


def test_unprefixed_camfrog_im_requires_stream_auth():
    mgr, received, adapter = _manager(AuthManager(SECRET, "24h", [API_KEY]))
    mgr._adapters = {"camfrog": adapter}
    msg = ChatMessage("viewer", "play song", platform="camfrog", stream_id="camfrog", is_im=True)
    mgr._dispatch_message("camfrog", msg)
    assert received == []
    assert adapter.sent == []  # a rejected private command cannot announce in the room


def test_authorized_private_command_strips_token_before_dispatch():
    auth = AuthManager(SECRET, "24h", [API_KEY])
    mgr, received, _ = _manager(auth)
    token = auth.generate_publish_token("camfrog", API_KEY)
    msg = ChatMessage(
        "viewer", f"play song token={token}", platform="camfrog", stream_id="camfrog", is_im=True
    )
    mgr._dispatch_message("camfrog", msg)
    assert len(received) == 1
    assert received[0].text == "play song"
    assert token in msg.text  # preserve the incoming object for its owner


def test_duplicate_token_fields_fail_closed():
    auth = AuthManager(SECRET, "24h", [API_KEY])
    mgr, received, _ = _manager(auth)
    token = auth.generate_publish_token("youtube", API_KEY)
    mgr._dispatch_message("youtube", _message(f"!play song token={token} token=unexpected"))
    assert received == []
