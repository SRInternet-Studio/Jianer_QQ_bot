<div align="center">

# <img src="https://github.com/user-attachments/assets/f63cbae0-7251-496b-b493-6e695ac1b25f" height="45" alt="Jianer Logo"/>  简儿 Jianer NEXT 4
<a href="https://app.fossa.com/projects/git%2Bgithub.com%2FSRInternet-Studio%2FJianer_QQ_bot?ref=badge_shield&issueType=security" alt="FOSSA Status"><img src="https://app.fossa.com/api/projects/git%2Bgithub.com%2FSRInternet-Studio%2FJianer_QQ_bot.svg?type=shield&issueType=security"/></a>
<img src="https://img.shields.io/badge/OneBot-11-black?logo=data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAHAAAABwCAMAAADxPgR5AAAAGXRFWHRTb2Z0d2FyZQBBZG9iZSBJbWFnZVJlYWR5ccllPAAAAAxQTFRF////29vbr6+vAAAAk1hCcwAAAAR0Uk5T////AEAqqfQAAAKcSURBVHja7NrbctswDATQXfD//zlpO7FlmwAWIOnOtNaTM5JwDMa8E+PNFz7g3waJ24fviyDPgfhz8fHP39cBcBL9KoJbQUxjA2iYqHL3FAnvzhL4GtVNUcoSZe6eSHizBcK5LL7dBr2AUZlev1ARRHCljzRALIEog6H3U6bCIyqIZdAT0eBuJYaGiJaHSjmkYIZd+qSGWAQnIaz2OArVnX6vrItQvbhZJtVGB5qX9wKqCMkb9W7aexfCO/rwQRBzsDIsYx4AOz0nhAtWu7bqkEQBO0Pr+Ftjt5fFCUEbm0Sbgdu8WSgJ5NgH2iu46R/o1UcBXJsFusWF/QUaz3RwJMEgngfaGGdSxJkE/Yg4lOBryBiMwvAhZrVMUUvwqU7F05b5WLaUIN4M4hRocQQRnEedgsn7TZB3UCpRrIJwQfqvGwsg18EnI2uSVNC8t+0QmMXogvbPg/xk+Mnw/6kW/rraUlvqgmFreAA09xW5t0AFlHrQZ3CsgvZm0FbHNKyBmheBKIF2cCA8A600aHPmFtRB1XvMsJAiza7LpPog0UJwccKdzw8rdf8MyN2ePYF896LC5hTzdZqxb6VNXInaupARLDNBWgI8spq4T0Qb5H4vWfPmHo8OyB1ito+AysNNz0oglj1U955sjUN9d41LnrX2D/u7eRwxyOaOpfyevCWbTgDEoilsOnu7zsKhjRCsnD/QzhdkYLBLXjiK4f3UWmcx2M7PO21CKVTH84638NTplt6JIQH0ZwCNuiWAfvuLhdrcOYPVO9eW3A67l7hZtgaY9GZo9AFc6cryjoeFBIWeU+npnk/nLE0OxCHL1eQsc1IciehjpJv5mqCsjeopaH6r15/MrxNnVhu7tmcslay2gO2Z1QfcfX0JMACG41/u0RrI9QAAAABJRU5ErkJggg==" alt="OneBot 11">
<img src="https://img.shields.io/badge/Language-Python-coral" alt="Language">
<img src="https://img.shields.io/static/v1?label=LICENSE&message=AGPL-3.0&color=lightgrey" alt="License">
<img alt="GitHub Stars" src="https://img.shields.io/github/stars/SRInternet-Studio/Jianer_QQ_bot?label=Stars">
<img alt="GitHub Downloads (all assets, all releases)" src="https://img.shields.io/github/downloads/SRInternet-Studio/Jianer_QQ_bot/total?style=social&logo=github&label=%E4%B8%8B%E8%BD%BD%E9%87%8F">

开源 · 模块化 · 多协议 —— 支持 Milky / OneBot 11 / 飞书的聊天机器人<br/>
内置多模型 [AI Agent](plugins/JianerAI/README.md)、长期记忆、[舞萌 DX](plugins/MaimaiDX/README.md)、Wordle 与群管插件

#### [加入官方QQ群](https://qm.qq.com/q/f3QGDkdp6M)｜[加入开发者社区](https://qm.qq.com/q/T1bKDlRCIW)

#### [🌐 产品中心](https://app.sr-studio.cn)｜[💖 支持我们](https://afdian.com/a/srinternet)｜[📝 反馈问题](https://github.com/SRInternet-Studio/Jianer_QQ_bot/issues)

###### [在 Bilibili 上关注我们，时刻了解最新发明 →](https://space.bilibili.com/1969160969)

</div>

> [!CAUTION]
>
> 这里是简儿的 **Canary（`dev`）分支**，**仍在开发中**。请不要直接投入生产环境使用，出现任何问题我们均不负任何责任。

## 特性

> [!TIP]
>
> 在群聊中发送 `~帮助` 或 `@简儿 帮助` 可查看当前可用指令与插件帮助。

### 核心与协议

- [x] 基于 JianerCore（`jianer-bot >= 0.93.0`）重构运行时
- [x] 支持 Milky、OneBot 11 与飞书长连接协议
- [x] 支持目录插件与单文件插件，支持 `~重载插件`、`~启用插件`、`~禁用插件`

### AI 与 Agent（JianerAI）

- [x] 支持 OpenAI（`Chat Completions` / `Responses`）与 Google Gemini 多模型对话及工具调用
- [x] 群白名单与私聊独立持久上下文（Main / System Context），自动缓冲合并短消息（Collector）
- [x] 全局人设切换、EdgeTTS 语音回复、回复后缀与可选内容审核
- [x] 长期记忆（SQLite + FAISS + 图谱检索 + 可选 Web 控制台）
- [x] 内置联网搜索、以图搜文、和风天气、GitHub 仓库读取、信息卡制图、受控浏览器、Sub-Agent、Agent Skills 与 MCP 扩展

### 娱乐插件

- [x] 舞萌 DX 查分与出图（`MaimaiDX`）
- [x] Wordle 猜词游戏（`Wordle`）
- [x] ACG / Pixiv 生图（`GenerateFromACG` / `GenerateFromPixiv`）
- [x] 高级名人名言（`AdvancedQuote`）
- [x] QQ 账号 / 群资料查询（`CheckAccount` / `CheckGroup`）
- [x] 名片点赞（`LikePlugin`）
- [x] 戳一戳、夸赞与表情复述（`InteractionEvents`）

### 群管与运维

- [x] 撤回、禁言、踢人、退群与群头衔管理（`Admin`）
- [x] 三级权限体系（`ROOT_User` / `Super_User` / `Manage_User`）
- [x] 飞书账号与 QQ 身份绑定（`FeishuBinding`）
- [x] 图文群发与定时群发（`Broadcast`）
- [x] 入群欢迎与加群关键词自动审批（`InteractionEvents`）
- [x] 服务器命令执行（`RunCommand`）与运行状态感知（`HelpInfo`）

## 部署与快速开始

> [!WARNING]
>
> 配置自己的简儿机器人时，请勿使用与官方简儿机器人相同的个人信息：不要使用 `简儿`、`简儿机器人`、`简 • 以莉贝芬`、`是简儿吖` 等名称作为机器人昵称，也不要使用官方账号头像或本项目图标作为机器人头像，以免造成误解或侵权。
>
> 官方简儿机器人账号为 `2399451783`。

需要 **Python 3.11 / 3.12**（推荐使用 [`uv`](https://docs.astral.sh/uv/) 管理依赖，锁文件固定在 `pyproject.toml` 与 `uv.lock` 中）：

1. 复制示例配置文件并按需填写：
   - `config.example.json` → `config.json`（协议连接、管理员 `ROOT_User`、Bot 名称等）
   - `.env.example` → `.env`（可选：联网搜索、和风天气、舞萌 DX 查分器等密钥）
   - `aiconfig/example.ai.json` → `aiconfig/<模型名>.ai.json`（AI 模型配置）
   - `aiconfig/embedding.json.example` → `aiconfig/embedding.json`（启用长期记忆时必填）

2. 同步依赖并启动：

```bash
uv sync --frozen --no-dev
uv run --frozen --no-dev python main.py
```

如需使用 Docker Compose，可直接在配置完成后执行 `docker compose up -d --build`。更新依赖时先修改 `pyproject.toml`，再执行 `uv lock` 并提交锁文件。

### 文档导航

- [原生 Python 部署教程](DEPLOYMENT.md)
- [JianerAI 插件说明](plugins/JianerAI/README.md)
- [Jianer Memory 长期记忆说明](plugins/JianerAI/memorix/README.md)
- [MaimaiDX 舞萌插件说明](plugins/MaimaiDX/README.md)
- [新式插件开发说明](Variables.md)
- [更新日志](CHANGELOG.md)

## 问题反馈及建议

反馈 Bug 或提交功能建议请前往 [**Issues**](https://github.com/SRInternet-Studio/Jianer_QQ_bot/issues/new)，也可发邮件至 `admin@sr-studio.cn`。

反馈问题时请尽量附上**截图以及协议端（如 NapCat / Milky）和简儿终端日志**，方便排查。

## 支持我们

- [爱发电](https://afdian.com/a/srinternet)

## 许可证与鸣谢

本项目整体以 [**AGPL-3.0**](LICENSE) 开源。以下核心模块与移植组件保留各自上游归属与说明：

- 框架内核 JianerCore 衍生自 [@HarcicYang](https://github.com/HarcicYang) 的 [HypeR_Bot](https://github.com/HarcicYang/HypeR_Bot)
- 长期记忆内核改编自 [A_Memorix](https://github.com/A-Dawn/A_memorix)（详见 [`plugins/JianerAI/memorix/NOTICE.md`](plugins/JianerAI/memorix/NOTICE.md)）
- 舞萌 DX 插件移植自 [nonebot-plugin-maimaidx](https://github.com/Yuri-YuzuChaN/nonebot-plugin-maimaidx)（详见 [`plugins/MaimaiDX/LICENSE.upstream`](plugins/MaimaiDX/LICENSE.upstream)）
- Wordle 词库与规则改编自 [nonebot-plugin-wordle](https://github.com/noneplugin/nonebot-plugin-wordle)（详见 [`plugins/Wordle/NOTICE.md`](plugins/Wordle/NOTICE.md)）

<div align="center">
<br/>
<img src="https://github.com/user-attachments/assets/5dfe6517-b6d3-4fc3-ab9f-40132ee8316e" alt="思锐工作室" height="200" width="200"/>
<h2>Made by 思锐工作室</h2>
</div>
