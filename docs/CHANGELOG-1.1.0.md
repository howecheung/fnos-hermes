# 1.1.0-6 升级说明（内核 v1.0.2 → v1.1.0）

- 包版本：`1.1.0-6`
- 内核：`v1.1.0`（tag `v1.1.0`，commit `064c0c9d`）
- 面板：`0.52.796 → 0.52.797`（仅 `static/messages.js` 长回合工具行修复）
- 随包官方插件：`feishu 2.0.1 → 2.1.3`（catalog sha `7828002`）、`weixin 2.0.2 → 2.0.3`（catalog sha `29d4315`）

## 上游变化（与本案相关）

- 配置 schema `57 → 61`，自动迁移，实测用户键（模型/记忆/插件/平台/显示等）全部保留。
- 新默认值：
  - `plugins.auto_apply: true`（插件每日自动更新）
  - `cron.proactive: true`（定时任务主动建议）
  - `display.prompt_suggestions: true`（每条多一次模型请求）
  - `goals.max_turns: 20 → 250`
  - `lsp.enabled: true → false`（一次性重置）
  - `stt.provider` 改为显式设置才用付费转写
- 网关启动新增「默认插件预装」（google / qqbot 等），会连 GitHub/目录站；本形态缺 `uv.lock` 会失败重试。`security.allow_lazy_installs: false` 可完全关闭，推荐升级后设置。
- 终端子进程不再继承 Hermes/插件/MCP 密钥（`terminal.env_passthrough` 显式放行）。
- 其余大项：视频生成、插件 SDK beta、电脑操作批处理、实时语音首响、后台预压缩、断网续跑、跨机器协作、按工具审批策略。

## 打包层改动

- `config/bootstrap/hermes-version.env`：`PKG_VERSION=1.1.0-1` / `HERMES_TAG=v1.1.0` / `HERMES_VERSION=1.1.0`。
- `cmd/install_callback` 第 4.9 段：随包插件改为**按版本比较刷新**（先前只判目录存在，升级不会替换旧插件树）；`upgrade_callback` 已按同一脚本重新生成，两份门禁 diff 只差停实例段与日志标签。
- `app/plugins-bundled/{feishu,weixin}`：升至 1.1.0 catalog 钉的 `2.1.3` / `2.0.3`，剔除 `tests/`，写入 `.hermes-catalog.json` 钉 sha。
- `app/webui`：面板 797 只换 `static/messages.js`，本地图层（CSP、channels/knowledge/weixin_qr 路由、`_version.py`）原样保留。

## 实测证据

- 全量 144 个 v1.0.2 源码哈希与官方一致（本包未打内核补丁）；v1.1.0 源码树 `gzip -t` 通过（120.8MB）。
- `dryrun-install.sh`：rc=0；`hermes --version` = 1.1.0；venv 含 `lark-oapi 1.9.0`、`python-telegram-bot 22.8`、`aiohttp`、`httpx`。
- `dryrun-upgrade.sh`：日志 `upgrade start (pkg 1.1.0-1)` → `repaired venv entry points` → `install end`；`hermes --version` rc=0（脚本末尾 BrokenPipe 属既有 `| head -2` 假失败）。
- 插件刷新逻辑：模拟旧树 `feishu 2.0.1 / weixin 2.0.2` → 输出 `refreshed feishu 2.0.1 -> 2.1.3`、`refreshed weixin 2.0.2 -> 2.0.3`。
- 配置迁移：真实 config 拷贝在沙箱跑 `migrate_config(interactive=False)`，`_config_version 57 → 61`，顶层键零丢失，model/memory/plugins/platforms/display 原值不变。
- 插件加载：沙箱 1.1.0 内核 `PluginManager.discover_and_load()` 加载 `openviking` / `feishu 2.1.3` / `weixin 2.0.3` / `web-deepseek`，无失败记录。
- 面板冒烟（0.52.797）：`/` 302、`/api/auth/login` 200、`/api/sessions` 200、`/api/channels` 200、`/api/knowledge` 200，CSP 带 `frame-ancestors 'self' http://127.0.0.1:5666`。
- 包内容：manifest `1.1.0-6` / `hermes-src/pyproject.toml` `1.1.0` / install-stamp `1.1.0 @ 064c0c9d` / 面板 `0.52.797` / 插件 `2.1.3`+`2.0.3`；`hermes-src/tests` 为 0；全包密钥扫描 0 命中；111MB（含 `app/webapp-dist` 35MB，637 个文件）；SHA256 `8bad83f7cb14f4e13783c27d8c47192c167c59a6e525d763024f2a216501f878`。

## 已知限制 / 升级后建议

- 官方 Webapp 前端已随包（1.1.0 源码现编，35MB）放在 `app/webapp-dist`，supervisor 通过 `HERMES_WEBAPP_DIST` 指给网关：升级覆盖 `hermes-src` 不会再丢前端；`webapp.enabled` 沿用用户配置（当前现网为关，需要时打开即可）。
- **核心源码零改动**：1.1.0-4 曾打过 `plugins_admission.py` 回退补丁，1.1.0-5 已撤；
- 插件开关两处入口：外壳脚本 `app/tools/fnos_plugin_toggle.py`（`list/enable/disable`）与**面板设置 → 插件**页的开关（1.1.0-6，新增 `api/plugins_api.py` + `POST /api/plugins/toggle`，复用现有 `plugin-toggle-switch` 控件样式，改 `config.yaml` 后发网关重启请求；只切换已有插件，exclusive/provider 类不显示开关）。
- 推荐升级后设置（避免新增联网/计费行为）：
  - `security.allow_lazy_installs false`
  - `plugins.auto_apply false`
  - `cron.proactive false`
  - `display.prompt_suggestions false`
  - `stt.provider` 保持现有显式配置（若有）
