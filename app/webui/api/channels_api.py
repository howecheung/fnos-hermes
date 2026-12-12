"""Channel configuration API for the fnOS build.

GET  /api/channels          -> channel state + gateway platform status
POST /api/channels          -> {"name": "...", "enabled": bool, "env": {KEY: value}}
POST /api/channels/restart  -> ask the supervisor to restart the gateway

Writes are atomic (tmp + os.replace) and never echo secret values back.
"""

import json
import os
import time
import urllib.request
from pathlib import Path

# Ordered channel catalog. ``prefix`` is the namespace of .env keys the UI may
# write; platform names match gateway/config.py's Platform enum.
CHANNELS = [
    {
        "id": "weixin",
        "label": "微信",
        "hint": "iLink 个人微信 Bot：扫码授权后自动写入凭据",
        "docs": "https://ilinkai.weixin.qq.com",
        "qr": True,
        "prefix": ("WEIXIN_",),
        "fields": [
            ("WEIXIN_ACCOUNT_ID", "账号 ID", False),
            ("WEIXIN_TOKEN", "Token", True),
            ("WEIXIN_BASE_URL", "接入地址", False),
            ("WEIXIN_HOME_CHANNEL", "默认会话", False),
            ("WEIXIN_ALLOWED_USERS", "允许的用户", False),
        ],
    },
    {
        "id": "feishu",
        "label": "飞书",
        "hint": "飞书开放平台 → 企业自建应用，取 APP_ID / APP_SECRET",
        "docs": "https://open.feishu.cn/app",
        "prefix": ("FEISHU_",),
        "fields": [
            ("FEISHU_APP_ID", "App ID", False),
            ("FEISHU_APP_SECRET", "App Secret", True),
            ("FEISHU_HOME_CHANNEL", "默认会话", False),
            ("FEISHU_ALLOWED_USERS", "允许的用户", False),
        ],
    },
    {
        "id": "dingtalk",
        "label": "钉钉",
        "hint": "钉钉开放平台 → 应用 → 机器人（Stream 模式）",
        "docs": "https://open-dev.dingtalk.com",
        "prefix": ("DINGTALK_",),
        "fields": [
            ("DINGTALK_CLIENT_ID", "Client ID", False),
            ("DINGTALK_CLIENT_SECRET", "Client Secret", True),
            ("DINGTALK_HOME_CHANNEL", "默认会话", False),
            ("DINGTALK_ALLOWED_USERS", "允许的用户", False),
            ("DINGTALK_WEBHOOK_URL", "机器人 Webhook", False),
        ],
    },
    {
        "id": "qqbot",
        "label": "QQ",
        "hint": "QQ 开放平台（q.qq.com）→ 机器人，取 AppID / Client Secret",
        "docs": "https://q.qq.com",
        "prefix": ("QQ_", "QQBOT_"),
        "fields": [
            ("QQ_APP_ID", "App ID", False),
            ("QQ_CLIENT_SECRET", "Client Secret", True),
            ("QQ_ALLOWED_USERS", "允许的用户", False),
            ("QQ_GROUP_ALLOWED_USERS", "允许的群", False),
            ("QQBOT_HOME_CHANNEL", "默认频道", False),
        ],
    },
    {
        "id": "wecom",
        "label": "企业微信",
        "hint": "企业微信 → 智能机器人，取 Bot ID / Secret",
        "docs": "https://developer.work.weixin.qq.com",
        "prefix": ("WECOM_",),
        "fields": [
            ("WECOM_BOT_ID", "Bot ID", False),
            ("WECOM_SECRET", "Secret", True),
            ("WECOM_HOME_CHANNEL", "默认会话", False),
            ("WECOM_ALLOWED_USERS", "允许的用户", False),
        ],
    },
    {
        "id": "telegram",
        "label": "Telegram",
        "hint": "@BotFather 建机器人，取 BOT_TOKEN",
        "docs": "https://core.telegram.org/bots",
        "prefix": ("TELEGRAM_",),
        "fields": [
            ("TELEGRAM_BOT_TOKEN", "Bot Token", True),
            ("TELEGRAM_ALLOWED_USERS", "允许的用户", False),
        ],
    },
    {
        "id": "slack",
        "label": "Slack",
        "hint": "Slack App（Socket Mode）→ Bot Token + App Token",
        "docs": "https://api.slack.com/apps",
        "prefix": ("SLACK_",),
        "fields": [
            ("SLACK_BOT_TOKEN", "Bot Token", True),
            ("SLACK_APP_TOKEN", "App Token", True),
            ("SLACK_ALLOWED_USERS", "允许的用户", False),
            ("SLACK_HOME_CHANNEL", "默认频道", False),
        ],
    },
    {
        "id": "discord",
        "label": "Discord",
        "hint": "Discord Developer Portal → Bot，取 Bot Token",
        "docs": "https://discord.com/developers/applications",
        "prefix": ("DISCORD_",),
        "fields": [
            ("DISCORD_BOT_TOKEN", "Bot Token", True),
            ("DISCORD_ALLOWED_USERS", "允许的用户", False),
            ("DISCORD_HOME_CHANNEL", "默认频道", False),
        ],
    },
]

NAMES = tuple(ch["id"] for ch in CHANNELS)
PREFIX = {ch["id"]: ch["prefix"] for ch in CHANNELS}
FIELDS = {ch["id"]: [f[0] for f in ch["fields"]] for ch in CHANNELS}

# Hermes 1.0 moved these platforms out of core into catalog plugins. This build
# ships feishu/weixin under app/plugins-bundled; the rest still need
# `hermes plugins install <name>` (GitHub reachable) before they can run, and
# `hermes plugins enable` is not usable here (it routes through the PM venv
# sync). Surface that instead of pretending the channel can be switched on.
LEFT_CORE_PLUGINS = ("feishu", "weixin", "dingtalk", "qqbot", "wecom")


def _plugin_present(name: str) -> bool:
    if name not in LEFT_CORE_PLUGINS:
        return True
    return (_home() / "plugins" / name).is_dir()


def _require_available(name: str) -> None:
    if _plugin_present(name):
        return
    raise ValueError(
        "渠道 {} 自 Hermes 1.0 起是插件，本包只内置飞书/微信；"
        "要启用请先装插件：hermes plugins install {}（需可访问 GitHub）".format(name, name)
    )
SECRET_HINTS = ("SECRET", "TOKEN", "KEY", "PASSWORD")

_GATEWAY_CACHE = {"at": 0.0, "data": None}
_GATEWAY_TTL = 3.0


def _home() -> Path:
    return Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")


def _var_dir() -> Path:
    env = os.environ.get("HERMES_WEBUI_VAR_DIR") or os.environ.get("VAR_DIR")
    if env:
        return Path(env)
    # fnOS app dirs: data lives in @apphome, logs in @appdata
    home = _home()
    guess = home.parent / "hermes-webui"
    return Path(os.environ.get("HERMES_WEBUI_LOG_DIR") or guess)


def _config_path() -> Path:
    return _home() / "config.yaml"


def _env_path() -> Path:
    return _home() / ".env"


def _read_yaml(path: Path):
    try:
        from ruamel.yaml import YAML

        yaml = YAML()
        with path.open("r", encoding="utf-8") as fh:
            return yaml, yaml.load(fh) or {}
    except Exception:
        import yaml as pyyaml

        return None, pyyaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _write_yaml(path: Path, yaml_obj, data):
    tmp = path.with_name(path.name + ".tmp")
    if yaml_obj is not None:
        with tmp.open("w", encoding="utf-8") as fh:
            yaml_obj.dump(data, fh)
    else:
        import yaml as pyyaml

        tmp.write_text(
            pyyaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
        )
    os.replace(tmp, path)


def _read_env(path: Path):
    out = {}
    order = []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                out[k.strip()] = v
                order.append(k.strip())
    return out, order


def _write_env(path: Path, values, order):
    lines = [f"{k}={values[k]}" for k in order if k in values]
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _gateway_base() -> str:
    return (
        os.environ.get("HERMES_WEBUI_GATEWAY_BASE_URL")
        or os.environ.get("GATEWAY_BASE_URL")
        or "http://127.0.0.1:8643"
    ).rstrip("/")


def _gateway_key() -> str:
    key = os.environ.get("HERMES_WEBUI_GATEWAY_API_KEY") or os.environ.get("GATEWAY_API_KEY")
    if key:
        return key.strip()
    try:
        return (Path(os.environ.get("HERMES_HOME", "")) / ".api-server-key").read_text().strip()
    except OSError:
        return ""


def _gateway_status(force: bool = False) -> dict:
    """Gateway /health/detailed, cached briefly (the panel polls it)."""
    now = time.time()
    cached = _GATEWAY_CACHE
    if not force and cached["data"] is not None and now - cached["at"] < _GATEWAY_TTL:
        return cached["data"]

    payload = {"reachable": False, "running": False, "version": "", "platforms": {}}
    req = urllib.request.Request(_gateway_base() + "/health/detailed")
    key = _gateway_key()
    if key:
        req.add_header("Authorization", "Bearer " + key)
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        payload.update(
            {
                "reachable": True,
                "running": data.get("gateway_state") == "running",
                "version": str(data.get("version") or ""),
                "started_at": data.get("server_started_at"),
                "pid": data.get("pid"),
                "platforms": data.get("platforms") if isinstance(data.get("platforms"), dict) else {},
                "readiness": (data.get("readiness") or {}).get("status")
                if isinstance(data.get("readiness"), dict)
                else None,
            }
        )
    except Exception as exc:  # noqa: BLE001 - surfaced as "unreachable" in the UI
        payload["error"] = str(exc)
    cached["at"] = now
    cached["data"] = payload
    return payload


def _platform_state(gateway: dict, name: str) -> dict:
    entry = (gateway.get("platforms") or {}).get(name)
    if not isinstance(entry, dict):
        return {}
    return {
        "state": entry.get("state") or "unknown",
        "error_code": entry.get("error_code"),
        "error_message": entry.get("error_message"),
        "needs_attention": bool(entry.get("needs_attention")),
        "updated_at": entry.get("updated_at"),
    }


def _recent_sessions() -> dict:
    """Per-platform session count + last activity from gateway metadata.

    ``sessions/sessions.json`` is the gateway-owned identity map (same file the
    WebUI uses for messaging badges). Read-only and best-effort: a missing or
    malformed file just means no recent-activity line in the panel.
    """
    path = _home() / "sessions" / "sessions.json"
    out = {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return out
    if not isinstance(raw, dict):
        return out
    for entry in raw.values():
        if not isinstance(entry, dict):
            continue
        origin = entry.get("origin") if isinstance(entry.get("origin"), dict) else {}
        platform = str(origin.get("platform") or entry.get("platform") or "").strip().lower()
        if not platform:
            continue
        bucket = out.setdefault(platform, {"sessions": 0, "last_active": ""})
        bucket["sessions"] += 1
        stamp = entry.get("updated_at") or entry.get("last_active") or entry.get("created_at")
        if isinstance(stamp, (int, float)):
            iso = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stamp))
        else:
            iso = str(stamp or "")
        if iso and iso > bucket["last_active"]:
            bucket["last_active"] = iso
    return out


def snapshot() -> dict:
    _, cfg = _read_yaml(_config_path())
    platforms = (cfg or {}).get("platforms", {}) if isinstance(cfg, dict) else {}
    env, _ = _read_env(_env_path())
    gateway = _gateway_status()
    recent = _recent_sessions()
    out = {}
    for ch in CHANNELS:
        name = ch["id"]
        block = platforms.get(name) if isinstance(platforms, dict) else None
        items = []
        fields = {}
        for key, label, _secret in ch["fields"]:
            present = key in env
            secret = any(h in key for h in SECRET_HINTS)
            value = "" if secret else env.get(key, "")
            fields[key] = {"value": value, "present": present, "secret": secret}
            items.append(
                {
                    "key": key,
                    "label": label,
                    "present": present,
                    "secret": secret,
                    "value": value,
                }
            )
        required = [f[0] for f in ch["fields"] if f[0] in _required_keys(name)]
        missing = [k for k in required if k not in env]
        enabled = bool(block.get("enabled")) if isinstance(block, dict) else False
        out[name] = {
            "enabled": enabled,
            "available": _plugin_present(name),
            "bound": enabled and not missing,
            "configured": not missing,
            "missing": missing,
            "items": items,
            "fields": fields,
            "gateway": _platform_state(gateway, name),
            "recent": recent.get(name, {}),
        }
    return {
        "home": str(_home()),
        "gateway": {
            "reachable": gateway.get("reachable", False),
            "running": gateway.get("running", False),
            "version": gateway.get("version", ""),
            "started_at": gateway.get("started_at"),
            "pid": gateway.get("pid"),
            "error": gateway.get("error", ""),
            "readiness": gateway.get("readiness"),
        },
        "channels": out,
    }


def _required_keys(name: str) -> list:
    table = {
        "weixin": ["WEIXIN_ACCOUNT_ID", "WEIXIN_TOKEN"],
        "feishu": ["FEISHU_APP_ID", "FEISHU_APP_SECRET"],
        "dingtalk": ["DINGTALK_CLIENT_ID", "DINGTALK_CLIENT_SECRET"],
        "qqbot": ["QQ_APP_ID", "QQ_CLIENT_SECRET"],
        "wecom": ["WECOM_BOT_ID", "WECOM_SECRET"],
        "telegram": ["TELEGRAM_BOT_TOKEN"],
        "slack": ["SLACK_BOT_TOKEN", "SLACK_APP_TOKEN"],
        "discord": ["DISCORD_BOT_TOKEN"],
    }
    return table.get(name, [])


def save(payload):
    name = str(payload.get("name", "")).strip()
    if name not in NAMES:
        raise ValueError("unknown channel")
    _require_available(name)
    env, order = _read_env(_env_path())
    for key, value in (payload.get("env") or {}).items():
        key = str(key).strip()
        if not any(key.startswith(p) for p in PREFIX[name]) or key not in FIELDS[name]:
            raise ValueError(f"unsupported key: {key}")
        if value is None:
            # explicit clear from the allowlist editor
            env.pop(key, None)
            continue
        value = str(value).strip()
        if value:
            if key not in env:
                order.append(key)
            env[key] = value
    _write_env(_env_path(), env, order)

    yaml_obj, cfg = _read_yaml(_config_path())
    cfg = cfg or {}
    platforms = cfg.setdefault("platforms", {})
    block = platforms.setdefault(name, {})
    if "enabled" in payload:
        block["enabled"] = bool(payload["enabled"])
    _write_yaml(_config_path(), yaml_obj, cfg)
    _GATEWAY_CACHE["data"] = None
    return {"ok": True, "name": name, "enabled": bool(block.get("enabled"))}


def request_restart(target: str = "gateway") -> dict:
    """Drop a restart request for supervisor.py; it owns the child processes."""
    if target not in ("gateway", "webui", "all"):
        raise ValueError("unsupported target")
    var = _var_dir()
    try:
        var.mkdir(parents=True, exist_ok=True)
        tmp = var / "restart-request.json.tmp"
        tmp.write_text(
            json.dumps({"target": target, "requested_at": time.time()}) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, var / "restart-request.json")
    except OSError as exc:
        return {"ok": False, "error": f"cannot write restart request: {exc}"}
    return {"ok": True, "target": target, "requested": True}


def _send_json(handler, payload, status=200):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
    return True


def handle_channels_get(handler, parsed):
    return _send_json(handler, snapshot())


def handle_channels_status_get(handler, parsed):
    gateway = _gateway_status(force=True)
    return _send_json(
        handler,
        {
            "ok": True,
            "gateway": {
                "reachable": gateway.get("reachable", False),
                "running": gateway.get("running", False),
                "version": gateway.get("version", ""),
                "started_at": gateway.get("started_at"),
                "pid": gateway.get("pid"),
                "error": gateway.get("error", ""),
                "readiness": gateway.get("readiness"),
            },
            "platforms": gateway.get("platforms") or {},
        },
    )


def handle_channels_post(handler, parsed):
    try:
        length = int(handler.headers.get("Content-Length") or 0)
        payload = json.loads(handler.rfile.read(length) or b"{}")
        result = save(payload)
        status = 200
    except Exception as exc:  # noqa: BLE001 - surface validation to the UI
        result = {"ok": False, "error": str(exc)}
        status = 400
    return _send_json(handler, result, status)


def handle_channels_restart_post(handler, parsed):
    try:
        length = int(handler.headers.get("Content-Length") or 0)
        payload = json.loads(handler.rfile.read(length) or b"{}") if length else {}
        target = str(payload.get("target") or "gateway")
        result = request_restart(target)
        status = 200 if result.get("ok") else 503
    except Exception as exc:  # noqa: BLE001
        result = {"ok": False, "error": str(exc)}
        status = 400
    return _send_json(handler, result, status)


def _set_enabled(names, enabled: bool) -> list:
    yaml_obj, cfg = _read_yaml(_config_path())
    cfg = cfg or {}
    platforms = cfg.setdefault("platforms", {})
    changed = []
    for name in names:
        if enabled and not _plugin_present(name):
            continue  # plugin missing: never switch on a channel that cannot run
        block = platforms.setdefault(name, {})
        block["enabled"] = bool(enabled)
        changed.append(name)
    _write_yaml(_config_path(), yaml_obj, cfg)
    _GATEWAY_CACHE["data"] = None
    return changed


def handle_channels_bulk_post(handler, parsed):
    """Batch enable/disable: {"action": "enable-configured"|"disable-all"}."""
    try:
        length = int(handler.headers.get("Content-Length") or 0)
        payload = json.loads(handler.rfile.read(length) or b"{}")
        action = str(payload.get("action") or "")
        if action == "disable-all":
            changed = _set_enabled(list(NAMES), False)
        elif action == "enable-configured":
            snap = snapshot()
            names = [n for n in NAMES if snap["channels"][n]["configured"]]
            changed = _set_enabled(names, True)
        else:
            raise ValueError("unsupported action")
        return _send_json(handler, {"ok": True, "action": action, "changed": changed})
    except Exception as exc:  # noqa: BLE001
        return _send_json(handler, {"ok": False, "error": str(exc)}, 400)


def handle_channels_export_get(handler, parsed):
    """Download a sanitized config snapshot (secrets only as presence flags)."""
    snap = snapshot()
    out = {
        "exported_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "app": "hermes-webui",
        "channels": {},
    }
    for name, info in snap["channels"].items():
        values = {}
        secrets = []
        for item in info.get("items", []):
            if item["secret"]:
                if item["present"]:
                    secrets.append(item["key"])
                continue
            if item["present"]:
                values[item["key"]] = item["value"]
        out["channels"][name] = {
            "enabled": info["enabled"],
            "configured": info["configured"],
            "values": values,
            "secrets_present": secrets,
        }
    body = json.dumps(out, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Disposition", 'attachment; filename="hermes-channels.json"')
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)
    return True
