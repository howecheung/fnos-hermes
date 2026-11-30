# 更新说明

> 应用内「更新说明」页面读取本文件。当前版本：**0.23.5-4**（内核 `v0.23.5`，2026-11-30）。

## 0.23.5-4

**内核**：官方 Hermes Agent `v0.23.5`（Hearth 线最新稳定版，源码随包 + `install-stamp` 校验）。

**形态**：纯 Python 外壳 —— 面板 `app/webui`（hermes-webui）、进程管理 `supervisor.py`、包内反代对外 **8671**；网关 8643 与面板 8788 只绑回环。运行时随包 CPython 3.14.7，安装时现场建 venv。

**本版修复**
- 安装回调与升级回调统一实现：fnOS 升级会先后执行两者，此前只修其一 → 升级必挂在依赖冲突
- 装依赖改用显式 `--override`（Pillow 13 / cryptography 50 / pynacl 1.6），避开上游 `[tool.uv]` 的 3 天发布年龄门禁
- 换 venv 后重写入口 shebang，升级后 `hermes` 不再指向已删除的 `venv.new`
- 升级回调补齐面板依赖（`aiohttp` / `python-docx` / `openpyxl` / `python-pptx` / `edge-tts` / `psutil`）
- 所有 `pkill` 按实例路径限定，演练与同机多实例互不误杀

**升级注意**
- 数据目录 `/vol1/@apphome/hermes-webui/data` 保留；装完建议跑一次 `hermes config migrate`
- 回滚：装回上一版 fpk，数据不动（外壳代码随包，回滚等于回滚外壳）

## 版本轨迹

| 包版本 | 内核 | 说明 |
|---|---|---|
| 0.21.3-x | v0.21.3 | node 外壳（8660 / 9220） |
| 0.22.0-x | v0.22.0 | node 外壳，包内预置 node/npm |
| 0.22.5-42 | v0.22.5 | 纯 Python 外壳（webui + supervisor + 反代 8671） |
| **0.23.5-4** | **v0.23.5** | 当前版本 |

早期 node 外壳的构建脚本、截图与旧版说明已从仓库移除，需要时见 git 历史。

## 打包骨架来源

fnOS 生命周期脚本骨架复用自 [veenyi/fnos-hermes-agent](https://github.com/veenyi/fnos-hermes-agent)（GPL-3.0），面板为 Hermes Web UI Contributors（MIT），详见 [ATTRIBUTION.md](ATTRIBUTION.md)。