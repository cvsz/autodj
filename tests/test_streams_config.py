"""Stream auth configuration must fail closed.

Enabling [streams.auth] without usable credentials used to start streaming
with auth silently disabled; it must now raise ConfigError instead.
"""

from __future__ import annotations

import pytest

from autodj.config import Config
from autodj.exceptions import ConfigError

SECRET = "s" * 32
API_KEY = "k" * 16


def _cfg(tmp_path, text: str) -> str:
    p = tmp_path / "config.toml"
    p.write_text(text, "utf-8")
    return str(p)


def test_auth_enabled_requires_jwt_secret(tmp_path):
    with pytest.raises(ConfigError, match="jwt_secret"):
        Config.load(
            _cfg(
                tmp_path,
                f'[streams]\n[streams.auth]\nenable = true\napi_keys = ["{API_KEY}"]\n',
            )
        )


def test_auth_enabled_requires_api_keys(tmp_path):
    with pytest.raises(ConfigError, match="api_keys"):
        Config.load(
            _cfg(
                tmp_path,
                f'[streams]\n[streams.auth]\nenable = true\njwt_secret = "{SECRET}"\n',
            )
        )


def test_auth_enable_must_be_boolean(tmp_path):
    with pytest.raises(ConfigError, match="must be true/false"):
        Config.load(_cfg(tmp_path, '[streams]\n[streams.auth]\nenable = "yes"\n'))


def test_env_secrets_satisfy_fail_closed_validation(tmp_path, monkeypatch):
    monkeypatch.setenv("AUTODJ_STREAM_JWT_SECRET", "e" * 40)
    monkeypatch.setenv("AUTODJ_STREAM_API_KEYS", f"{API_KEY}, {'b' * 16}")
    cfg = Config.load(_cfg(tmp_path, "[streams]\n[streams.auth]\nenable = true\n"))
    auth = cfg.streams["auth"]
    assert auth["jwt_secret"] == "e" * 40
    assert auth["api_keys"] == [API_KEY, "b" * 16]
