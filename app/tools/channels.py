#!/usr/bin/env python3
"""Channel entry for this Hermes Agent instance.

    hermes-webui-channel list
    hermes-webui-channel enable  feishu|weixin|telegram
    hermes-webui-channel disable feishu|weixin|telegram
    hermes-webui-channel env              # which credential keys are present (redacted)

Writes config.yaml atomically (tmp + rename) and never prints secret values.
Restart the app afterwards for the gateway to pick the change up.
"""

import os
import sys
from pathlib import Path

DATA = Path(os.environ.get("HERMES_HOME") or os.environ.get("TRIM_PKGHOME", "/var/apps/hermes-webui/home") + "/data")
CONFIG = DATA / "config.yaml"
ENV = DATA / ".env"
NAMES = ("feishu", "weixin", "telegram")
PREFIXES = {
    "feishu": ("FEISHU_",),
    "weixin": ("WEIXIN_",),
    "telegram": ("TELEGRAM_",),
}


def load_yaml():
    try:
        from ruamel.yaml import YAML
        yaml = YAML()
        yaml.preserve_quotes = True
        with CONFIG.open("r", encoding="utf-8") as fh:
            return yaml, fh.read()
    except Exception:
        yaml = None
        return None, CONFIG.read_text(encoding="utf-8")


def read_config():
    try:
        from ruamel.yaml import YAML
        yaml = YAML()
        with CONFIG.open("r", encoding="utf-8") as fh:
            return yaml, yaml.load(fh)
    except Exception:
        import yaml as pyyaml
        return None, pyyaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}


def write_config(yaml_obj, data):
    tmp = CONFIG.with_suffix(".yaml.tmp")
    if yaml_obj is not None:
        with tmp.open("w", encoding="utf-8") as fh:
            yaml_obj.dump(data, fh)
    else:
        import yaml as pyyaml
        tmp.write_text(
            pyyaml.safe_dump(data, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    os.replace(tmp, CONFIG)


def env_keys():
    keys = set()
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8", errors="replace").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                keys.add(line.split("=", 1)[0].strip())
    return keys


def cmd_list():
    _, cfg = read_config()
    platforms = (cfg or {}).get("platforms", {})
    keys = env_keys()
    print(f"config: {CONFIG}")
    print(f"{'channel':10} {'enabled':8} {'credentials'}")
    for name in NAMES:
        block = platforms.get(name) if isinstance(platforms, dict) else None
        enabled = bool(block.get("enabled")) if isinstance(block, dict) else False
        creds = [k for k in keys if k.startswith(PREFIXES[name])]
        print(f"{name:10} {str(enabled):8} {len(creds)} key(s)")
    print("\n切换后需要重启应用（应用中心「停用 → 启用」）才生效。")


def cmd_toggle(name, enabled):
    if name not in NAMES:
        sys.exit(f"unknown channel: {name} (choose from {', '.join(NAMES)})")
    yaml_obj, cfg = read_config()
    cfg = cfg or {}
    platforms = cfg.setdefault("platforms", {})
    block = platforms.setdefault(name, {})
    block["enabled"] = enabled
    write_config(yaml_obj, cfg)
    print(f"{name}: enabled={enabled}")
    print("重启应用后生效：应用中心「停用 → 启用」，或 sudo appcenter-cli stop/start hermes-webui")


def cmd_env():
    keys = env_keys()
    for name in NAMES:
        present = sorted(k for k in keys if k.startswith(PREFIXES[name]))
        print(f"{name}: {', '.join(present) if present else '（无凭证）'}")


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return
    cmd = args[0]
    if cmd == "list":
        cmd_list()
    elif cmd in ("enable", "disable") and len(args) == 2:
        cmd_toggle(args[1], cmd == "enable")
    elif cmd == "env":
        cmd_env()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
