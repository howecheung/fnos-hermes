"""fnOS build: enable/disable Hermes plugins from Settings -> Plugins.

Upstream's read-only plugin list is extended with a small toggle endpoint.
The fnOS package has no PM dependency environment (``uv.lock`` stripped), so
Hermes' own ``plugins enable`` path cannot run; this writes the plugin name into
``config.yaml``'s ``plugins.enabled`` / ``plugins.disabled`` directly (same
behaviour as ``app/tools/fnos_plugin_toggle.py``) and asks the supervisor to
restart the gateway.

Only plugins already present on disk (data/plugins or the bundled set) and
already mentioned in config can be toggled; installing new plugins still needs
their Python dependencies in the venv.
"""

from __future__ import annotations

import datetime
import json
import os
import re
from pathlib import Path

from api.channels_api import _config_path, _read_yaml, _write_yaml, request_restart

_APP = Path(__file__).resolve().parents[2]  # app/
_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.@/-]{0,119}$")


def _safe_name(name) -> str:
    value = str(name or "").strip()
    if not _NAME_RE.match(value) or ".." in value:
        return ""
    return value


def _plugin_dirs() -> set[str]:
    names: set[str] = set()
    home = _config_path().parent
    for base in (home / "plugins", _APP / "plugins-bundled"):
        try:
            for entry in base.iterdir():
                if entry.is_dir() and (entry / "plugin.yaml").is_file():
                    names.add(entry.name)
        except OSError:
            continue
    return names


def _lists(cfg: dict) -> tuple[list, list]:
    block = cfg.get("plugins")
    if not isinstance(block, dict):
        block = {}
        cfg["plugins"] = block
    enabled = block.get("enabled")
    disabled = block.get("disabled")
    if not isinstance(enabled, list):
        enabled = []
    if not isinstance(disabled, list):
        disabled = []
    block["enabled"] = [str(x) for x in enabled]
    block["disabled"] = [str(x) for x in disabled]
    return block["enabled"], block["disabled"]


def _toggleable_names(cfg: dict) -> set[str]:
    block = cfg.get("plugins") if isinstance(cfg.get("plugins"), dict) else {}
    enabled = block.get("enabled") if isinstance(block.get("enabled"), list) else []
    disabled = block.get("disabled") if isinstance(block.get("disabled"), list) else []
    installed = _plugin_dirs()
    # A plugin is switchable when its tree exists on disk, or when config
    # already references its exact key (covers core-bundled plugins by key).
    return {str(n) for n in installed | {str(x) for x in enabled} | {str(x) for x in disabled} if _safe_name(n)}


def decorate_visibility_payload(payload: dict) -> dict:
    """Annotate upstream's read-only plugin list with toggle capability."""
    try:
        _yaml, cfg = _read_yaml(_config_path())
        if not isinstance(cfg, dict):
            cfg = {}
        enabled, disabled = _lists(cfg)
        toggleable = _toggleable_names(cfg)
        has_toggle = False
        for plugin in payload.get("plugins", []) or []:
            key = _safe_name(plugin.get("key"))
            activation = str(plugin.get("activation") or "")
            can = (
                bool(key)
                and key in toggleable
                and key not in {"hermes-feishu-card"}
                and activation not in {"exclusive", "provider"}
            )
            plugin["toggleable"] = can
            plugin["config_enabled"] = key in enabled if key else False
            plugin["config_disabled"] = key in disabled if key else False
            has_toggle = has_toggle or can
        if has_toggle:
            payload["read_only"] = False
        payload["config_path_ok"] = True
    except Exception:  # pragma: no cover - never break the visibility endpoint
        payload.setdefault("plugins", [])
    return payload


def handle_plugins_toggle_post(handler, parsed) -> bool:
    from api.channels_api import _send_json

    try:
        length = int(handler.headers.get("Content-Length") or 0)
        raw = handler.rfile.read(length) if length > 0 else b"{}"
        body = json.loads(raw.decode("utf-8") or "{}")
    except Exception:
        return _send_json(handler, {"ok": False, "error": "invalid JSON body"}, status=400)

    name = _safe_name(body.get("name"))
    if not name:
        return _send_json(handler, {"ok": False, "error": "invalid plugin name"}, status=400)
    want_enabled = body.get("enabled")
    if not isinstance(want_enabled, bool):
        return _send_json(handler, {"ok": False, "error": "enabled must be a boolean"}, status=400)

    try:
        _yaml, cfg = _read_yaml(_config_path())
        if not isinstance(cfg, dict):
            return _send_json(handler, {"ok": False, "error": "config.yaml is not a mapping"}, status=500)
        enabled, disabled = _lists(cfg)
        if name not in _toggleable_names(cfg):
            return _send_json(handler, {"ok": False, "error": f"plugin '{name}' is not installed"}, status=400)

        if want_enabled:
            if name in enabled and name not in disabled:
                return _send_json(handler, {"ok": True, "name": name, "enabled": True, "changed": False})
            if name in disabled:
                disabled.remove(name)
            if name not in enabled:
                enabled.append(name)
        else:
            if name in disabled and name not in enabled:
                return _send_json(handler, {"ok": True, "name": name, "enabled": False, "changed": False})
            if name in enabled:
                enabled.remove(name)
            if name not in disabled:
                disabled.append(name)

        path = _config_path()
        stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
        backup = path.with_name(path.name + ".bak-" + stamp)
        try:
            backup.write_bytes(path.read_bytes())
        except OSError:
            pass
        _write_yaml(path, _yaml, cfg)
    except Exception as exc:
        return _send_json(handler, {"ok": False, "error": str(exc)}, status=500)

    restart = request_restart("gateway")
    return _send_json(handler, {
        "ok": True,
        "name": name,
        "enabled": want_enabled,
        "changed": True,
        "restart_requested": bool(restart.get("ok")),
    })
