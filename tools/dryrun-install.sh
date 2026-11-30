#!/bin/bash
# fpk 装包演练：在假环境里完整跑 install_callback（建 venv → 装依赖 → 冒烟 → 切换）
set -euo pipefail
FPK="${1:?用法: dryrun-install.sh <fpk>}"
T=$(mktemp -d /vol1/@apphome/hermes-webui/data/cache/scratch/dryrun.XXXXXX)
echo "WORK=$T"
mkdir -p "$T/appdir" "$T/home" "$T/var" "$T/pkg"
tar -xzf "$FPK" -C "$T/pkg"
tar -xzf "$T/pkg/app.tgz" -C "$T/appdir"
export TRIM_APPDEST="$T/appdir"
export TRIM_PKGHOME="$T/home"
export TRIM_PKGVAR="$T/var"
ls "$TRIM_APPDEST" | tr '\n' ' '; echo
bash "$T/pkg/cmd/install_callback"
echo "=== info.log tail ==="
tail -20 "$TRIM_PKGVAR/../home/data/info.log" 2>/dev/null || tail -30 "$TRIM_PKGVAR"/info.log 2>/dev/null || find "$T" -name 'info.log' -exec tail -25 {} \;
echo "=== venv check ==="
"${TRIM_PKGHOME}/data/venv/bin/hermes" --version
"${TRIM_PKGHOME}/data/venv/bin/python3" - <<'PY'
import importlib.metadata as m
for n in ('hermes-agent','lark-oapi','python-telegram-bot','aiohttp','httpx'):
    try: print(n, m.version(n))
    except Exception: print(n, 'MISSING')
PY