"""Keep literal defaults in the configuration reference synchronized."""

import re
import tomllib
from dataclasses import fields
from pathlib import Path

from autodj.config import Config


def test_literal_config_defaults():
    reference = (Path(__file__).resolve().parents[1] / "docs/config-schema.md").read_text(
        encoding="utf-8"
    )
    rows = dict(re.findall(r"^\| `(\w+)` \| [^|]+ \| `([^`]+)`", reference, re.MULTILINE))
    defaults = Config()
    for field in fields(Config):
        # Regex patterns are abbreviated and tables are documented separately.
        if field.name in {"line_regex", "join_line_regex", "message_style", "streams"}:
            continue
        actual = tomllib.loads("value = " + rows[field.name])["value"]
        assert actual == getattr(defaults, field.name), field.name
