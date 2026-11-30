## 0.23.5-4 — 升级回调与安装回调合并（2026-11-30 深夜）

- `upgrade_callback` 以 `install_callback` 为基准重写：只多「先停运行中实例」一段，其余逐字一致
  （此前漏了 venv shebang 修复、webui 依赖 aiohttp/python-docx 等，升级后 hermes 会指向不存在的 venv.new）
- 所有 `pkill` 改为按 `$TRIM_APPDEST` / `$DATA_DIR/venv` 路径限定：演练或同机多实例时不再误杀
- `tools/dryrun-upgrade.sh`：假环境模拟「已有旧 venv 的升级」，与 `dryrun-install.sh` 互补
- 验收：两条演练均 `hermes --version` = v0.23.5 (a428f534)，pillow 13 / lark-oapi 1.7.5 / aiohttp 3.14.5 齐全

⚠️ 0.23.5-1/-2/-3 作废（-1 升级回调未修；-2 遗留全局 pkill；-3 升级回调缺 shebang 修复与面板依赖）。

## 0.23.5-2 — 修升级回调（2026-11-30 深夜）

**0.23.5-1 真机升级失败**，根因：`install_callback` 修好了依赖冲突，但 `upgrade_callback`
是另一份独立实现（旧逻辑，uv 不带 `--override`），fnOS 升级时先跑 install 再跑 upgrade，
第二步在 Pillow 冲突上失败 → 应用停在未启动状态。用户只装了一个包也复现。

**本版修法**：
- `upgrade_callback` 同步改：中性目录 + 显式 `--override`（Pillow 13 / cryptography 50 / pynacl 1.6）
- `upgrade_callback` 补上 bundled python-runtime 解包（与 install 同款幂等）
- 两个回调的启动日志改为动态读 manifest 版本（原写死 0.23.0-1）
- 新增 `tools/dryrun-upgrade.sh`：假环境模拟已有旧 venv 的升级路径

**验收**：install 与 upgrade 两条路径的演练均通过（venv 重建为 0.23.5，pillow==13.0.0）。

## 0.23.5-1 — 内核升 v0.23.5（2026-11-30）

**背景**：按「只跟大版本」策略跟进 v0.23.0（Hearth Release）之后的稳定补丁线，内核 v0.22.5 → **v0.23.5**。
外壳形态不变（纯 Python：gateway 8643 / webui 8788 仅回环，包内反代 8671）。

**升级审计（实测，非推断）**：
- 契约面：`gateway run --replace`、`API_SERVER_PORT/KEY`、`/health`·`/health/detailed`·`/v1/health`·`/v1/runs` 全部保留；
  面板引用的 48 个内核模块在 0.23.5 中逐一存在。
- 依赖面：核心依赖仍全部带 `python_version >= '3.14'` → 包内 CPython 3.14 方案继续有效；`feishu/telegram` extras 存在。
- 插件面：`MemoryProvider` 抽象方法集未变；**OpenViking 插件的 `agent.message_content` 在 0.23 已迁到 `session_rules.turns`**，
  插件侧已做双路兼容（新路径优先，0.22.x 回退）。

**本次修掉的三个真阻塞**：
1. **Pillow 依赖冲突**：上游用 `[tool.uv] override-dependencies` 把 browser-harness 的 `pillow==12.3.0` 覆盖成 13.0.0，
   但 uv 只在**工作目录=源码目录**时读取该段 → `cmd/install_callback` 现在先 `cd "$SRC_DIR"` 再装，装完回切。
2. **安装日志版本号写死**（原为 0.23.0-1）→ 改为运行时从 manifest 读取。
3. **OpenViking 插件导入断点**（见上）。

**构建流水线换轨**：新增 `tools/build-pyshell.sh`（不需要 node/npm/pnpm；不预构建 web_dist/ui-tui）。
上游 0.23 把根 `package.json` 迁到 pnpm 并拒绝 npm —— 对本形态无影响（面板是 `app/webui`，非官方 Dashboard）。
源码瘦身口径与 0.22.5-42 一致：去掉 tests/tests-js/evals/website/web/ui-tui/docker/nix/uv.lock/pnpm-*。

**验证**：沙箱（隔离 HERMES_HOME）实测 —网关启动、`/health` 200、真实对话（deepseek-v4.1-flash-1017）正常、
面板登录+会话读取正常、web-deepseek 与 openviking 插件加载正常；另跑假环境 `install_callback` 全流程建 venv 通过。

## 0.22.5-42 — 现役装机回灌（2026-11-30 sync）

**形态切换（0.22.5-3x→-42，2026-10-30）**：node 外壳（monitor.js + 8660/9220）退役，
改为 **纯 Python 外壳**：`app/webui`（hermes-webui 面板，MIT，上游 Hermes Web UI Contributors）
+ `app/tools/supervisor.py`（按 gateway→webui→proxy 拉起，崩溃退避重启，含 /health 防卡死探针）
+ 包内反代对外 8671；网关 8643 仅回环、面板 8788 仅回环。
内核升到官方 **v0.22.5**，运行时随包 **CPython 3.14.7**（`app/python-runtime/*.tar.gz`）。

**本次入库内容**：cmd/ 九脚本、manifest、图标、app/{webui,webui-ext,tools,bin,ui,python-runtime}
均以装机树 `/vol1/@appcenter/hermes-webui` + `/var/apps/hermes-webui` 字节级为准回灌。

**已知欠账（下次打包前必补）**：
- `bin/uv`（49MB）与 `app/hermes-src` 不入库，构建时外部拉取；
- `tools/build-local.sh` 等流水线脚本仍停在 0.22.0-4 node 外壳形态，**尚未按 Python 外壳改造**，
  直接重跑会产出错误形态；
- 0.22.5-42 当时的工作副本未留存（旧实例数据目录已无权限），本条记录+装机树是唯一完整凭据。

# 更新说明

> 本文件随包分发，应用内「更新说明」页面读取它（按 `## vX.Y.Z` 分段）。

## v0.21.3-1

首个版本（本仓库自建打包）。

- 内置官方 Hermes Agent 源码 **v0.21.3（tag v2026.9.14）**，安装时 editable 安装
- 应用名 **fnos-hermes**，显示名「fnOS Hermes」
- 独立数据目录 `/vol1/@apphome/fnos-hermes/data`，独立系统用户 `fnos-hermes`
- 独立端口：Web 8660 / Gateway 8743 / Dashboard 9220
- 独立 Monitor socket：`fnos-hermes.sock`；CLI 软链 `/usr/local/bin/fnos-hermes`
- **可与官方社区包 hermes-agent 并存运行**，互不影响
- 安全修正：所有进程清理（pkill/pgrep）模式限定在本应用路径内，不会误杀其他 Hermes 实例
- 自更新通道指向本仓库 Releases

### 打包骨架来源

fnOS 生命周期脚本 / Web 控制台 / 监控守护等骨架复用自 [veenyi/fnos-hermes-agent](https://github.com/veenyi/fnos-hermes-agent)（GPL-3.0），详见 ATTRIBUTION.md。