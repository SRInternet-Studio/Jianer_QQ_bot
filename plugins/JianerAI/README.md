# JianerAI

简儿的 AI 对话与 Agent 插件（`jianerbot-plugin-jianer-ai`），基于 JianerCore 目录插件机制，入口为 `setup.py`，依赖内置 `jianerbot-plugin-alconna`。

核心功能包括：多模型对话与工具调用（Function Calling）、多会话持久上下文、消息缓冲合并（Collector）、长期记忆、内容审核、TTS 语音、回复后缀，以及联网搜索、以图搜文、和风天气、GitHub 查询、信息卡制图、受控浏览器、Sub-Agent、Skills 与 MCP 扩展。

## 目录

- [触发规则](#触发规则)
- [常用命令](#常用命令)
- [模型配置](#模型配置)
- [主要配置项](#主要配置项)
- [内容审核](#内容审核)
- [内置工具](#内置工具)
- [长期记忆与控制台](#长期记忆与控制台)
- [扩展：Skills / MCP / 插件工具](#扩展skills--mcp--插件工具)

## 触发规则

- **群聊**：按白名单生效。没有配置白名单的群不会缓存消息。白名单成员发言会进入 Collector 缓冲合并；`@机器人` 会跳过等待立即响应；非白名单成员的消息仅作为上下文背景记录，不触发回复。
- **私聊**：自动响应。Bot 主人立即处理，其他用户经过 Collector 缓冲。
- **群通知**：默认进入缓冲，戳一戳或 Bot 消息被撤回时立即触发。
- **命令前缀**：带 `reminder` 前缀（默认 `~`）的消息走命令解析，不进入 AI 对话。
- **黑名单**：`config.black_list` 仅限制 JianerAI，不影响其他插件。
- **飞书**：支持私聊和群内 `@` 提及，不支持 QQ 风格的合并转发。

## 常用命令

| 命令 | 说明 | 兼容旧别名 |
| --- | --- | --- |
| `~模型菜单` / `~切换模型 [代码]` | 查看或切换当前对话模型 | `~ai管理菜单`、`~切换AI` |
| `~人设` / `~切换人设 [名称]` | 查看或切换全局人设 | `~角色扮演`、`~切换角色` |
| `~添加人设 [名称] [简介] : [原文]` | 新增全局人设 | — |
| `~删除人设 [名称]` / `~重载人设 [名称]` | 删除或重载人设（`~人设 迁移` 可导入旧模板） | — |
| `~简儿记忆 [帮助\|状态\|开启\|关闭\|间隔\|立即生成\|列表\|删除\|清空\|恢复]` | 管理长期记忆 | — |
| `~设置全局后缀` / `~删除全局后缀` | 管理所有会话的 AI 回复后缀 | — |
| `~设置特定后缀` / `~删除特定后缀` | 管理当前会话的 AI 回复后缀 | — |
| `~TTS [开启\|关闭\|状态]` | 语音回复开关（群聊默认开，私聊默认关） | — |
| `~Agent [开启\|关闭\|状态\|工具\|子代理]` | 管理当前群白名单、工具开关和 Sub-Agent | — |
| `~清空上下文` | 清空当前会话的 Main Context | `~注销`、`~重置上下文` |
| `~agent.<on\|off\|status\|stop\|profile\|context\|func\|model>` | HypeR 风格快捷命令（如 `~agent.context.summary`、`~agent.stop`） | — |

> 回复后缀仅作用于 AI 回复（`SuffixStore.apply_ai_reply()`），不影响宿主的 ping、群发、休眠等系统消息。

## 模型配置

模型配置文件放在 `aiconfig/*.ai.json`（参考 [`aiconfig/example.ai.json`](../../aiconfig/example.ai.json)，**不要提交包含真实密钥的文件**）：

```json
{
  "FriendlyName": "Gemini",
  "Model": "gemini-3.8-flash",
  "ResponseType": "Google GenerateContent",
  "ApiKey": "your-api-key",
  "BaseUrl": "https://generativelanguage.googleapis.com",
  "Temperature": 0.5,
  "MaxTokens": 2000,
  "ToolsEnabled": "auto"
}
```

### 支持的协议（`ResponseType`）

> Anthropic 协议已不再支持。

| `ResponseType` | 对应接口 | 附件支持 |
| --- | --- | --- |
| `OpenAI Chat Completions` | OpenAI `chat.completions` | 图片（自动转为静态 PNG/JPEG）；支持音频的模型可读 MP3/WAV（其余格式自动转 WAV）；不支持视频 |
| `OpenAI Responses` | OpenAI `responses`（固定 `store: false`，上下文由本地维护） | 图片；语音经转写接口处理（默认 `gpt-4o-mini-transcribe`，可用 `TranscriptionModel` 覆盖）；视频最多抽 8 帧并转写音轨 |
| `Google GenerateContent` | `google-genai` SDK | 原生支持图片、语音和视频 |

几点使用注意：

- **`ToolsEnabled`**：可选 `true`、`false` 或 `"auto"`。网关明确拒绝 `tools` 参数时会自动降级为普通对话；也兼容返回 DSML 文本工具调用的 DeepSeek 中转网关。
- **`SystemPromptMode`**（仅 `OpenAI Chat Completions`）：默认 `auto`（官方 OpenAI/DeepSeek 走 `system` role，自定义中转走 `user` 前缀防丢人设）；可强制设为 `"system"` 或 `"user"`。
- **Gemini 思考预算**：Gemini 3 在 Agent 工具回合下默认 `ThinkingLevel: "medium"`，避免高思考耗尽较小的 `MaxTokens`；可显式配置 `minimal` / `low` / `medium` / `high`。
- **图片与音视频预处理**：OpenAI 系列发图前会用 Pillow 处理（动图取首帧、最长边不超过 2048px、单张 ≤ 2 MiB），避免中转站 400 或超时。音视频依赖系统 `ffmpeg` / `ffprobe`（单视频上限 20 MiB、5 分钟）。
- **历史截断**：普通对话支持 `max_history_messages` 与 `max_history_chars`（默认 24000，`0` 不限）；HypeR Agent 模式会自动按模型上下文窗口计算压缩预算，未知模型按 32768 token 保守估算。

### 全局人设

全局人设存储在 `data/jianer_ai/profiles.json`，由 `config.others.agent_profile` 指定当前生效项：

```json
{
  "XingYu": {
    "prompt": "原始人设模板全文",
    "inject_master": true
  }
}
```

模板中除了 `{self.bot_name}`、`{self.bot_name_en}`、`{self.event_user}`、`{self.event_user_id}` 外，还支持两个按当前环境动态生成的变量：

- `{agent_tools}`：当前轮次可用的工具名列表（无工具时为“无”）。
- `{agent_tools_info}`：当前可用工具的简要目录。

## 主要配置项

在根目录 `config.json` 的 `others` 字段中配置（完整示例见 [`config.example.json`](../../config.example.json)）：

### 基础与对话

- `jianer_ai_db_path`：SQLite 数据库路径，默认 `jianer_ai.db`。
- `default_mode` / `ai_default_model`：默认对话模型代码（示例配置为 `grok`）。
- `agent_api_profile`：全局 Agent 模型代码，留空时回退 `default_mode`。
- `agent_profile`：当前全局人设名。
- `max_message_length` / `ai_reply_chunk_chars`：单次回复最大分段数与单段目标字符数。
- `TTS`：语音音色、语速、音量与音高配置。

### Agent 与 Collector

- `agent_white`：群白名单，键格式为 `protocol:self_id:group_id`，值为用户 ID 列表。
- `agent_max_concurrency`：全局模型并发上限，`0` 为不限。
- `agent_heartbeat`：是否开启 System Context 定期维护，默认 `false`。
- `agent_collector_max_buffer` / `agent_collector_keep_after_compress` / `agent_collector_max_summary_chars`：Collector 缓冲参数，默认 `80` / `60` / `8000`。
- `agent_core_idle_hours`：空闲会话上下文内存回收时长，默认 `12` 小时（状态落盘在 `data/jianer_ai/agent/contexts/`，按需恢复）。
- `agent_stop_perm` / `agent_stop_open_after`：`~agent.stop` 权限及向普通成员开放的等待时间。

### 工具开关与白名单

- `agent_allowed_tools`：允许暴露给模型的工具白名单（数组或逗号分隔字符串）。未配置时开放全部默认允许的内置工具；设为空数组则不暴露工具。**开启白名单后，需显式把要用的工具名（如 `web_search`、`create_my_memory`、`render_information_card`、`bash` 等）加进去。**
- `agent_func_disabled`：运行期工具禁用表，由 `~Agent 工具` 命令维护。
- `agent_platform_api_enabled`：是否启用平台 API 工具（默认 `true`）；`agent_platform_api_cross_conversation_admin_only` 控制跨会话发消息是否仅限管理员（默认 `true`）。
- `agent_subagent_enabled`：是否启用持久 Sub-Agent（最多 3 个，数据保存在 `data/jianer_ai/agent/subagents/`，默认 `true`）。
- `agent_browser_enabled`：是否启用浏览器工具 `web_browser`（默认 `true`）。相关项：`agent_browser_headless`（默认 `true`）、`agent_browser_profile_dir`（默认 `data/jianer_browser/profile`）、`agent_browser_audit_path`（默认 `data/jianer_browser/audit.jsonl`）、`agent_browser_max_pages`（默认/上限 `16`）、`agent_browser_idle_seconds`（默认 `900`）。
- `agent_bash_enabled`：是否注册管理员专用 `bash` 工具（默认 `true`）。相关项：`agent_bash_approval_timeout_seconds`（默认 `120`，范围 5–600）、`agent_bash_command_timeout_seconds`（默认 `60`，范围 1–300）。
- `agent_skills_enabled` / `agent_skills_dirs` / `agent_skills_max_file_bytes`：Agent Skills 开关、扫描目录（默认 `.agents/skills`）和单文件字节上限（默认 `65536`）。
- `agent_mcp_enabled` / `agent_mcp_servers`：MCP 开关（默认 `false`）及服务配置。

### 记忆相关

- `memory_backend`：默认 `long_memory`（使用 `memorix` 内核）。
- `memory_mode`：后台记忆提炼与回复后审查使用的模型代码。
- `memory_episode_segmentation_model`：Episode 分段模型，默认 `auto`；若自动选中的模型不可用，可改为具体模型代码。
- `memory_enabled_default` / `memory_interval_seconds_default` / `memory_scheduler_tick_seconds` / `memory_min_new_rows_to_generate` / `memory_topk`：记忆生成与召回参数。
- `memory_cleanup_keep_days`：原始聊天记录保留天数，默认 `90` 天（最少 1 天），不影响已提炼的长期记忆与 Episode。
- `memory_review_external_context_enabled`：是否把近期聊天（最多 50 条 / 8000 字）发给 `memory_mode` 做回复后记忆审查，默认开启。
- `memory_auto_inject`（默认开启）及 `memory_auto_inject_max_chars`（默认 `16000`）、`memory_auto_inject_recent_chat`、`memory_auto_inject_episodes`、`memory_auto_inject_group`、`memory_auto_inject_subagents`：控制每轮自动注入上下文的记忆范围。

## 内容审核

可选的旁路安全审核机制，默认关闭，在 `config.others` 中开启：

- `content_moderation_enabled`：请求前置审核（在调用主模型和工具之前运行）。
- `content_moderation_ai_reply_enabled`（兼容旧名 `content_moderation_reply_enabled`）：AI 回复发出前二次审核。
- `content_moderation_model`：独立指定审核所用的 `aiconfig` 模型代码（建议配 `OpenAI Chat Completions`、`Temperature: 0`、`ToolsEnabled: false`），不随用户切模型变化。
- `content_moderation_timeout_seconds`：单次审核超时，默认 `30` 秒（范围 1–120）。

审核按 **fail closed** 策略运行：超时、接口报错、附件协议不支持或判定违规时都会拦截本轮，并由审核模型按当前人设生成简短拒绝回复（不套用用户后缀，不写入短期历史和记忆，已记录的聊天原文替换为 `[内容已由安全审核隐藏]`）。通过审核后，发给主模型的请求保持原样。

## 内置工具

除了时间、安全算术、发言人与会话信息、当前会话聊天检索（`read_recent_chat`、`search_current_chat`）和长期记忆读写（`list_my_memories`、`create_my_memory`、`update_my_memory`）外，还内置以下工具：

### 网页搜索（`web_search`）与以图搜文（`reverse_image_search`）

在 `.env` 或系统环境变量中配置（详见 [`.env.example`](../../.env.example)）：

- **`WEB_SEARCH_PROVIDER`**：
  - `ddgs`（默认）：使用 `ddgs` 聚合搜索，默认引擎 `DDGS_BACKEND=bing`（`ddgs` 9.16+ 无内置 Bing 时自动改用直连 Bing 客户端），也支持 `zhipu`、`bocha`、`bing_cn` 等。失败时按 `WEB_SEARCH_FALLBACK_BACKENDS`（默认 `zhipu,bocha,bing_cn`）依次回退，未配 Key 的付费后端自动跳过。
  - `deepseek`：走 DeepSeek 官方搜索接口（需 `DEEPSEEK_API_KEY`），失败不回退。
  - `anysearch`：走 AnySearch API（`ANYSEARCH_API_KEY` 可选，留空走匿名额度，支持 `ANYSEARCH_ZONE`、`ANYSEARCH_LANGUAGE`、`ANYSEARCH_TAG`、`ANYSEARCH_PARAMS`）。
- **`reverse_image_search`**：依次尝试 Bing Visual Search（需 `BING_VISUAL_SEARCH_KEY`）、Yandex、Google Lens 和 SauceNAO（可选 `SAUCENAO_API_KEY`）。

### GitHub 仓库读取（`github_repository`）

只读访问 GitHub.com REST API，支持查看仓库概况、目录、文本文件、Commit、PR 和 Issue。公开仓库可匿名读取；设置 `GITHUB_TOKEN` 可提升额度、访问授权私有仓库并启用仓库内代码搜索。

### 通用信息卡制图（`render_information_card`）

适配器支持 `SEND_IMAGE` 时可用，支持 `render_html`（禁用 JS 与外网请求的安全 HTML/SVG 渲染）和 `render_weather`（固定和风天气卡片模板）。生成 PNG 直接发送到会话后自动清理临时文件。Linux 环境需安装中文字体（如 Noto CJK，Dockerfile 已内置）。

### 和风天气（11 个只读工具）

配置 `.env` 中的四项后自动注册，未配置或私钥无效时自动跳过：

```dotenv
QWEATHER_API_HOST=your-api-host.qweatherapi.com
QWEATHER_PROJECT_ID=your-project-id
QWEATHER_CREDENTIAL_ID=your-credential-id
QWEATHER_PRIVATE_KEY_PATH=secrets/qweather-ed25519-private.pem
```

私钥需为 PKCS#8 PEM 格式的 Ed25519 私钥（不要提交到仓库）。包含工具：`qweather_geo`、`qweather_weather`、`qweather_minutely`、`qweather_warning`、`qweather_indices`、`qweather_air_quality`、`qweather_time_machine`、`qweather_tropical_cyclone`、`qweather_ocean`、`qweather_solar_radiation`、`qweather_astronomy`。

### 平台 API 工具

开启 `agent_platform_api_enabled` 后，按当前协议静态注册对应工具（不开放任意 action 透传）：

- 通用发送：`send_group_msg`、`send_private_msg`、`collected_send`、`send_message`、`platform_command`。
- 协议专用：OneBot V11（38 个 `onebot_*`）、Milky 1.3（65 个 `milky_*`）、飞书（9 个 `lark_*`）。
- 权限：读写类平台 API 均要求群管理员或机器人管理员权限，Sub-Agent 默认不继承。

### 浏览器工具（`web_browser`）

基于 Playwright Chromium，支持打开、页面快照、点击、输入、按键、滚动、等待等操作。首次使用前需安装浏览器：

```bash
uv run python -m playwright install chromium
```

> **安全提示**：`web_browser` 属于高权限工具（`ToolRisk.PRIVILEGED`），默认启用且不做二次确认；所有用户共享同一份持久化 Chromium Profile（Cookie 和登录态会跨用户共享），且不拦截内网 / `localhost` / `file://` 地址。请勿在群聊发送密码，不需要时请将 `agent_browser_enabled` 设为 `false`。

### 管理员 Shell 工具（`bash`）

仅对机器人管理员开放，**每次执行都必须人工显式批准**：模型调用时会把完整命令和工作目录发送到当前会话，只有同一会话的原发言人发送 `~批准Shell <请求ID>`（前缀随 `reminder` 变化）才会执行；`~拒绝Shell <请求ID>`、超时或插话都会取消。普通聊天中的“同意”不会触发授权。

## 长期记忆与控制台

默认 `memory_backend` 为 `long_memory`，由 `plugins/JianerAI/memorix/` 提供（基于 SQLite + FAISS + FTS5/BM25 + 图关系检索），详见 [`memorix/README.md`](memorix/README.md)。

- **身份归一**：OneBot / Milky 的 QQ 号自动归一为 `qq:<id>`；飞书绑定由宿主 JSON 通过 outbox 幂等同步。
- **Embedding 配置**：独立于聊天模型，放在 `aiconfig/embedding.json`（参考 [`aiconfig/embedding.json.example`](../../aiconfig/embedding.json.example)）。Embedding 不可用时会直接报错，不会静默降级。
- **Web 控制台**（可选）：在 `config.others` 中设置 `jianer_ai_memory_console_enabled: true`，默认监听 `0.0.0.0:8787`。每次启动会生成随机临时 Token 并打印到终端（不落盘、重启失效），所有 API 请求需带 `X-Memory-Token`。前端源码在 `plugins/JianerAI/memorix_console/frontend/`（Vue 3），构建产物输出到 `memorix_console/static/`。
- **旧库迁移**：
  - 旧动态表数据库迁往 memorix：
    ```bash
    uv run python -m plugins.JianerAI.memorix.scripts.migrate_jianer_memory \
      jianer_memory.db --target-db jianer_ai.db --data-dir data/jianer_ai_memorix --dry-run
    ```
    确认表和计数无误后去掉 `--dry-run` 执行。
  - v4 SQLite 升级到 v5：不会在启动时静默迁移，需显式调用 `JianerMemoryStore(..., initialize=False).migrate_to_v5()`（会自动备份并校验）。

长期记忆内核改编自开源项目 A_Memorix，来源与 AGPL-3.0 许可说明见 [`memorix/NOTICE.md`](memorix/NOTICE.md)。

## 扩展：Skills / MCP / 插件工具

### Agent Skills

按 `<技能目录>/<skill-name>/SKILL.md` 组织，文件头用 YAML frontmatter 声明 `name`（需与目录名一致）和 `description`。默认扫描 `.agents/skills/`：

```text
.agents/skills/
  code-review/
    SKILL.md
    references/checklist.md
```

模型平时只能看到技能名和简介，需要时通过 `load_agent_skill` / `read_agent_skill_resource` 读取内容（路径限制在技能目录内，不执行代码，也不会绕过工具权限）。

### MCP Server

将 `agent_mcp_enabled` 设为 `true`，在 `agent_mcp_servers` 中配置 `stdio` 或 `streamable_http` 服务：

```json
"agent_mcp_enabled": true,
"agent_mcp_servers": {
  "docs": {
    "transport": "stdio",
    "command": "uvx",
    "args": ["--from", "example-mcp-server", "example-mcp-server"]
  },
  "internal_api": {
    "transport": "streamable_http",
    "url": "https://mcp.example.invalid/mcp",
    "headers": {"Authorization": "Bearer ..."}
  }
}
```

接入后的工具统一加上 `mcp_<server>_` 前缀并归 `ToolRegistry` 管理。MCP 工具默认只读；有副作用的工具需在对应 server 配置的 `mutating_tools` 中声明，并加入 `agent_allowed_tools`。只应连接可信的 MCP 服务。

### 其他 JianerCore 插件接入工具

其他插件只要导出 `provide_agent_tools(context)` 或 `create_agent_tool_provider(context)`，返回 `ToolSpec` 列表或实现了 `provide_tools(context)` 的对象即可自动注册（工具名会自动加上 `plugin_<插件ID>_` 前缀），也可以在声明 `requires={"jianerbot-plugin-jianer-ai"}` 后通过 `register_tool()` / `register_tool_plugin()` 手动注册：

```python
from plugins.JianerAI.tools import ToolRisk, ToolSpec


def provide_agent_tools(context):
    async def handle(tool_context, arguments):
        return await plugin_service.lookup(arguments["query"])

    return (
        ToolSpec(
            name="lookup",
            description="查询此插件提供的数据。",
            input_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
            handler=handle,
            risk=ToolRisk.READ_ONLY,
        ),
    )
```
