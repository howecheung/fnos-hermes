# fnOS Hermes（hermes-webui）

把 [Nous Research 的 Hermes Agent](https://github.com/NousResearch/hermes-agent) 打包成**飞牛 fnOS 可安装的 `.fpk`**：内核源码随包内置、自带 CPython 运行时、安装时现场建 venv，应用中心一键安装/升级。

当前版本：**`hermes-webui_v1.1.0-6.fpk`**（内核 **v1.1.0**，面板 **0.52.797**，2026-12-24）。

## 上游来源

构建本包用到四个上游仓库：

| 组成 | 上游仓库 | 许可 | 本包怎么用 |
|---|---|---|---|
| 内核（Hermes Agent） | [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) | MIT | 按 `config/bootstrap/hermes-version.env` 指定 tag 下载源码，随 `.fpk` 内置 |
| 面板 / UI（hermes-webui） | [nesquena/hermes-webui](https://github.com/nesquena/hermes-webui) | MIT | 随版本更新放进 `app/webui`，只做 fnOS 适配 |
| 官方平台插件（飞书 / 微信） | [NousResearch/hermes-official-plugins](https://github.com/NousResearch/hermes-official-plugins) | MIT | 放在 `app/plugins-bundled/`，安装时复制到数据目录 |
| 打包骨架（fnOS 生命周期） | [veenyi/fnos-hermes-agent](https://github.com/veenyi/fnos-hermes-agent)（前身 [iranee/fnos-hermes-agent](https://github.com/iranee/fnos-hermes-agent)） | GPL-3.0 | 复用 `manifest`、`cmd/*`、`config/*`、`wizard/` 骨架 |

生命周期脚本、supervisor、反代、渠道/知识库页面为本仓库自写。来源与许可详见 [ATTRIBUTION.md](ATTRIBUTION.md)。

## 目录

- [上游来源](#上游来源)
- [1. 这是什么](#1-这是什么)
  - [1.1 与其它 Hermes 包的关系](#11-与其它-hermes-包的关系)
  - [1.2 版本轨迹](#12-版本轨迹)
- [2. 安装](#2-安装)
  - [2.1 安装步骤](#21-安装步骤)
  - [2.2 首次启动](#22-首次启动)
  - [2.3 升级与回滚](#23-升级与回滚)
- [3. 构建](#3-构建)
  - [3.1 两代形态](#31-两代形态)
  - [3.2 四条命令](#32-四条命令)
  - [3.3 流水线七步](#33-流水线七步)
  - [3.4 缓存与从零构建](#34-缓存与从零构建)
- [4. 验证](#4-验证)
  - [4.1 两条装包演练](#41-两条装包演练)
  - [4.2 沙箱起服务](#42-沙箱起服务)
  - [4.3 升版本审计](#43-升版本审计)
- [5. 发布](#5-发布)
- [6. 踩坑速查](#6-踩坑速查)
  - [6.1 构建](#61-构建) ｜ [6.2 安装](#62-安装) ｜ [6.3 运行](#63-运行) ｜ [6.4 发布](#64-发布)
- [7. 仓库导览](#7-仓库导览)
- [8. 致谢与许可](#8-致谢与许可)

---

## 1. 这是什么

一个**跟随上游内核版本**的打包工程：每个版本把官方 Hermes Agent 的指定 tag 打进包内，外面套一层自写外壳。

- **面板**：`app/webui`——独立 Web UI，聊天经网关 API（不依赖官方 Dashboard）
- **进程管理**：`app/tools/supervisor.py`——gateway → webui → proxy 顺序拉起，崩溃退避重启，`/health` 防卡死探针
- **入口**：包内反代 `app/tools/proxy.py`，对外只开 **8671**
- **运行时**：随包 CPython 3.14.7（`app/python-runtime/*.tar.gz`），安装时建 venv
- **渠道**：Hermes 1.0 起飞书/微信改为官方插件；本包把这两棵树放进 `app/plugins-bundled/`，安装时复制到 `data/plugins/` 并写入 `config.yaml` 的 `plugins.enabled`，不依赖首启联网拉取
- **未内置的渠道**：钉钉 / QQ / 企业微信 同样是插件，本包不带；面板渠道页会显示「未内置」并拒绝开启（提示 `hermes plugins install <名字>`），不会假装能切

| 端口 | 用途 | 绑定 |
|---|---|---|
| 8643 | 网关 API（OpenAI 兼容 + 平台适配器） | 127.0.0.1 |
| 8788 | 面板（hermes-webui） | 127.0.0.1 |
| 8671 | 对外反代（面板 + API） | 0.0.0.0 |

数据目录 `/vol1/@apphome/hermes-webui/data`，卸载保留；面板密码在 `data/.webui-password`。

### 1.1 与其它 Hermes 包的关系

| | 社区包 `hermes-agent` | 本包 `hermes-webui` |
|---|---|---|
| 显示名 | Hermes Agent | Hermes Agent |
| appname | `hermes-agent` | **`hermes-webui`** |
| 端口 | 8650 / 8742 / 9219 | **8671（对外）/ 8643 / 8788（回环）** |
| 运行用户 | `hermes-agent` | `hermes-webui` |
| 数据目录 | `/vol1/@apphome/hermes-agent/data` | `/vol1/@apphome/hermes-webui/data` |

两包身份、端口、用户、数据目录全隔离，可同时安装运行；本仓库所有进程清理都按实例路径限定，不会误杀另一个实例。

### 1.2 版本轨迹

| 包版本 | 内核 | 形态 |
|---|---|---|
| 0.21.3-x | v0.21.3 | node 外壳（monitor.js + 8660/9220） |
| 0.22.0-x | v0.22.0 | node 外壳，包内预置 node/npm 与 CPython 3.14 |
| 0.22.5-42 | v0.22.5 | **纯 Python 外壳**（webui + supervisor + 反代 8671） |
| 0.23.5-4 | v0.23.5 | 同上，内核升级；安装/升级回调重写 |
| 1.0.2-1 | v1.0.2 | 内核进 1.0；面板升 0.52.796（重放 CSP/渠道/知识库图层）；飞书/微信转为随包插件 |
| 1.0.2-2 | v1.0.2 | 审计修复：配置写入健壮性、渠道可用性、打包洁净；补升级说明（1.0.2-1 未发 Release） |
| 1.1.0-1 | v1.1.0 | 内核升 1.1.0（含 1.0.3–1.0.8）；面板 0.52.797；随包插件 feishu 2.1.3 / weixin 2.0.3，升级时按版本刷新 |
| 1.1.0-2 | v1.1.0 | 官方 Webapp 前端随包（`app/webapp-dist`，`HERMES_WEBAPP_DIST`） |
| 1.1.0-3/-4 | v1.1.0 | 尝试核心补丁实现插件开关（已撤） |
| 1.1.0-5 | v1.1.0 | 核心零改动；插件开关改为外壳脚本 `tools/fnos_plugin_toggle.py` |
| **1.1.0-6** | **v1.1.0** | 面板「设置 → 插件」加启用/停用开关（复用现有控件样式；仍不改核心） |

> 已废弃：0.23.5-1/-2/-3（升级路径缺陷），Release 页已标注。

本版升级明细见 [docs/CHANGELOG-1.1.0.md](docs/CHANGELOG-1.1.0.md)（内核 1.0.2→1.1.0 审计、面板与插件升级、打包层改动、已知限制）。上一版见 [docs/CHANGELOG-1.0.2.md](docs/CHANGELOG-1.0.2.md)。

## 2. 安装

### 2.1 安装步骤

1. 到 [Releases](../../releases) 下载 `hermes-webui_v<版本>.fpk`
2. 应用中心 → 本地安装 → 选择该 fpk
3. 等待 2–4 分钟：解包 → 建 venv → 装依赖（阿里云源优先，失败回落官方 PyPI）→ 冒烟测试
4. 安装完成后应用自动启动；飞书/微信在启动瞬间短暂断线后自动重连

> 若提示「请先卸载应用中心版本的 XX 后再操作手动安装」，真实含义是「已装同版本或更高版本」——看 `/var/apps/<appname>/manifest` 的 `version` 即可，**不要卸载**（详见 [6.2](#62-安装)）。

日志：安装回调 `/vol1/@appdata/hermes-webui/info.log`；安装器 `/var/log/apps/hermes-webui.log`。

### 2.2 首次启动

浏览器打开 `http://<NAS-IP>:8671`（或经飞牛 App 图标进入，走包内反代）。面板密码在 `data/.webui-password`（首装生成）。

模型、渠道、记忆均在面板内配置；配置文件 `data/config.yaml`。

### 2.3 升级与回滚

- **升级**：直接安装新版本 fpk，数据保留；跨大版本后建议跑一次 `hermes config migrate`
- **回滚**：装回上一版 fpk 即可，数据目录不动
- **注意**：外壳代码随包走，回滚等于回滚外壳（例如 0.23.5-4 → 0.22.5-42 会失去较新的 supervisor 补丁）
- **1.0.2 → 0.23.5-4 回滚**：`data/plugins/{feishu,weixin}` 会留在数据目录（0.23 内核自带同名平台，会忽略插件目录），不影响启动；`config.yaml` 里多出的 `plugins.enabled` 两条也只是空转

## 3. 构建

### 3.1 两代形态

| 形态 | 构建脚本 | 前置 | 说明 |
|---|---|---|---|
| **纯 Python 外壳（现役）** | `tools/build-pyshell.sh` | 只要 fnpack + 源码 tarball + uv | 面板是 `app/webui`，不预构建官方前端，**不需要 node/npm** |
| node 外壳（≤0.22.0-4，历史） | （脚本已移除） | Node 24 + 兼容 npm + 前端预构建 | 仅存于 git 历史的旧提交 |

### 3.2 四条命令

```bash
git clone https://github.com/howecheung/fnos-hermes.git && cd fnos-hermes

vim config/bootstrap/hermes-version.env    # PKG_VERSION / HERMES_TAG / HERMES_VERSION
bash tools/build-pyshell.sh                # 解源码 → 瘦身 → 写版本戳 → 拷 uv → fnpack
bash tools/dryrun-install.sh dist/<fpk>    # 全新安装演练（假 TRIM 环境，完整建 venv）
bash tools/dryrun-upgrade.sh dist/<fpk>    # 升级演练（模拟已有旧 venv）
```

产物 `dist/hermes-webui_v<版本>.fpk`（约 105MB）。发布见 [5](#5-发布)。

### 3.3 流水线七步

| # | 步骤 | 关键点 |
|---|---|---|
| 1 | 环境检查 | 源码 tarball 在 `tools/.cache/hermes-src-<tag>.tgz` 并 `gzip -t`；fnpack、`app/webui`、`python-runtime` 齐备 |
| 2 | 解源码并瘦身 | 去掉 `tests tests-js evals website web ui-tui docker nix docs apps contributors uv.lock pnpm-*`，清 `__pycache__`/`node_modules` |
| 3 | 写版本戳 | `pyproject.toml` version ← `HERMES_VERSION`；`install-stamp.json`（commit 由 `git ls-remote` 取 tag 指纹，不吃 API 限流） |
| 4 | 装 uv 与坐标 | `app/bin/uv` 从安装树拷入（不入库）；manifest 版本/描述按坐标改写 |
| 5 | fnpack 打包 | `fnpack build` 出包，`app.tgz` 的 MD5 由 fnpack 写回 manifest 的 `checksum` |
| 6 | 结构复核 | 清单先落文件再 `grep -qx`（**禁止 `tar \| grep -q`**：grep 提前退出触发 SIGPIPE，配合 pipefail 会误判缺失） |
| 7 | 交付 | 产物落 `dist/`，发布后同步到共享目录留档 |

### 3.4 缓存与「从零构建」

| 缓存 | 用途 |
|---|---|
| `tools/.cache/hermes-src-<tag>.tgz`（约 120MB） | 免重复下载官方源码 |
| `tools/.cache/webapp-dist-<tag>.tar.gz`（约 18MB） | 官方 Webapp 前端，构建时解到 `app/webapp-dist`（**必需**，缺则构建退出） |
| `app/bin/uv`（49MB，不入库） | 首次构建从已装实例拷入 |
| 系统 `fnpack` 或 `tools/.cache/fnpack` | 打包工具 |

Webapp 前端缓存生成方式：解官方源码到临时目录，用包内 Node/pnpm 跑
`node apps/desktop/scripts/build-webapp.mjs`，再 `tar -czf tools/.cache/webapp-dist-<tag>.tar.gz -C apps/desktop/dist-webapp .`。
其余缓存只加速；清空后需按上法重做 Webapp 缓存，`tools/build-pyshell.sh` 才能完整重建。

## 4. 验证

### 4.1 两条装包演练

`tools/dryrun-install.sh` 与 `tools/dryrun-upgrade.sh` 用假 `TRIM_APPDEST / TRIM_PKGHOME / TRIM_PKGVAR` 解包并跑真实回调，不碰现网。判据：

- 日志出现 `smoke test ok: Hermes Agent v<版本>`
- venv 内 `hermes --version` 正确；`pillow==13.0.0`、`lark-oapi`、`aiohttp` 齐全
- 升级演练必须同时看到 `repaired venv entry points`

**两条都要跑**：fnOS 升级会依次执行 `install_callback` 与 `upgrade_callback`（两份独立实现），只测一条会漏掉另一条的问题。

### 4.2 沙箱起服务

用隔离 `HERMES_HOME` 起一份网关（关闭平台适配器），验证 `/health` 200、`/v1/chat/completions` 能回话、面板能登录并列出会话。这一步能提前暴露依赖缺失——例如缺 `aiohttp` 时 api_server 会静默不启用。

### 4.3 升版本审计

升内核前先做接口审计，而不是直接打包：

- 外壳依赖的 CLI 契约：`python -m hermes_cli.main gateway run --replace`、`API_SERVER_PORT/KEY`、`/health`·`/v1/runs`
- 面板 `app/webui` 引用的内核模块是否仍存在（逐个 import 路径核对）
- `pyproject.toml` 的 `requires-python` 与 `python_version >= '3.14'` 标记数
- `[tool.uv]` 的 `override-dependencies` 与 `exclude-newer`（影响安装期解析，见 [6.2](#62-安装)）
- 上游补丁是否已自带：我们修过的文件在新 tag 里做字节级对比，已修则补丁脚本可退役

## 5. 发布

```bash
git push                                    # 先让 commit 到远端
# 建 Release（tag = PKG_VERSION，target_commitish = 该 commit）
# 上传资产到 Release API 返回的 upload_url
curl -sIL <browser_download_url> | grep -i content-length   # 与本地字节数逐位比对
```

三条铁律：

1. 资产必须 POST 到 Release API 返回的 **`upload_url`**（`uploads.github.com`）——打到 `api.github.com/.../assets` 会 404，且大文件传完才报错
2. 加 `--http1.1`：走代理 HTTP/2 易 `curl: (92) PROTOCOL_ERROR`
3. 必须校验 **HTTP 201 + `state=uploaded` + 回读 `Content-Length`**：curl 无 `-f` 时错误 JSON 也能让工具退出 0，会误报「上传完成」

`tools/publish-release.sh` 封装了上述流程（幂等：同名 Release 复用、同名资产先删再传）。

## 6. 踩坑速查

### 6.1 构建

| 坑 | 解法 |
|---|---|
| 上游 0.23 起根 `package.json` 迁 pnpm、拒绝 npm、要求 node≥26 | 只影响 node 外壳形态；纯 Python 外壳不读它 |
| 上游 gitignore 了官方前端产物 | 本形态不需要官方前端（面板是 `app/webui`），别为它引入 node 工具链 |
| `tar -tzf … \| grep -q` 在 `pipefail` 下误判 | 先落清单文件再 `grep -qx` |
| 重叠 sed 造出双重前缀 | 改完与上游原文全树 diff + `grep -rnE 'fnos-fnos\|hermes-hermes'` |

### 6.2 安装

| 坑 | 解法 |
|---|---|
| `browser-harness` 固定 `pillow==12.3.0`，与核心 `pillow==13.0.0` 冲突 | 装依赖时显式 `--override`（Pillow 13 / cryptography 50 / pynacl 1.6）；**不要**在源码目录跑 uv——那会同时启用 `[tool.uv]` 的 3 天发布年龄门禁，镜像缺上传日期时整轮解析判死 |
| `install_callback` 与 `upgrade_callback` 是两份独立实现 | 改装依赖逻辑必须同步改两个；只改一个会「全新安装 OK、升级失败」 |
| 换 venv 后 `hermes` 指向不存在的 `venv.new` | 必须重写入口 shebang（日志出现 `repaired venv entry points`） |
| 升级回调漏装面板依赖 | `aiohttp`/`python-docx`/`openpyxl`/`python-pptx`/`edge-tts`/`psutil` 要与 install 回调完全一致 |
| 全局 `pkill -f "hermes-webui.*"` 会误杀 | 一律按 `$TRIM_APPDEST` / `$DATA_DIR/venv` 路径限定 |
| 「请先卸载应用中心版本…」是误导文案 | 真实判定是「已装同版本或更高」，看 manifest 的 `version` |

### 6.3 运行

| 坑 | 解法 |
|---|---|
| 端口被孤儿进程占用，反代反复重启 | `ss -tlnp` 找 PID，确认属于本实例再杀；supervisor 会自行重启子进程 |
| 缺 `aiohttp` 时 api_server 静默不启用 | `gateway.log` 出现 `API Server: aiohttp not installed`；面板依赖必须在装包期装齐 |
| 插件导入旧模块路径 | 0.23 起 `agent.message_content` 迁到 `session_rules.turns`，插件需兼容两条路径 |
| 重装旧包覆盖新补丁 | 外壳代码随包走；回滚前先确认新版外壳已在用 |
| 面板换新后白屏（应用中心 iframe） | 上游把 `frame-ancestors` 写死 `'none'`；本仓库在 `api/helpers.py` 恢复 `HERMES_WEBUI_CSP_FRAME_ANCESTORS`，升级面板时别丢 |
| `hermes plugins enable/disable` 卡住或报缺 `uv.lock` | 该命令走 PM 的 venv 同步（要 uv.lock + 联网解析），本形态用不了；插件启用改成装包期直接写 `config.yaml` 的 `plugins.enabled` |
| 1.0 首启从 GitHub 现拉平台插件、互相抢锁 | 飞书/微信随包（`app/plugins-bundled/`），装包期落盘 + 启用，不再依赖首启网络 |
| 面板「关于/更新」页点了没反应或报 git 错 | 包内 `app/webui` 不是 git 仓库，面板自带的在线更新在本形态不可用；升级只走本仓库 fpk |
| 从 1.0.2 回滚到 0.23.5-4，`data/plugins/{feishu,weixin}` 还在 | 实测无害：0.23.5 会用这份插件接平台（版本 2.0.x 要求内核 ≥0.23.4），不冲突；想彻底回退再删这两个目录 |

### 6.4 发布

| 坑 | 解法 |
|---|---|
| 上传后 `browser_download_url` 为 null | 必须判 HTTP 201 + 字段非空，再看 `Content-Length` 与本地一致 |
| tag 已存在导致 422 | 先 `git push` 再建 Release；`target_commitish` 必须是远端已有的 commit |
| PAT 缺 `workflow` scope 推不了 `.github/workflows/**` | 工作流暂存 `tools/actions/`，补 scope 后 `git mv` 回去 |
| 交付副本权限 | 拷贝后 `chmod 644` + `stat -c '%A %U:%G %s %n'` 复核（`ls` 显示 `----------` 是 TrimACL 假象） |

## 7. 仓库导览

```
app/
  webui/            hermes-webui 面板（MIT，第三方）
  webui-ext/        面板扩展（渠道设置页）
  tools/            supervisor.py / proxy.py / channels.py
  bin/              hermes-webui、hermes-webui-channel（uv 二进制不入库）
  ui/               fnOS 桌面入口（config + images）
  python-runtime/   CPython 3.14.7 运行时分发包
  hermes-src/       官方内核源码（构建时解入，不入库）
cmd/                9 个 fnOS 生命周期脚本（install/upgrade/uninstall/config/main）
config/             bootstrap（版本坐标）/ privilege / resource
wizard/             安装向导
tools/              build-pyshell / dryrun-install / dryrun-upgrade / publish-release / make-icons
manifest            包元数据（appname / version / 图标 / checksum）
```

## 8. 致谢与许可

- 内置内核：[NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent)（**MIT**，版权归 Nous Research）
- 面板 / UI：[nesquena/hermes-webui](https://github.com/nesquena/hermes-webui)，Hermes Web UI Contributors（**MIT**）
- 打包骨架：[veenyi/fnos-hermes-agent](https://github.com/veenyi/fnos-hermes-agent)（→ [iranee/fnos-hermes-agent](https://github.com/iranee/fnos-hermes-agent)），见 [ATTRIBUTION.md](ATTRIBUTION.md)
- 打包代码：**GPL-3.0**，见 [LICENSE](LICENSE)