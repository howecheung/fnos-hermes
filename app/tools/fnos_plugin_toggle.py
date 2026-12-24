#!/usr/bin/env python3
"""fnOS field helper: toggle an already-installed Hermes plugin.

Why this exists: upstream `hermes plugins enable/disable` routes through the PM
dependency solver (``uv.lock`` + PM install generations). This package ships
neither, so that command always fails. This helper edits ``plugins.enabled`` /
``plugins.disabled`` in ``data/config.yaml`` directly and asks the supervisor
to restart the gateway. The Hermes core stays byte-identical to upstream.

It only toggles plugins already present under ``data/plugins/`` (or the
bundled set); installing new plugins still needs their dependencies.

Usage:
  python3 fnos_plugin_toggle.py list
  python3 fnos_plugin_toggle.py enable  <name> [--no-restart]
  python3 fnos_plugin_toggle.py disable <name> [--no-restart]
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import time
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    sys.stderr.write("PyYAML is required (run with the Hermes venv python)\n")
    sys.exit(2)

APP = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("HERMES_HOME") or "/vol1/@apphome/hermes-webui/data")
if not (HOME / "config.yaml").is_file():
    HOME = Path("/vol1/@apphome/hermes-webui/data")
VAR = Path(os.environ.get("VAR_DIR") or "/vol1/@appdata/hermes-webui")


def _config_path() -> Path:
    return HOME / "config.yaml"


def _load() -> dict:
    data = yaml.safe_load(_config_path().read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise SystemExit("config.yaml is not a mapping")
    return data


def _installed() -> set[str]:
    names: set[str] = set()
    for base in (HOME / "plugins", APP / "plugins-bundled"):
        if base.is_dir():
            for entry in base.iterdir():
                if entry.is_dir() and (entry / "plugin.yaml").is_file():
                    names.add(entry.name)
    return names


def _lists(cfg: dict) -> tuple[list[str], list[str]]:
    block = cfg.get("plugins")
    if not isinstance(block, dict):
        block = {"enabled": [], "disabled": []}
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


def _write(cfg: dict) -> Path:
    path = _config_path()
    original = path.read_text(encoding="utf-8")
    stamp = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    backup = path.with_name(path.name + ".bak-" + stamp)
    backup.write_text(original, encoding="utf-8")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    os.replace(tmp, path)
    return backup


def _restart_requested() -> bool:
    try:
        VAR.mkdir(parents=True, exist_ok=True)
        tmp = VAR / "restart-request.json.tmp"
        tmp.write_text(
            json.dumps({"target": "gateway", "requested_at": time.time()}) + "\n",
            encoding="utf-8",
        )
        os.replace(tmp, VAR / "restart-request.json")
        return True
    except OSError as exc:
        print(f"restart request failed: {exc}")
        return False


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="toggle fnOS Hermes plugins")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("enable", "disable"):
        p = sub.add_parser(name)
        p.add_argument("plugin")
        p.add_argument("--no-restart", action="store_true")
    args = ap.parse_args(argv)

    cfg = _load()
    enabled, disabled = _lists(cfg)

    if args.cmd == "list":
        installed = _installed()
        print("installed:", ", ".join(sorted(installed)) or "(none)")
        print("enabled:  ", ", ".join(enabled) or "(none)")
        print("disabled: ", ", ".join(disabled) or "(none)")
        return 0

    name = args.plugin
    if name not in _installed():
        print(f"plugin '{name}' is not installed under {HOME / 'plugins'}")
        return 1

    if args.cmd == "enable":
        if name in enabled and name not in disabled:
            print(f"{name} is already enabled")
            return 0
        if name in disabled:
            disabled.remove(name)
        if name not in enabled:
            enabled.append(name)
    else:
        if name in disabled and name not in enabled:
            print(f"{name} is already disabled")
            return 0
        if name in enabled:
            enabled.remove(name)
        if name not in disabled:
            disabled.append(name)

    backup = _write(cfg)
    print(f"{name} {'enabled' if args.cmd == 'enable' else 'disabled'} (backup {backup.name})")
    if args.no_restart:
        print("config written; restart the gateway to apply")
    elif _restart_requested():
        print("restart requested; supervisor will restart the gateway shortly")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
