"""Regression coverage for the Core/GitHub reconciliation."""

from __future__ import annotations

import threading
from unittest.mock import Mock

from fastapi.testclient import TestClient

from autodj.engine import Engine
from autodj.stream.adapter_manager import AdapterManager
from autodj.stream.adapters.base import ChatMessage
from autodj.stream.adapters.camfrog import CamfrogAdapter
from autodj.stream.adapters.composite import CompositeStreamAdapter
from autodj.stream.adapters.tiktok import TikTokAdapter
from autodj.webhook.models import WebhookConfig
from autodj.webhook.server import create_webhook_app


def test_camfrog_private_reply_is_never_sent_to_public_room():
    sender = Mock()
    camfrog = CamfrogAdapter("room", Mock(), sender)
    composite = CompositeStreamAdapter({"camfrog": camfrog}, lambda text: None)

    assert composite.send_im("recipient", "private text") is True
    sender.send_im.assert_called_once_with("recipient", "private text")
    sender.send.assert_not_called()


def test_private_reply_without_capability_fails_closed():
    public = Mock(spec=["send"])
    composite = CompositeStreamAdapter({"camfrog": public}, lambda text: None)
    assert composite.send_im("recipient", "private text") is False
    public.send.assert_not_called()


def test_engine_does_not_report_failed_private_send_as_success():
    engine = Mock()
    engine.adapter.send_im.return_value = False
    engine._chat_lock = threading.RLock()
    engine.im_log = []
    engine.im_seq = 0
    engine._im_version = 0
    assert Engine._send_im_now(engine, "recipient", "private text") is False
    assert engine.im_log == []


def test_clean_adapter_eof_reconnects():
    manager = AdapterManager.__new__(AdapterManager)
    manager._stop_event = threading.Event()
    manager._stop_event.wait = Mock(return_value=False)
    manager._dispatch_message = Mock()
    adapter = Mock()
    attempts = 0

    def messages():
        nonlocal attempts
        attempts += 1
        if attempts == 2:
            manager._stop_event.set()
        return iter(())

    adapter.messages.side_effect = messages
    manager._message_loop("tiktok", adapter)
    adapter.connect.assert_called_once()


def test_tiktok_drains_final_comments_before_reconnect():
    adapter = TikTokAdapter("room", room_id="room")
    adapter._run_thread = Mock()
    adapter._run_thread.is_alive.return_value = False
    message = ChatMessage("viewer", "final comment")
    adapter._incoming.append(message)
    assert list(adapter.messages()) == [message]


def test_webhook_schema_is_not_publicly_exposed():
    client = TestClient(create_webhook_app(WebhookConfig(enabled=True, secret="s" * 32)))
    for path in ("/openapi.json", "/webhook/docs", "/redoc"):
        assert client.get(path).status_code == 404


def test_camfrog_underlying_reader_and_sender_close_once():
    base = Mock()
    adapter = CamfrogAdapter("room", base, base)
    adapter.close()
    adapter.close()
    base.close.assert_called_once()


def test_composite_clean_eof_reconnects_with_backoff():
    composite = CompositeStreamAdapter({}, lambda text: None)
    composite._stop.wait = Mock(return_value=False)
    adapter = Mock()

    def messages():
        if adapter.connect.called:
            composite._stop.set()
            composite._stop.wait.return_value = True
        return iter(())

    adapter.messages.side_effect = messages
    composite._pump("youtube", adapter)
    adapter.connect.assert_called_once()
    composite._stop.wait.assert_any_call(2.0)


def test_ffmpeg_executable_is_not_the_encoder_name(tmp_path):
    from autodj.stream.transcoder import TranscodeJob, TranscoderConfig, Worker

    config = TranscoderConfig(ffmpeg_path="configured-ffmpeg")
    worker = Worker(1, config, "libx264")
    job = TranscodeJob("job", "input.mp4", str(tmp_path), "room")
    args = worker._build_ffmpeg_args(job, config.abr_ladder[0])
    assert args[0] == "configured-ffmpeg"
    assert args[args.index("-c:v") + 1] == "libx264"


def test_tiktok_drains_comment_arriving_during_yield():
    adapter = TikTokAdapter("room", room_id="room")
    adapter._run_thread = Mock()
    adapter._run_thread.is_alive.side_effect = [False, False]
    first = ChatMessage("viewer", "first")
    last = ChatMessage("viewer", "last")
    adapter._incoming.append(first)
    iterator = adapter.messages()
    assert next(iterator) == first
    adapter._incoming.append(last)
    assert list(iterator) == [last]


def test_captured_stream_reader_queues_private_replies():
    engine = Mock()
    engine._chat_thread_ident = None
    engine._should_ignore_message.return_value = False
    engine._dispatch_chat.side_effect = lambda _msg: Engine.send_im(engine, "viewer", "reply")
    Engine.ingest_chat(engine, ChatMessage("viewer", "hello"))
    engine._im_exec.submit.assert_called_once_with(engine._send_im_now, "viewer", "reply")
    engine._send_im_now.assert_not_called()


def test_camfrog_composite_reports_delivery_readiness_and_updates_config():
    base = Mock()
    base.delivers = False
    base.room_ready = False
    camfrog = CamfrogAdapter("room", base, base)
    composite = CompositeStreamAdapter({"camfrog": camfrog}, lambda text: None)
    assert composite.delivers is False
    assert composite.room_ready is False
    cfg = object()
    composite.apply_config(cfg)
    base.apply_config.assert_called_once_with(cfg)


def test_im_ai_ask_does_not_forward_private_text_to_provider():
    from autodj.commands import COMMANDS

    engine = Mock()
    COMMANDS["ai"][0](
        engine, ChatMessage("viewer", "ai ask private text", is_im=True), "ask private text", False
    )
    engine.ai_ask.assert_not_called()


def test_composite_does_not_report_all_failed_sends_as_success():
    import pytest

    from autodj.stream.adapters.base import AdapterError

    adapter = Mock()
    adapter.send.side_effect = AdapterError("not delivered")
    composite = CompositeStreamAdapter({"camfrog": adapter}, lambda text: None)
    with pytest.raises(AdapterError):
        composite.send("test")


def test_manager_closes_connection_that_finishes_during_stop():
    manager = AdapterManager.__new__(AdapterManager)
    manager._stop_event = threading.Event()
    manager._stop_event.wait = Mock(return_value=False)
    adapter = Mock()
    adapter.messages.return_value = iter(())
    adapter.connect.side_effect = manager._stop_event.set
    manager._message_loop("tiktok", adapter)
    adapter.close.assert_called_once()


def test_composite_closes_connection_that_finishes_during_stop():
    composite = CompositeStreamAdapter({}, lambda text: None)
    composite._stop.wait = Mock(return_value=False)
    adapter = Mock()
    adapter.messages.return_value = iter(())
    adapter.connect.side_effect = composite._stop.set
    composite._pump("tiktok", adapter)
    adapter.close.assert_called_once()


def test_other_platform_help_does_not_send_to_same_named_camfrog_user():
    from autodj.commands import COMMANDS

    engine = Mock()
    COMMANDS["ai"][0](engine, ChatMessage("admin", "!ai help", platform="youtube"), "help", True)
    engine.send_im.assert_not_called()


def test_other_platform_private_message_is_not_routed_to_camfrog():
    engine = Mock()
    msg = ChatMessage("viewer", "private request", platform="youtube", is_im=True)
    Engine._dispatch_chat(engine, msg)
    engine._log_im_message.assert_called_once_with(msg)
    engine._handle_im.assert_not_called()
