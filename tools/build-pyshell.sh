#!/bin/bash
# ============================================================================
# build-pyshell.sh — 为「纯 Python 外壳」形态（0.22.5-3x 起）构建 fnOS fpk
#
# 与 build-local.sh（node 外壳时代）的区别：
#   * 不需要 node/npm/pnpm，也不预构建 web_dist / ui-tui（面板是 app/webui 自带）
#   * 安装期才建 venv（cmd/install_callback 负责），构建只负责把源码装进包
#   * 上游 pnpm 迁移（>=0.23.0 根 package.json 拒 npm）对本形态无影响
#
# 用法：bash tools/build-pyshell.sh
# 环境变量：
#   HERMES_SRC_CACHE  官方源码 tarball 路径（默认 tools/.cache/hermes-src-$HERMES_TAG.tgz）
#   UV_BIN            包内 bin/uv 来源（默认取现役安装树，其次 PATH 里的 uv）
#   FNPACK            fnpack 路径（默认 tools/.cache/fnpack，回落系统 fnpack）
# ============================================================================
set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

# shellcheck disable=SC1091
. ./config/bootstrap/hermes-version.env
: "${PKG_VERSION:?缺少 PKG_VERSION}"
: "${HERMES_TAG:?缺少 HERMES_TAG}"
: "${HERMES_VERSION:?缺少 HERMES_VERSION}"

APPNAME="hermes-webui"
SRC_CACHE="${HERMES_SRC_CACHE:-$REPO_DIR/tools/.cache/hermes-src-$HERMES_TAG.tgz}"
FNPACK="${FNPACK:-$REPO_DIR/tools/.cache/fnpack}"
T0=$(date +%s)
say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }

say "1/7 环境检查"
[ -f "$SRC_CACHE" ] || { echo "缺源码包 $SRC_CACHE"; exit 1; }
gzip -t "$SRC_CACHE" || { echo "源码包损坏：$SRC_CACHE"; exit 1; }
[ -x "$FNPACK" ] || FNPACK=$(command -v fnpack) || { echo "找不到 fnpack"; exit 1; }
[ -f app/webui/server.py ] || { echo "app/webui 缺失（面板载荷）"; exit 1; }
[ -f app/python-runtime/*.tar.gz ] 2>/dev/null || ls app/python-runtime/*.tar.gz >/dev/null 2>&1 || {
  echo "app/python-runtime 缺 CPython 3.14 tarball"; exit 1; }

say "2/7 解官方源码并瘦身"
WORK=$(mktemp -d "$REPO_DIR/../fpk-build.XXXXXX")
trap 'rm -rf "$WORK"' EXIT
STAGE="$WORK/stage"
mkdir -p "$STAGE/app"
cp -a "$REPO_DIR/." "$STAGE/"
rm -rf "$STAGE/.git" "$STAGE/dist" "$STAGE/tools/.cache"
# 面板/工具目录直接入包：先清掉本地跑过 compileall 留下的 __pycache__ 与 .pyc
find "$STAGE/app" \( -name '__pycache__' -o -name '*.pyc' \) -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$STAGE/app/hermes-src"
mkdir -p "$STAGE/app/hermes-src"
tar -xzf "$SRC_CACHE" -C "$STAGE/app/hermes-src" --strip-components=1
SRC="$STAGE/app/hermes-src"
# 与 0.22.5-42 载荷同口径：不带测试/站点/前端工程
rm -rf "$SRC/tests" "$SRC/tests-js" "$SRC/evals" "$SRC/website" "$SRC/web" "$SRC/ui-tui" \
       "$SRC/docker" "$SRC/nix" "$SRC/docs" "$SRC/apps" "$SRC/contributors" \
       "$SRC/uv.lock" "$SRC/pnpm-lock.yaml" "$SRC/pnpm-workspace.yaml"
find "$SRC" \( -name '__pycache__' -o -name '*.pyc' -o -name 'node_modules' -o -name '.git*' \) \
     -prune -exec rm -rf {} + 2>/dev/null || true
echo "源码体积: $(du -sh "$SRC" | cut -f1)"
# 官方 Webapp 前端（构建缓存 tools/.cache/webapp-dist-<tag>.tar.gz → app/webapp-dist）
# 放 app/ 层而不是 hermes-src：重装/升级覆盖源码后仍保留；supervisor 用
# HERMES_WEBAPP_DIST 指给网关（Hermes 1.1.0 官方支持的环境变量）。
WEBAPP_CACHE="${WEBAPP_DIST_CACHE:-$REPO_DIR/tools/.cache/webapp-dist-$HERMES_TAG.tar.gz}"
if [ ! -f "$WEBAPP_CACHE" ]; then
  echo "缺 Webapp 前端缓存 $WEBAPP_CACHE（先按 apps/desktop/scripts/build-webapp.mjs 构建并打包）"; exit 1
fi
gzip -t "$WEBAPP_CACHE" || { echo "Webapp 前端缓存损坏：$WEBAPP_CACHE"; exit 1; }
mkdir -p "$STAGE/app/webapp-dist"
tar -xzf "$WEBAPP_CACHE" -C "$STAGE/app/webapp-dist"
[ -f "$STAGE/app/webapp-dist/index.html" ] || { echo "Webapp 前端缺少 index.html"; exit 1; }
echo "Webapp 前端: $(du -sh "$STAGE/app/webapp-dist" | cut -f1)"

say "3/7 写版本与 install-stamp 与本地补丁"
"${PYTHON:-/vol1/@apphome/hermes-webui/data/venv/bin/python3}" "$REPO_DIR/tools/fnos_patch_plugin_toggle.py" "$SRC"
"${PYTHON:-/vol1/@apphome/hermes-webui/data/venv/bin/python3}" - "$SRC" "$HERMES_VERSION" "$HERMES_TAG" <<'PYEOF'
import json, re, sys, pathlib, datetime, subprocess
src, ver, tag = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
p = src / 'pyproject.toml'
t = p.read_text(encoding='utf-8')
t2 = re.sub(r'^version\s*=\s*"[^"]*"', f'version = "{ver}"', t, count=1, flags=re.M)
assert t2 != t, 'pyproject version 未替换'
p.write_text(t2, encoding='utf-8')
# tag → commit（git 协议，不吃 API 限流）
commit = None
try:
    out = subprocess.run(['git','ls-remote',
        'https://github.com/NousResearch/hermes-agent.git',
        f'refs/tags/{tag}^{{}}'], capture_output=True, text=True, timeout=60).stdout.strip()
    commit = out.split()[0] if out else None
except Exception:
    pass
stamp = {
  'schemaVersion': 2, 'commit': commit, 'commitDate': None, 'branch': tag,
  'builtAt': datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
  'dirty': False, 'source': 'local', 'distribution': 'fnos', 'updateMechanism': 'external',
  'baseVersion': ver, 'displayVersion': ver, 'distance': 0, 'payload': 'bootstrap', 'tag': None,
}
(src / 'install-stamp.json').write_text(json.dumps(stamp, indent=2) + '\n', encoding='utf-8')
print('stamp:', stamp['baseVersion'], commit[:12] if commit else '(commit?)')
PYEOF

say "4/7 装 bin/uv 与版本坐标"
if [ -n "${UV_BIN:-}" ] && [ -f "$UV_BIN" ]; then
  cp -f "$UV_BIN" "$STAGE/app/bin/uv"
elif [ -f /vol1/@appcenter/hermes-webui/bin/uv ]; then
  cp -f /vol1/@appcenter/hermes-webui/bin/uv "$STAGE/app/bin/uv"
elif command -v uv >/dev/null 2>&1; then
  cp -f "$(command -v uv)" "$STAGE/app/bin/uv"
else
  echo "找不到 uv 二进制（设置 UV_BIN）"; exit 1
fi
chmod 755 "$STAGE/app/bin/"*
# manifest 版本与描述
sed -i -E "s/^version += .*/version               = ${PKG_VERSION}/" "$STAGE/manifest"
sed -i -E "s/v[0-9]+\.[0-9]+\.[0-9]+(\+?)（MIT）/v${HERMES_VERSION}（MIT）/g" "$STAGE/manifest"

say "5/7 fnpack 打包"
( cd "$STAGE" && "$FNPACK" build --directory "$STAGE" ) | tail -5
[ -f "$STAGE/${APPNAME}.fpk" ] || { echo "fnpack 未产出 ${APPNAME}.fpk"; exit 1; }
mkdir -p "$REPO_DIR/dist"
FPK="$REPO_DIR/dist/${APPNAME}_v${PKG_VERSION}.fpk"
mv -f "$STAGE/${APPNAME}.fpk" "$FPK"

say "6/7 追加小写 icon.png 并复核结构"
[ -f "$STAGE/icon.png" ] || cp "$STAGE/ICON.PNG" "$STAGE/icon.png"
# 注意：不要把 tar 直接接 grep -q —— grep 命中即退出会让 tar 吃 SIGPIPE，
# 配合 pipefail 会把「存在」误判成「缺失」。先落清单再查。
LST="$WORK/fpk.list"; tar -tzf "$FPK" > "$LST"
printf '%s\n' "清单（顶层）:"; awk -F/ '{print $1}' "$LST" | sort -u | tr '\n' ' '; echo
grep -qx 'cmd/install_callback' "$LST" || { echo "缺 cmd/install_callback"; exit 1; }
grep -qx 'manifest' "$LST" || { echo "缺 manifest"; exit 1; }
echo "app.tgz 内含检查:"
tar -xzf "$FPK" -C "$WORK" app.tgz
ALST="$WORK/app.list"; tar -tzf "$WORK/app.tgz" > "$ALST"
grep -qx 'webui/server.py' "$ALST" || { echo "app.tgz 缺 webui/server.py"; exit 1; }
grep -qx 'hermes-src/pyproject.toml' "$ALST" || { echo "app.tgz 缺 hermes-src"; exit 1; }
grep -qE '^python-runtime/.*\.tar\.gz$' "$ALST" || { echo "app.tgz 缺 python-runtime"; exit 1; }
grep -qx 'bin/uv' "$ALST" || { echo "app.tgz 缺 bin/uv"; exit 1; }

say "7/7 结果"
ls -lh "$FPK"
echo "SHA256: $(sha256sum "$FPK" | cut -d' ' -f1)"
echo "耗时: $(( $(date +%s) - T0 ))s"