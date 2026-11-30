#!/bin/bash
# 升级路径演练：假环境里跑 upgrade_callback（模拟已有旧 venv 的应用被升级）
set -euo pipefail
FPK="${1:?用法: dryrun-upgrade.sh <fpk>}"
T=$(mktemp -d /vol1/@apphome/hermes-webui/data/cache/scratch/dryup.XXXXXX)
echo "WORK=$T"
mkdir -p "$T/appdir" "$T/home/data" "$T/var" "$T/pkg" "$T/home/data/venv/bin"
tar -xzf "$FPK" -C "$T/pkg"
tar -xzf "$T/pkg/app.tgz" -C "$T/appdir"
# 模拟旧机器：data/python-runtime 已存在 + 一个旧 venv（含可执行的 python3）
tar -xzf "$T/appdir"/python-runtime/*.tar.gz -C "$T/home/data" 2>/dev/null || true
mkdir -p "$T/home/data/python-runtime"
tar -xzf "$T/appdir"/python-runtime/*.tar.gz -C "$T/home/data/python-runtime"
PY=$(ls "$T"/home/data/python-runtime/*/bin/python3.14 2>/dev/null | head -1)
ln -sf "$PY" "$T/home/data/venv/bin/python3"
ln -sf "$PY" "$T/home/data/venv/bin/python3.14"
echo "old venv python: $("$T/home/data/venv/bin/python3" -V)"
export TRIM_APPDEST="$T/appdir" TRIM_PKGHOME="$T/home" TRIM_PKGVAR="$T/var"
bash "$T/pkg/cmd/upgrade_callback"
echo "=== info.log tail ==="
tail -18 "$T/var/info.log"
echo "=== 结果核对 ==="
"$TRIM_PKGHOME/data/venv/bin/hermes" --version | head -2
"$TRIM_PKGHOME/data/venv/bin/python3" - <<'PY'
import importlib.metadata as m
for n in ('hermes-agent','lark-oapi','pillow','cryptography','aiohttp'):
    try: print(n, m.version(n))
    except Exception: print(n,'MISSING')
PY