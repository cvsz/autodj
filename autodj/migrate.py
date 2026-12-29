"""Configuration migration: detect placeholder/invalid values and discover valid paths.

Called at AutoDJ startup and on ``--check`` to repair configurations that contain
placeholder values (e.g. ``mpv_path = "REPLACE_ME"``) left by the installer or
earlier versions.  Never replaces valid custom operator values with defaults.
Always backs up config.toml before writing.
"""

from __future__ import annotations

import logging
import os
import tomllib
from pathlib import Path

from .discover import save_config, update_config_text
from .paths import _expand_environment, application_dir

log = logging.getLogger("autodj")

# Tokens that indicate a value was left as a placeholder by the installer or
# an earlier version and needs to be replaced with a real path.
PLACEHOLDER_TOKENS = (
    "replace_me",
    "replace-me",
    "change_me",
    "change-me",
    "your_path_here",
    "path_here",
    "todo",
    "fixme",
    "xxx",
)

# Relative locations (from the config file's directory) where bundled
# executables are typically installed by the NSIS installer.
RELATIVE_EXECUTABLE_PATHS: dict[str, tuple[str, ...]] = {
    "mpv_path": ("mpv/mpv.exe",),
    "ytdlp_path": ("mpv/yt-dlp.exe", "yt-dlp.exe"),
}

# Common Windows locations for bundled tools (fallback when nothing is
# discoverable relative to the config file or in the registry).
# Only relevant on Windows; guarded so Linux builds are unaffected.
COMMON_WINDOWS_PATHS: dict[str, tuple[str, ...]] = {}
if os.name == "nt":
    COMMON_WINDOWS_PATHS = {
        "mpv_path": (
            "C:/mpv/mpv.exe",
            "C:/Program Files/mpv/mpv.exe",
        ),
        "ytdlp_path": ("C:/mpv/yt-dlp.exe",),
    }


def _is_placeholder(value: str) -> bool:
    """Return True if *value* looks like an installer placeholder."""
    v = value.strip().lower()
    # Match only complete legacy markers, never legitimate path substrings.
    return not v or v in PLACEHOLDER_TOKENS


def _discover_path(key: str, config_dir: Path, registry_value: str | None = None) -> str | None:
    """Discover a valid executable path for a config key.

    Search order:
      1. Registry value (set by the NSIS installer on upgrade/install)
      2. Relative to the config file's directory (installation directory)
      3. Relative to the application directory (frozen exe)
      4. Common Windows locations
    """
    candidates: list[str] = []

    if registry_value:
        candidates.append(registry_value)

    for rel in RELATIVE_EXECUTABLE_PATHS.get(key, ()):
        candidates.append(str(config_dir / rel))

    app_dir = application_dir()
    for rel in RELATIVE_EXECUTABLE_PATHS.get(key, ()):
        candidates.append(str(app_dir / rel))

    candidates.extend(COMMON_WINDOWS_PATHS.get(key, ()))

    for candidate in candidates:
        expanded = _expand_environment(candidate)
        p = Path(expanded)
        if not p.is_absolute():
            p = application_dir() / p
        try:
            if p.is_file():
                return str(p.resolve())
        except OSError:
            continue
    return None


def _read_registry_values() -> dict[str, str]:
    """Read mpv_path and ytdlp_path from the Windows registry (set by installer).

    Returns an empty dict on non-Windows or when the registry key is absent.
    Never raises.
    """
    if os.name != "nt":
        return {}
    try:
        import winreg  # Windows-only module

        values: dict[str, str] = {}
        # zAutoDJ installer (0.4.0+) first; the pre-rename key only fills what is missing
        for subkey in (r"Software\zAutoDJ", r"Software\AutoDJ"):
            try:
                with winreg.OpenKey(  # type: ignore[attr-defined]
                    winreg.HKEY_CURRENT_USER,  # type: ignore[attr-defined]
                    subkey,
                ) as key:
                    for valname in ("mpv_path", "ytdlp_path"):
                        if valname in values:
                            continue
                        try:
                            values[valname] = winreg.QueryValueEx(key, valname)[0]  # type: ignore[attr-defined]
                        except FileNotFoundError:
                            pass
            except FileNotFoundError:
                pass
        return values
    except Exception:  # noqa: BLE001 - never let registry reads crash startup
        return {}


def detect_placeholders(text: str) -> dict[str, str]:
    """Return legacy placeholders from the top-level executable path settings.

    Malformed TOML cannot be migrated. Parsing first prevents comments, quoted
    strings or unrelated nested settings from being mistaken for root keys.
    """
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}
    found = {}
    for key in RELATIVE_EXECUTABLE_PATHS:
        value = data.get(key)
        if isinstance(value, str) and _is_placeholder(value):
            found[key] = value
    return found


def migrate_config(config_path: str | Path) -> list[str]:
    """Migrate config.toml: detect placeholders, discover valid paths,
    back up and write.

    Returns a list of human-readable change descriptions.  An empty list means
    no changes were needed or no migratable placeholders were found.

    Never replaces valid custom operator values with defaults.  If no valid
    path can be discovered for a placeholder, the placeholder is left as-is
    and a warning is logged.
    """
    p = Path(config_path)
    if not p.exists():
        return []

    try:
        text = p.read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError) as ex:
        log.warning("cannot read config %r for migration: %s", p, ex)
        return []

    try:
        parsed = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        log.warning("config %r is not valid TOML; skipping migration", p)
        return []

    placeholders = detect_placeholders(text)
    if not placeholders:
        return []

    registry_values = _read_registry_values()
    config_dir = p.parent

    updates: dict[str, str] = {}
    changes: list[str] = []

    for key, placeholder_value in placeholders.items():
        discovered = _discover_path(key, config_dir, registry_values.get(key))
        if discovered:
            updates[key] = discovered
            changes.append(f"{key}: replaced placeholder '{placeholder_value}' with '{discovered}'")
        else:
            changes.append(
                f"{key}: placeholder '{placeholder_value}' kept (no valid path discovered)"
            )

    if not updates:
        # Report placeholders that couldn't be resolved, but don't modify the file
        return changes

    if not _safe_config_rewrite(text, parsed, updates):
        log.warning("config migration cannot safely rewrite %r; leaving unchanged", p)
        return _kept_placeholders(placeholders, updates, "unsafe config rewrite")

    # save_config() handles backup (.bak), atomic write (.tmp + replace),
    # comment preservation, and TOML re-validation.
    if save_config(str(p), updates):
        log.info("config migrated: %d change(s) in %s", len(updates), p)
        return changes

    log.warning("config migration write failed for %r", p)
    return _kept_placeholders(placeholders, updates, "migration write failed")


def _safe_config_rewrite(text: str, parsed: dict, updates: dict[str, str]) -> bool:
    # The existing text writer handles ordinary bare keys; prove its result
    # changes only the intended root settings before allowing it to write.
    # A quoted key, multiline string, or nested same-named key can otherwise
    # produce valid TOML with the wrong settings changed.
    expected = {**parsed, **updates}
    try:
        return tomllib.loads(update_config_text(text, dict[str, object](updates))) == expected
    except tomllib.TOMLDecodeError:
        return False


def _kept_placeholders(
    placeholders: dict[str, str], updates: dict[str, str], reason: str
) -> list[str]:
    return [
        f"{key}: placeholder '{value}' kept ({reason if key in updates else 'no valid path discovered'})"
        for key, value in placeholders.items()
    ]


def migration_needed(config_path: str | Path) -> bool:
    """Return True if config.toml contains migratable placeholder values."""
    p = Path(config_path)
    if not p.exists():
        return False
    try:
        text = p.read_text("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return False
    return bool(detect_placeholders(text))
