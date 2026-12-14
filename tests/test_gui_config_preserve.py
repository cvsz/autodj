"""Saving settings must not delete the nested [streams] configuration.

The settings writer rebuilds config.toml from flat key/value lines and cannot
represent Config.streams (a dict); without preservation the whole
multi-platform streaming table disappeared on every GUI save.
"""

from __future__ import annotations

from autodj.gui import _preserve_nested_tables


def test_streams_tables_are_preserved_verbatim(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(
        'bot_nick = "x"\n'
        "\n"
        "[streams]\n"
        "enabled = false\n"
        "max_concurrent_streams = 16\n"
        "\n"
        "[streams.auth]\n"
        "enable = false\n"
        'jwt_expiry = "24h"\n'
        "\n"
        "[[streams.abr_ladder]]\n"
        'name = "720p"\n'
        "\n"
        "[other]\n"
        "a = 1\n",
        encoding="utf-8",
    )
    out = _preserve_nested_tables(p)
    assert "[streams]" in out
    assert "[streams.auth]" in out
    assert "[[streams.abr_ladder]]" in out
    assert 'name = "720p"' in out
    assert "max_concurrent_streams = 16" in out
    assert "[other]" not in out
    assert "bot_nick" not in out


def test_toml_str_accepts_astral_characters():
    """json.dumps used UTF-16 surrogate escapes, which TOML rejects."""
    import tomllib

    from autodj.gui import _toml_str

    text = f"title = {_toml_str('night 🎵 drive')}\n"
    assert tomllib.loads(text)["title"] == "night 🎵 drive"


def test_toml_str_replaces_lone_surrogates():
    from autodj.gui import _toml_str

    out = _toml_str("bad \ud800 value")
    assert "\\ud800" not in out.lower()
    assert "bad" in out and "value" in out


def test_missing_or_undecodable_file_returns_empty(tmp_path):
    assert _preserve_nested_tables(tmp_path / "absent.toml") == ""
    bad = tmp_path / "bad.toml"
    bad.write_bytes(b"\xff\xfe\x00")
    assert _preserve_nested_tables(bad) == ""
