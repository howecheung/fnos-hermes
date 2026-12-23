# 归属与来源说明（ATTRIBUTION）

本仓库（howecheung/fnos-hermes）是一个 **fnOS 打包工程**，不自研 Hermes Agent 本体。代码来源如下。

## 1. Hermes Agent 本体（内核）

- 上游：https://github.com/NousResearch/hermes-agent
- 版权：Nous Research，许可 **MIT**
- 分发方式：**不随 git 仓库分发**（`app/hermes-src/` 在 `.gitignore` 中）。构建时按 `config/bootstrap/hermes-version.env` 指定的 tag 从官方仓库下载源码，随 `.fpk` 分发；安装脚本以 `uv pip install -e "hermes-src[feishu,telegram]"` editable 安装。

## 2. Web 面板（hermes-webui）

- 上游：https://github.com/nesquena/hermes-webui
- 来源：Hermes Web UI Contributors
- 版权：Copyright (c) 2025 Hermes Web UI Contributors，许可 **MIT**（见 `app/webui/LICENSE`）
- 形态：独立 Python HTTP 服务，聊天经网关 API（`HERMES_WEBUI_CHAT_BACKEND=gateway`），不依赖官方 Dashboard 前端
- 本仓库改动：只做 fnOS 适配（CSP 允许 iframe、扩展目录、密码文件位置），不改其业务逻辑

## 3. fnOS 打包骨架

- 直接来源：https://github.com/veenyi/fnos-hermes-agent （许可 **GPL-3.0**）
- 上游来源：https://github.com/iranee/fnos-hermes-agent （veenyi 仓库的前身）
- 复用范围（当前形态）：`manifest` 结构、`cmd/*` fnOS 生命周期脚本骨架、`config/{privilege,resource,prompts}`、`wizard/`、`ICON*.PNG`
- **不再复用**：`app/server/*`（Node 监控守护）与 `app/ui/*` 定制控制台——0.22.5-3x 起外壳改为纯 Python（`app/webui` + `app/tools/supervisor.py` + `app/tools/proxy.py`），node 外壳已退役
- 本仓库的改动：应用身份隔离（见下）、进程清理路径限定、安装/升级回调重写

## 4. 本仓库相对上游骨架的改动（逐条）

| 项 | 上游骨架 | 本仓库 | 原因 |
|---|---|---|---|
| appname | `hermes-agent` | **`hermes-webui`** | 与官方社区包并存安装 |
| 端口 | 8650 / 8742 / 9219 | **8671（对外反代）/ 8643 / 8788（回环）** | 避免冲突 |
| 运行用户 | hermes-agent | **hermes-webui** | 独立用户，卸载互不影响 |
| 数据目录 | `@apphome/hermes-agent/data` | `@apphome/hermes-webui/data` | 独立数据 |
| IPC socket | `hermes-agent.sock` | `app.sock` | 自己实现，命名沿用 |
| 进程清理 | `pkill -f "hermes.*gateway"` 等**无路径限定** | 按 `$TRIM_APPDEST` / `$DATA_DIR/venv` 限定 | **安全修正**：原写法会误杀同机其他 Hermes 实例，演练时也会误杀现网 |
| 运行时 | 主机 Python | 包内 **CPython 3.14.7** | 上游 0.22.1+ 核心依赖要求 3.14 |
| 更新通道 | veenyi/fnos-hermes-agent | howecheung/fnos-hermes Releases | 指向本仓库 |
| 平台插件 | 无（0.23 内核自带飞书/微信） | `app/plugins-bundled/{feishu,weixin}` 随包 | Hermes 1.0 把平台移出核心；官方插件 MIT，取自 `NousResearch/hermes-official-plugins`（feishu@a2cd37a、weixin@53b5b5b），仅作离线安装源，未改其代码 |

## 5. 渠道页视觉与交互参考（dsh-im）

- 上游：https://github.com/xmanrui/dsh-im （许可 **MIT**）
- 复用范围：仅 `app/webui-ext/channels/{channels.js,channels.css}` 的**视觉与交互样式**——渠道 logo 的 30×30 圆角方块与底色、白名单 chips 编辑器（Enter 添加 / × 移除）、渠道详情的接入/访问设置 Tab 分页
- 未复用其代码逻辑；dsh-im 本身是 DeepSeek Harness 的 IM 插件，非面板本体

## 6. 免责

本仓库为社区第三方打包，与 Nous Research 官方、飞牛官方均无隶属关系。使用风险自负。若打包骨架原作者（iranee / veenyi）对本仓库的复用方式有异议，请提 issue，我们会配合调整或移除相关内容。