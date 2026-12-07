"""Webhook configuration models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class WebhookConfig:
    """Configuration for the webhook server."""

    enabled: bool = False
    port: int = 8080
    secret: str = ""  # HMAC secret (>=16 chars); empty = all requests rejected (503)
    host: str = "0.0.0.0"  # bind all interfaces (needed for WSL2 / external access); webhook is protected by HMAC secret + rate limit  # noqa: S104 — intentional: WSL2/Windows host needs 0.0.0.0; protected by HMAC secret + rate limit
    rate_limit_per_ip: int = 60  # requests per minute
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
