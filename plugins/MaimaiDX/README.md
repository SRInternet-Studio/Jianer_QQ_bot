# MaimaiDX for JianerCore

[`nonebot-plugin-maimaidx`](https://github.com/Yuri-YuzuChaN/nonebot-plugin-maimaidx) 的 JianerCore 移植版，基于上游 `v3.1.4`（`7867b359d90f0ada0ddb4410d714c17bd7205387`）。上游 MIT 许可证保存在 [`LICENSE.upstream`](LICENSE.upstream)，生成图片中的原作者署名不得移除。

## 运行要求

- Python 3.11 / 3.12，依赖已包含在根目录的 `pyproject.toml` 和 `uv.lock` 中（通过 `uv sync --frozen --no-dev` 安装）。
- OneBot 11 或 Milky 协议（支持群聊与私聊）。
- Playwright Chromium：首次启动默认会在后台自动安装；Linux 若缺少系统依赖，需手动运行：
  ```bash
  uv run python -m playwright install --with-deps chromium
  ```

## 静态资源

默认会自动下载并合并 `Resource CN1.55.7z` 和 `Resource CN1.56 UPDATE.7z`，解压到 `MAIMAIDX_PATH`（默认 `data/maimaidx/static`）。下载期间文字查询可正常使用，出图功能会提示资源准备中。

如需离线部署或自定义源，可在 `.env` 中配置 `MAIMAIDX_RESOURCE_ARCHIVE`（本地 7z 路径）或 `MAIMAIDX_RESOURCE_URL` / `MAIMAIDX_RESOURCE_UPDATE_URL`。

## 配置项

在仓库根目录 `.env` 中配置（完整注释见 [`.env.example`](../../.env.example)）：

```dotenv
MAIMAIDX_PATH=data/maimaidx/static
MAIMAIDX_STATE_PATH=data/maimaidx/private
MAIMAIDX_AUTO_DOWNLOAD=true
MAIMAIDX_AUTO_INSTALL_CHROMIUM=true
MAIMAIDX_ALIAS_PUSH=true
MAIMAIDX_ALIAS_PROXY=false
SAVE_IN_MEMORY=true
ASSETS_ONLINE=true

DIVINGFISH_CLIENT_ID=
DIVINGFISH_CLIENT_SECRET=
DIVINGFISH_SCOPE=prober.profile.read
DIVINGFISH_AUTH_URL=https://auth.diving-fish.com
DIVINGFISH_PROBER_PROXY=false

LXNS_DEV_TOKEN=
LX_CLIENT_ID=
LX_CLIENT_SECRET=
REDIRECT_URI=urn:ietf:wg:oauth:2.0:oob
LXNS_BIND_PRIVATE_ONLY=true
```

- **水鱼查分器**：使用设备授权 + 确认码流程，Bot 不持久化用户令牌。
- **落雪查分器**：支持 OAuth 授权码或完整回调链接；令牌存放在 `MAIMAIDX_STATE_PATH`（Windows 下经 DPAPI 加密，Linux 下限制文件权限）。

## 常用功能

- **成绩**：`b50`、`ap50`、`info` / `minfo`、`ginfo`、`分数线`、排名
- **绑定与设置**：`lxbind`、`dfbind`、`数据源`、`主题`
- **曲目**：查歌、`id`、今日舞萌、随机曲目、推分建议
- **别名**：查询、添加、申请、投票、SSE 推送开关
- **猜歌**：猜歌、猜曲绘、重置及群开关
- **表格**：定数表、完成表、进度表、等级进度、分数列表
- **管理**：更新曲目数据、定数表、完成表

> 群聊中 `@机器人` 的消息由 JianerAI 接管，本插件不响应；但 `b50 @群友` 这类查询他人的指令不受影响。

## JianerAI 工具集成

JianerAI 为可选依赖。检测到 `jianerbot-plugin-jianer-ai` 时会自动注册以下只读工具（未启用 JianerAI 时普通命令不受影响）：

- `maimaidx_b50`
- `maimaidx_song_search`
- `maimaidx_song_info`
- `maimaidx_player_song_score`
- `maimaidx_rating_ranking`

出图工具仅在 OneBot / Milky 且适配器支持 `SEND_IMAGE` 时提供；查询他人 B50 仅走水鱼公开接口，不会读取目标用户的落雪 OAuth 凭据。

## 运行测试

```bash
uv run pytest tests/test_maimaidx_*.py -q
```
