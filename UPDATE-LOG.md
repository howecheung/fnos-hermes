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