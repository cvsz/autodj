"""Stream JWT/API-key auth: token scoping, expiry, IP binding, and secrets hygiene.

Regression focus: publish tokens used to embed the raw API key in the JWT
payload (base64, not encrypted) and validate_token() rejected every token that
carried one, so publish tokens were both unusable and a credential leak.
"""

from __future__ import annotations

import time

import pytest

jwt = pytest.importorskip("jwt")

from autodj.stream.auth import (  # noqa: E402
    AuthError,
    AuthManager,
    ExpiredTokenError,
    InvalidTokenError,
    UnauthorizedError,
    authorize,
)

SECRET = "s" * 32
API_KEY = "k" * 16
OTHER_KEY = "z" * 16


def _manager(**kwargs) -> AuthManager:
    params = {
        "jwt_secret": SECRET,
        "jwt_expiry": "24h",
        "api_keys": [API_KEY],
    }
    params.update(kwargs)
    return AuthManager(**params)


def test_publish_token_validates_and_is_scoped():
    mgr = _manager()
    token = mgr.generate_publish_token("stream-1", API_KEY)
    claims = mgr.validate_token(token)
    assert claims.action == "publish"
    assert claims.stream_id == "stream-1"
    assert mgr.can_publish(claims, "stream-1")
    assert not mgr.can_publish(claims, "stream-2")
    assert not mgr.can_play(claims, "stream-1")


def test_publish_token_never_contains_the_api_key():
    mgr = _manager()
    token = mgr.generate_publish_token("stream-1", API_KEY)
    payload = jwt.decode(token, SECRET, algorithms=["HS256"], issuer="autodj")
    assert payload["api_key"] == ""
    assert API_KEY not in token


def test_play_token_validates():
    mgr = _manager()
    token = mgr.generate_play_token("stream-1")
    claims = mgr.validate_token(token)
    assert claims.action == "play"
    assert mgr.can_play(claims, "stream-1")
    assert not mgr.can_publish(claims, "stream-1")


def test_wrong_api_key_cannot_mint_publish_token():
    mgr = _manager()
    with pytest.raises(UnauthorizedError):
        mgr.generate_publish_token("stream-1", OTHER_KEY)


def test_tampered_token_is_rejected():
    mgr = _manager()
    token = mgr.generate_play_token("stream-1")
    tampered = token[:-2] + ("aa" if token[-2:] != "aa" else "bb")
    with pytest.raises(InvalidTokenError):
        mgr.validate_token(tampered)


def test_expired_token_is_rejected():
    mgr = _manager()
    payload = mgr.validate_token(mgr.generate_play_token("stream-1")).to_dict()
    payload["exp"] = int(time.time()) - 10
    expired = jwt.encode(payload, SECRET, algorithm="HS256")
    with pytest.raises(ExpiredTokenError):
        mgr.validate_token(expired)


def test_ip_binding():
    mgr = _manager()
    token = mgr.generate_publish_token("stream-1", API_KEY, ip="10.0.0.5")
    claims = mgr.validate_token(token)
    assert mgr.can_publish_from_ip(claims, "stream-1", "10.0.0.5")
    assert not mgr.can_publish_from_ip(claims, "stream-1", "10.0.0.6")


def test_anonymous_play_is_opt_in():
    strict = _manager()
    assert not authorize(strict, "", "play", "stream-1", "")
    assert not authorize(strict, "", "publish", "stream-1", "")

    open_mgr = _manager(allow_anonymous=True)
    assert authorize(open_mgr, "", "play", "stream-1", "")
    assert not authorize(open_mgr, "", "publish", "stream-1", "")


def test_short_credentials_are_rejected():
    with pytest.raises(AuthError):
        _manager(jwt_secret="short")  # noqa: S106 - deliberately invalid fixture input
    with pytest.raises(AuthError):
        _manager(api_keys=["short"])
    with pytest.raises(AuthError):
        _manager(api_keys=[])


def test_duplicate_api_keys_are_rejected():
    with pytest.raises(AuthError):
        _manager(api_keys=[API_KEY, API_KEY])


def test_invalid_duration_is_rejected():
    with pytest.raises(AuthError):
        _manager(jwt_expiry="forever")


@pytest.mark.parametrize("missing", ["exp", "iat", "nbf"])
def test_token_requires_time_claims(missing):
    mgr = _manager()
    payload = mgr.validate_token(mgr.generate_play_token("stream-1")).to_dict()
    del payload[missing]
    token = jwt.encode(payload, SECRET, algorithm="HS256")
    assert not authorize(mgr, token, "play", "stream-1", "")


@pytest.mark.parametrize("change", [{"ip": 4}, {"sub": "bad/stream"}, {"stream_id": "other"}])
def test_invalid_token_claims_fail_closed(change):
    mgr = _manager()
    payload = mgr.validate_token(mgr.generate_play_token("stream-1")).to_dict()
    token = jwt.encode(payload | change, SECRET, algorithm="HS256")
    with pytest.raises(InvalidTokenError):
        mgr.validate_token(token)
    assert not authorize(mgr, token, "play", "stream-1", "")


@pytest.mark.parametrize("expiry", ["nanh", "infh"])
def test_nonfinite_token_expiry_rejected(expiry):
    with pytest.raises(AuthError):
        _manager(jwt_expiry=expiry)
