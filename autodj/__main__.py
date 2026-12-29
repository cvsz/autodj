import argparse
import logging
import logging.handlers
import os
import shutil
import sys
from pathlib import Path

from . import __version__
from .adapters import ReattachingAdapter, build_adapter
from .config import Config, ConfigError
from .engine import Engine
from .logging_json import add_json_file_handler, configure_json_logging
from .migrate import migrate_config
from .stream import (
    AdapterManager,
    AdapterState,
    AuthManager,
    CompositeStreamAdapter,
    StreamRegistry,
)
from .textutil import clean_text, safe_print

log = logging.getLogger(__name__)


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="camfrog-autodj")
    ap.add_argument("-c", "--config", default="config.toml")
    ap.add_argument("--version", action="version", version=f"zAutoDJ {__version__}")
    ap.add_argument("--console", action="store_true", help="chat via stdin/stdout (no Camfrog)")
    ap.add_argument("--gui", action="store_true", help="open the desktop window")
    ap.add_argument("--lang", choices=["en", "th"], help="override config lang")
    ap.add_argument(
        "--check",
        action="store_true",
        help="check the setup (config, mpv, yt-dlp, folders, Camfrog window) and exit",
    )
    ap.add_argument(
        "--discover",
        action="store_true",
        help="find the room window and chat controls, save them to config.toml, then exit",
    )
    ap.add_argument(
        "--windows",
        action="store_true",
        help="list every visible window (exe, pid, class, title) and exit: shows what Camfrog looks like",
    )
    ap.add_argument(
        "--dump",
        metavar="TITLE_RE",
        help="print the control tree of the first window matching TITLE_RE and exit (use > tree.txt)",
    )
    ap.add_argument(
        "--say",
        metavar="TEXT",
        help="send TEXT into the room once and exit (tests chat sending)",
    )
    ap.add_argument("--no-discover", action="store_true", help="skip startup auto-discovery")
    ap.add_argument(
        "--log-file",
        metavar="PATH",
        help="also write the log to PATH (rotating); or set log_file in config",
    )
    ap.add_argument(
        "--log-json",
        action="store_true",
        help="output logs in JSON format (structured logging)",
    )
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--write-install-paths", action="store_true", help=argparse.SUPPRESS)
    return ap


def _add_log_file(path: str, level: int):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(
        path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    h.setLevel(level)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger().addHandler(h)


def main():
    # Must run before pywinauto/comtypes are imported so UIA wrappers are
    # generated in a writable directory instead of Program Files.
    from .paths import prepare_comtypes

    prepare_comtypes()
    a = _parser().parse_args()
    if getattr(sys, "frozen", False) and len(sys.argv) == 1:
        # zAutoDJ.exe is a windowed build: started with no arguments (double-click,
        # a launcher) a headless bot is invisible and cannot be stopped.  Open the GUI.
        a.gui = True
    if a.write_install_paths:
        # Called by the NSIS installer: persist absolute media-tool paths so a
        # deployed client never depends on CWD or relative resolution.
        from .discover import save_config
        from .paths import application_dir

        mpv_dir = application_dir() / "mpv"
        save_config(
            a.config,
            {
                "mpv_path": str(mpv_dir / "mpv.exe"),
                "ytdlp_path": str(mpv_dir / "yt-dlp.exe"),
            },
        )
        return
    level = logging.DEBUG if a.verbose else logging.INFO

    # Always install a console handler: no flag may silence startup logging.
    # _configure_logging() switches the formatter to JSON once config is loaded.
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(message)s")

    try:
        _run(a, level)
    except ConfigError as ex:
        safe_print(f"\nCannot start: {ex}\n", file=sys.stderr)
        sys.exit(2)
    except RuntimeError as ex:  # e.g. the Camfrog room window is not open
        log.error("%s", ex)
        sys.exit(1)


def _configure_logging(a, cfg, level):
    """Configure logging (JSON or text) based on CLI flags and config."""
    if a.log_json or getattr(cfg, "log_json", False):
        # Remove any existing handlers
        root_logger = logging.getLogger()
        for h in root_logger.handlers[:]:
            root_logger.removeHandler(h)
        # Add JSON console handler
        configure_json_logging(cfg, level=level)
        # Always write JSON logs to <install>/logs/ (APPDATA fallback).
        from .paths import resolve_log_path

        log_path = resolve_log_path(a.log_file or cfg.log_file)
        try:
            add_json_file_handler(cfg, str(log_path), level=level)
        except (OSError, PermissionError):
            log.warning(
                "cannot open log file %s; continuing without file logging",
                log_path,
            )
    else:
        # Standard text logging (handlers already set up by basicConfig)
        _setup_log_file(a, cfg, level)


def _apply_startup_update(cfg) -> bool:
    """Download and apply a newer zAutoDJ.exe before the bot starts.

    Returns True when the swap script was launched and startup must stop.
    """
    if not (cfg.auto_update_enabled and cfg.auto_update_apply_on_start):
        return False
    from .updater import Updater

    updater = Updater(cfg)
    if not (updater.check_for_update() and updater.apply_update()):
        return False
    log.info("auto-update: staged update, replacing the installed zAutoDJ.exe")
    return updater.launch_update_script()


def _load_startup_config(a, level):
    """Resolve, migrate, load and configure logging for the startup config."""
    _resolve_frozen_config_path(a)
    if os.path.exists(a.config):
        log.info("config: %s", os.path.abspath(a.config))
    else:
        log.warning(
            "config file %s not found: running with built-in defaults (copy config.example.toml to config.toml)",
            os.path.abspath(a.config),
        )
    _migrate_config(a.config)
    cfg = Config.load(a.config)
    _configure_logging(a, cfg, level)
    cfg = _relocate_config(a, cfg)
    if a.lang:
        cfg.lang = a.lang
    if a.console:
        cfg.chat_reader = cfg.chat_sender = "console"
    return cfg


def _run(a, level):
    if _handle_windows(a):
        return
    if _handle_dump(a):
        return
    cfg = _load_startup_config(a, level)
    if _run_check(a, cfg):
        return
    _auto_launch(cfg)
    if _auto_discover(a, cfg):
        return
    if _run_say(a, cfg):
        return
    _require_single_instance(a.config)
    if _apply_startup_update(cfg):
        return  # the batch file relaunches the freshly installed exe

    # Build the core adapter (Camfrog UIA or NullAdapter)
    adapter = _build_adapter(a, cfg)
    eng = Engine(cfg, adapter, cfg_path=a.config)

    # Start multi-platform streaming infrastructure if enabled
    stream_mgr = _start_stream_infrastructure(cfg, eng)
    if stream_mgr is not None:
        eng.adapter = stream_mgr["composite"]
        log.info(
            "multi-platform streaming enabled: %s",
            ", ".join(stream_mgr["adapters"]),
        )

    try:
        if a.gui:
            _run_gui(eng)
        else:
            eng.run()
    finally:
        # A failed GUI initialization must not leave streaming running.
        if stream_mgr is not None:
            _stop_stream_infrastructure(stream_mgr)


_INSTANCE_MUTEX: object = None  # handles held for the life of the process


def _create_mutex(name: str) -> tuple[object, bool]:
    """(handle, already_existed) for a named Win32 mutex; (None, False) elsewhere."""
    if os.name != "nt":
        return None, False
    import ctypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    k32.CreateMutexW.restype = ctypes.c_void_p
    handle = k32.CreateMutexW(None, False, name)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())  # type: ignore[attr-defined]
    already = ctypes.get_last_error() == 183  # type: ignore[attr-defined]  # ERROR_ALREADY_EXISTS
    return handle, already


def _single_instance(config_path: str) -> bool:
    """Claim this config for the bot; False if another zAutoDJ already runs with it.

    Live 2026-11-23 a second zAutoDJ.exe started on the same install and both
    attached to the room: every line would be posted twice and two mpv players
    ran at once.  One bot per config file (a second room needs its own config).
    """
    import hashlib

    global _INSTANCE_MUTEX
    key = os.path.normcase(os.path.abspath(config_path))
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    # The pre-0.4.0 name is claimed too: an old zAutoDJ.exe and a new zAutoDJ.exe on
    # the same config must not both run (double posts, two mpv players).
    handles = []
    for prefix in ("Local\\zAutoDJ-", "Local\\CamfrogAutoDJ-"):
        handle, existed = _create_mutex(prefix + digest)
        if existed:
            _show_already_running()
            return False
        handles.append(handle)
    _INSTANCE_MUTEX = handles
    return True


def _require_single_instance(config_path: str) -> None:
    if not _single_instance(config_path):
        raise RuntimeError(
            f"zAutoDJ is already running with {os.path.abspath(config_path)}; "
            "not starting a second copy (it would post and play everything twice)"
        )


def _show_already_running() -> None:
    """Tell a double-clicking user why no window opens (windowed exe has no console)."""
    if not getattr(sys, "frozen", False):
        return
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(  # type: ignore[attr-defined]
            None, "zAutoDJ is already running.", "zAutoDJ", 0x40
        )
    except (AttributeError, OSError):
        pass


def _run_gui(eng) -> None:
    """Start the engine and open the Tk desktop window.

    ``autodj.gui`` is imported lazily here (only under ``--gui``) so
    headless / console runs never pull in tkinter.  The import is wrapped so a
    shadowing/stale installed copy (older builds lack gui.py) yields an
    actionable error instead of a bare ModuleNotFoundError.
    """
    try:
        from .gui import App
    except ImportError:
        pkg = sys.modules.get("autodj")
        pkg_file = getattr(pkg, "__file__", "<unknown>")
        print(
            "\nCannot start GUI: 'autodj.gui' could not be imported.\n"
            f"  The 'autodj' package was loaded from: {pkg_file}\n"
            "  This usually means a stale pip-installed copy of camfrog-autodj\n"
            "  (older builds do not ship gui.py) is shadowing this repo's source.\n"
            "  Fix:\n"
            "    pip uninstall camfrog-autodj -y\n"
            "    python run_autodj.py --gui\n"
            "  Or install this repo editable:\n"
            "    pip install -e .\n",
            file=sys.stderr,
        )
        raise

    try:
        eng.start()
        App(eng).mainloop()
    finally:
        # App.close() normally shuts down the engine. A constructor/mainloop
        # failure or bare mainloop exit must still stop a started engine.
        if not eng.stop_evt.is_set():
            eng.shutdown()


def _handle_windows(a) -> bool:
    if not a.windows:
        return False
    from .windows import list_all

    for c in list_all():
        safe_print(f"exe={c.exe!r} pid={c.pid} class={c.cls!r} title={c.title!r}")
    return True


def _handle_dump(a) -> bool:
    if not a.dump:
        return False
    from pywinauto import Desktop  # type: ignore[import-untyped]  # pywinauto ships no py.typed stubs

    from .windows import candidates

    cs = [c for c in candidates(a.dump, visible_only=False) if c.pid != os.getpid()]
    if not cs:
        safe_print("no window matches", a.dump)
        return True
    Desktop(backend="uia").window(handle=cs[0].handle).print_control_identifiers()
    return True


def _resolve_frozen_config_path(a) -> None:
    # exe: also look next to zAutoDJ.exe
    if not os.path.exists(a.config) and getattr(sys, "frozen", False):
        alt = os.path.join(os.path.dirname(sys.executable), os.path.basename(a.config))
        if os.path.exists(alt):
            a.config = alt


def _migrate_config(path: str) -> None:
    # Migrate placeholder/invalid values before loading config.
    if not os.path.exists(path):
        return
    try:
        changes = migrate_config(path)
        for change in changes:
            log.info("config migration: %s", change)
    except Exception:  # migration must never prevent startup
        log.exception("config migration failed; continuing with existing config")


def _setup_log_file(a, cfg, level) -> None:
    # Default: <install>/logs/autodj.log so actions are inspectable next to the
    # installed program. Falls back to APPDATA when the install dir is read-only.
    from .paths import resolve_log_path

    log_path = resolve_log_path(a.log_file or cfg.log_file)
    try:
        _add_log_file(str(log_path), level)
    except (OSError, PermissionError):
        log.warning(
            "cannot open log file %s; continuing without file logging",
            log_path,
        )


def _relocate_config(a, cfg):
    # If config file is not writable (e.g. installed to Program Files), relocate to APPDATA
    # so settings changes and auto-discover can be saved.
    p = Path(a.config)
    if p.exists() and os.access(p, os.W_OK):
        return cfg
    from .paths import user_app_dir

    app_cfg_dir = user_app_dir()
    app_cfg_dir.mkdir(parents=True, exist_ok=True)
    app_cfg_path = app_cfg_dir / "config.toml"
    if p.exists() and not app_cfg_path.exists():
        shutil.copyfile(p, app_cfg_path)
        log.info(
            "config.toml not writable at %s; using %s instead",
            p,
            app_cfg_path,
        )
    p = app_cfg_path
    a.config = str(p)
    # Migrate the relocated config before loading
    _migrate_config(str(p))
    return Config.load(str(p))


def _run_check(a, cfg) -> bool:
    if not a.check:
        return False
    from . import doctor

    res = doctor.run_checks(cfg)
    safe_print(doctor.format_report(res))
    sys.exit(1 if doctor.has_failures(res) else 0)


def _auto_launch(cfg) -> None:
    if not (cfg.auto_launch and "uia" in (cfg.chat_reader, cfg.chat_sender)):
        return
    from .launcher import ensure_room

    try:
        ensure_room(cfg)
    except Exception as ex:  # noqa: BLE001 -- defensive; auto-launch must not crash the bot
        log.warning("auto-launch failed; continuing without Camfrog: %s", ex)


def _clean_comtypes_gen_cache(log: logging.Logger) -> list[str]:
    """Delete generated COM wrapper modules from comtypes' gen cache.

    Only ``*.py`` files (except ``__init__.py``) and ``__pycache__`` inside
    ``comtypes.client.gen_dir`` are removed: that is the generated cache
    comtypes rebuilds on demand.  The comtypes package itself is never touched.
    Returns the removed paths.
    """
    removed: list[str] = []
    try:
        import comtypes.client

        gen_dir = getattr(comtypes.client, "gen_dir", None)
    except Exception as ex:  # noqa: BLE001 -- best-effort cleanup
        log.debug("could not locate comtypes gen cache: %s", ex)
        return removed
    if not gen_dir or not os.path.isdir(gen_dir):
        return removed
    gen = Path(gen_dir)
    for entry in gen.iterdir():
        if entry.is_symlink():
            continue
        try:
            if entry.is_file() and entry.suffix == ".py" and entry.name != "__init__.py":
                entry.unlink()
                removed.append(str(entry))
            elif entry.is_dir() and entry.name == "__pycache__":
                shutil.rmtree(entry, ignore_errors=True)
                removed.append(str(entry))
        except OSError as ex:
            log.debug("could not remove %s: %s", entry, ex)
    if removed:
        log.warning(
            "removed %d generated comtypes module(s) from %s; "
            "restart AutoDJ to regenerate them and retry auto-discover",
            len(removed),
            gen,
        )
    return removed


def _print_discovery(ups: dict) -> None:
    """Echo the discovered updates to the console without crashing.

    The updates were already written to config.toml (UTF-8); this is only a
    convenience echo.  A console codepage that cannot encode some discovered
    characters (e.g. cp874 Thai with an emoji in the Camfrog window title) is
    handled by safe_print (unrepresentable characters are replaced), so this
    never aborts startup.
    """
    safe_print(ups)


def _auto_discover(a, cfg) -> bool:
    # Auto-discovery must never prevent the GUI from opening: log the failure
    # and continue with the existing config instead of crashing at startup.
    log = logging.getLogger(__name__)
    uses_uia = "uia" in (cfg.chat_reader, cfg.chat_sender)

    # --- First-run automatic discovery ---------------------------------------
    # On the very first launch (config window controls still at their defaults:
    # window_title_re=".*", view_type="Document", input_type="Edit") AutoDJ
    # attempts to discover the Camfrog room window and chat controls and saves
    # them to config.toml automatically, so the operator does not have to press
    # the Discover button manually.  This only applies when UIA is available.
    first_run = _is_first_run_config(cfg)
    if first_run and uses_uia:
        log.info(
            "first run detected: window controls are still at defaults; "
            "attempting automatic discovery of Camfrog room and chat controls"
        )
        # Force discovery even if auto_discover=False or --no-discover was passed.
        a.discover = True
        a.no_discover = False

    if a.discover and not uses_uia:
        # Returning False here used to fall through and start the whole bot.
        print("discovery needs chat_reader or chat_sender = 'uia' in config.toml")
        return True
    if not (uses_uia and (a.discover or (cfg.auto_discover and not a.no_discover))):
        return False
    from . import discover

    try:
        ups = discover.apply(cfg, a.config)
    except Exception as ex:  # pragma: no cover - defensive; discovery is best-effort
        log.exception("auto-discover failed; continuing without it")
        # A corrupted comtypes_gen cache (SyntaxError in a generated COM module)
        # breaks pywinauto import.  Clean it so discovery can retry.
        if isinstance(ex, SyntaxError) or "comtypes_gen" in str(ex) or "comtypes.gen" in str(ex):
            _clean_comtypes_gen_cache(log)
        ups = None
    if a.discover:
        if ups:
            _print_discovery(ups)
        else:
            print("nothing found: open the room window and try again")
        return True
    return False


def _is_first_run_config(cfg) -> bool:
    """Return True when the config window controls are still at factory defaults
    (meaning AutoDJ has never discovered a Camfrog room on this machine).

    Checks the keys that discovery fills in: window_title_re, view_type,
    view_index, input_type, input_index.  If they all match the defaults in
    Config, no discovery has ever succeeded.
    """
    defaults = {
        "window_title_re": ".*",
        "view_type": "Document",
        "view_index": 0,
        "input_type": "Edit",
        "input_index": -1,
    }
    return all(getattr(cfg, key, None) == val for key, val in defaults.items())


def _run_say(a, cfg) -> bool:
    if not a.say:
        return False
    ad = build_adapter(cfg)
    ad.send(clean_text(a.say))
    safe_print("sent:", a.say)
    return True


def _stop_stream_infrastructure(stream_mgr: dict) -> None:
    """Stop the multi-platform streaming manager on shutdown."""
    try:
        stream_mgr["manager"].stop()
    except Exception:  # noqa: BLE001 - shutdown must continue
        log.debug("stream manager stop failed", exc_info=True)


def _build_adapter(a, cfg):
    try:
        return build_adapter(cfg)
    except Exception as ex:  # Camfrog not open / pywinauto unavailable, ...
        if a.gui:
            # The window must still open so the user can run --check / --discover
            # from inside it; chat degrades to silent until Camfrog is reachable.
            # It keeps retrying, so opening the room later starts chat (and IMs)
            # without restarting AutoDJ.
            log.error(
                "cannot attach to Camfrog chat (%s); opening the GUI and retrying "
                "every 15 s until the room window is open",
                ex,
            )
            return ReattachingAdapter(cfg)
        raise


def _start_stream_infrastructure(cfg, eng):
    """Initialize multi-platform streaming: registry, auth, adapters, composite.

    Returns a dict with the composite adapter and manager, or None if streaming
    is not enabled.  The composite adapter wraps all platform adapters so the
    engine sees one chat source.
    """
    streams_cfg = cfg.streams or {}
    if not streams_cfg.get("enabled", False):
        return None

    # 1. Stream registry (thread-safe stream/room lifecycle)
    registry = StreamRegistry(stream_ttl_seconds=streams_cfg.get("registry_ttl_seconds", 86400.0))

    # 2. Auth manager (JWT tokens + API keys)
    auth_cfg = streams_cfg.get("auth", {})
    auth_manager = None
    if auth_cfg.get("enable", False):
        try:
            auth_manager = AuthManager(
                jwt_secret=auth_cfg.get("jwt_secret", ""),
                jwt_expiry=auth_cfg.get("jwt_expiry", "24h"),
                api_keys=auth_cfg.get("api_keys", []),
                allow_anonymous=auth_cfg.get("allow_anonymous", False),
            )
        except Exception as exc:  # fail closed: never run auth-protected streaming without auth
            log.error("stream auth enabled but failed to initialize: %s", exc)
            log.error(
                "multi-platform streaming disabled (fail-closed); fix [streams.auth] or set streams.enabled = false"
            )
            return None

    # 3. Adapter manager (routes messages through AutoDJ's command system)
    mgr = AdapterManager(
        config=cfg,
        registry=registry,
        command_callback=eng.ingest_chat,
        auth_manager=auth_manager,
        camfrog_reader=eng.adapter,
        camfrog_sender=eng.adapter,
    )
    mgr.start()

    # 4. Collect adapters and build composite
    adapters = {}
    with mgr._lock:
        adapters = dict(mgr._adapters)

    if not adapters:
        log.warning("multi-platform streaming enabled but no adapters connected")
        mgr.stop()
        return None

    composite = CompositeStreamAdapter(
        adapters=adapters,
        send_callback=lambda text: None,  # engine handles sending via eng.adapter
    )
    # Adapters are already connected by AdapterManager.start(); do not double-connect.
    composite._set_state(AdapterState.CONNECTED)

    return {
        "registry": registry,
        "auth": auth_manager,
        "manager": mgr,
        "composite": composite,
        "adapters": list(adapters.keys()),
    }


if __name__ == "__main__":
    main()
