# hermes-webui 1.0.2-2 升级说明

上一版：`0.23.5-4`（内核 v0.23.5 + 面板 0.52.568）
本版：`1.0.2-2`（内核 v1.0.2 @ `750c82d8` + 面板 0.52.796）

---

## 一、内核 0.23.5 → 1.0.2

`v1.0.0`（Olympus，2026-12-08）= 自 v0.23.0 以来约 22110 次提交、5345 个 PR 的汇总版；
`1.0.1`（12-10）、`1.0.2`（12-11）为补丁，1.0.2 补齐了各平台桌面安装包。

按类别的实际影响：

| 领域 | 变化 |
|---|---|
| 上下文与成本 | 提示缓存自动保温（`cache_ttl: auto`），压缩前先续缓存；命中率可观测 |
| 子代理 | 崩溃后可续跑；默认取消 250 步上限（迁移 57 会清掉旧的 `delegation.max_iterations=250`） |
| 存储 | 会话存储改走 storage interface，`hermes_state.SessionDB` 退化为兼容替身（下个大版本移除） |
| 平台 | **飞书/Lark、微信、QQ、钉钉、企业微信、元宝移出内核变插件**；旧配置启动时自动迁移并安装插件 |
| 网关 | 群聊跑在网关、可跨机器组队；定时任务结果进 Inbox；webhook 签名改 V2（旧头直接 401） |
| 界面 | 桌面/Webapp 全新工作区（导航条 + 按机器/代理分组）；官方 dashboard 标记弃用 |
| 安装打包 | 仓库迁移 pnpm、node ≥ 26；桌面端不再打包 Chromium |
| 配置 | `config_version` 54 → 57：55 记录 Labs 平台离核、56 退休模型替换、57 取消子代理步数上限 |

不变的部分（本轮核对过）：`requires-python >=3.11,<3.15` 与 49 个 3.14 marker、`[tool.uv]` 的
`exclude-newer=3 天` 及 Pillow/cryptography/pynacl 覆写、`feishu|telegram|mcp` extras、
网关契约 `/health`、`/health/detailed`、`/v1/runs`、`/v1/responses`、`API_SERVER_PORT/KEY`。

## 二、面板 0.52.568 → 0.52.796

约 6 周、228 个小版本。与本部署相关的部分：

- **适配 1.0**：支持 storage interface、SessionDB 替身、Agent 0.23.6 起的模块搬迁
- **会话归属**：由飞书/微信等平台发起的会话在面板内**只读**（避免两端同时写入），新开的对话可写
- 修复：MCP 工具发现与 `/reload-mcp`、cron 复制任务语义、登录跳转与信任会话状态、Docker `:latest` 只跟稳定版
- 扩展契约未变：`app/webui-ext/channels`（渠道/知识库页）继续按原 manifest 加载

## 三、本包（打包层）改动

1. 面板整体换到 0.52.796，并重放 fnOS 自研图层：`channels_api.py`、`knowledge_api.py`、
   `weixin_qr_api.py`、`routes.py` 两处路由接线、`helpers.py` 的 CSP `frame-ancestors` 可配置
   （上游写死 `'none'`，不恢复则应用中心 iframe 白屏）；补 `startup_memory_limits.py`（796 新增依赖）
2. 新增 `app/tools/fnos_enable_plugins.py`：幂等写 `plugins.enabled`，兼容 `[]` / `[a, b]` / 空键 /
   无 `plugins` 段，尊重用户的 `plugins.disabled`，写完用 YAML 复验，失败才整份重写并留 `.bak`
3. 飞书/微信插件随包（`app/plugins-bundled/`）：装包期复制到 `data/plugins/` 并启用；半截目录自动重放
4. 面板渠道页：钉钉/QQ/企业微信标记「未内置」并拒绝开启（1.0 起它们是插件），`_set_enabled` 同样跳过
5. 构建脚本：manifest 版本替换支持 1.x（原先写死 `0.2x` 会静默不生效）、构建期清 `__pycache__`、
   删除死代码 `app/tools/channels.py`
6. 文档：README / ATTRIBUTION / manifest 同步 1.0.2 事实，新增三条踩坑速查

## 四、已知限制

- 面板自带「在线更新」不可用（`app/webui` 不是 git 仓库），升级只走本仓库 fpk；点「检查更新」会请求 api.github.com
- `hermes plugins enable/disable` 在本形态不可用（走 PM 的 venv 同步，需要 `uv.lock` 并联网解析，会挂住）；
  插件集改动走 `config.yaml` 的 `plugins.enabled` 或面板渠道页
- 钉钉 / QQ / 企业微信未随包，需要 `hermes plugins install <名字>`（GitHub 可达）
- 面板内飞书/微信会话只读，续聊需回到对应聊天工具

## 五、验证记录（2026-12-13）

- `tools/dryrun-install.sh` / `tools/dryrun-upgrade.sh` 两条演练通过（venv 3.14.7、`hermes --version` = 1.0.2）
- 沙箱：`/health` = 1.0.2；`/v1/runs` 真跑模型返回预期文本；面板 `/api/session/new` → `/api/chat/start` → SSE 出字；
  CSP 头带 `frame-ancestors`；扩展 `channels.js?v=30` 200；反代 8671 → 面板 200
- 全包扫描本机 `FEISHU_APP_SECRET` / `WEIXIN_TOKEN` 等真值：0 命中
- 装机（12-13 12:07，应用中心重装）：`feishu` / `weixin` / `api_server` 均 `connected`；插件 feishu、weixin、
  openviking、web-deepseek 全在；面板 31 个旧会话可读；OpenViking 由 supervisor 托管（PPID 正确）
- 回滚路径：装回 `0.23.5-4`，残留的 `data/plugins/{feishu,weixin}` 不会冲突（已实测）
