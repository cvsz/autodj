"""Platform ChatMessage must satisfy the engine's dispatch contract.

Engine._dispatch_chat() reads .event and Router.is_admin() reads .local. The
streaming ChatMessage originally had neither, so the first multi-platform
message raised AttributeError inside the engine's try/except and was dropped.
"""

from __future__ import annotations

from autodj.adapters.base import ChatMessage as EngineChatMessage
from autodj.stream.adapters.base import ChatMessage as PlatformChatMessage


def test_platform_message_has_engine_fields():
    msg = PlatformChatMessage(user="viewer", text="hello", platform="youtube")
    for attr in ("user", "text", "is_im", "event", "local"):
        assert hasattr(msg, attr), f"engine dispatch needs .{attr}"
    assert msg.event == ""
    assert msg.local is False


def test_engine_message_still_has_its_defaults():
    msg = EngineChatMessage(user="u", text="t")
    assert msg.event == ""
    assert msg.local is False
