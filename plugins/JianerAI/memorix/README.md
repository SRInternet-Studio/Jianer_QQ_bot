# Jianer Memory (`plugins/JianerAI/memorix`)

JianerAI 的长期记忆内核，基于 SQLite（元数据、证据、Episode、FTS5/BM25）、FAISS（向量索引）和图谱关系实现双路召回，默认数据目录为 `data/jianer_ai_memorix/`。

本目录代码改编自开源项目 [A_Memorix](https://github.com/A-Dawn/A_memorix)（AGPL-3.0），同时保留了部分面向旧安装与 MaiBot 数据迁移的兼容键名（如 `a_memorix`）。来源与许可说明见 [`NOTICE.md`](NOTICE.md) 和 [`LICENSE`](LICENSE)。

## 相关文档

- [集成边界说明](JIANER_INTEGRATION.md)
- [快速入门](QUICK_START.md)
- [配置参数详解](CONFIG_REFERENCE.md)
- [导入指南](IMPORT_GUIDE.md)
- [记忆包格式](docs/memory_bundle_format.md)
- [修改约定](MODIFICATION_POLICY.md)
- [更新日志](CHANGELOG.md)

## 在 Jianer 中的使用方式

在简儿主项目中，不需要单独安装 `requirements.txt`，直接用根目录的 `uv` 环境即可：

```bash
uv sync --frozen --no-dev
```

### 1. 配置 Embedding

复制 `aiconfig/embedding.json.example` 为 `aiconfig/embedding.json` 并填入 OpenAI 兼容或 Gemini Embedding 接口信息。默认开启 `memory_backend: "long_memory"` 时，Embedding 必须可用，连接失败会直接报错。

### 2. 主配置项（`config.json -> others`）

```json
{
  "memory_backend": "long_memory",
  "memorix_data_dir": "data/jianer_ai_memorix",
  "embedding_config_path": "aiconfig/embedding.json",
  "jianer_ai_memory_console_enabled": false,
  "jianer_ai_memory_console_host": "0.0.0.0",
  "jianer_ai_memory_console_port": 8787
}
```

### 3. 可选 Web 控制台

将 `jianer_ai_memory_console_enabled` 改为 `true` 后，启动机器人会在控制台打印一次性的临时访问 Token（不会落盘，重启即失效），访问 `http://<host>:8787` 并输入 Token 即可查看内核状态、语义检索、图谱、画像、Episode、回收站和维护任务。

控制台前端源码位于 `plugins/JianerAI/memorix_console/frontend/`（Vue 3），构建产物输出到 `plugins/JianerAI/memorix_console/static/`。

## 内核能力与 SDK 接口

主入口为 `host_service.py` 与 `core/runtime/sdk_memory_kernel.py`（当前元数据 schema 为 `v26`）。

### 基础工具

| Tool | 说明 | 关键参数 |
| --- | --- | --- |
| `search_memory` | 双路检索（仅支持 `search` / `time` / `hybrid` / `episode` / `aggregate`） | `query`、`mode`、`limit`、`chat_id`、`person_id`、`time_start`、`time_end` |
| `ingest_summary` | 写入聊天摘要 | `external_id`、`chat_id`、`text` |
| `ingest_text` | 写入普通文本 | `external_id`、`source_type`、`text` |
| `get_person_profile` | 获取人物画像 | `person_id`、`chat_id`、`limit` |
| `maintain_memory` | 维护关系状态 | `action`（`reinforce`/`protect`/`restore`/`freeze`/`recycle_bin`） |
| `memory_stats` | 查看统计信息 | 无 |

> `search_memory` 已移除旧的 `semantic` 模式；`time` 和 `hybrid` 模式必须传 `time_start` 或 `time_end`，否则直接返回参数错误。

### 管理工具

| Tool | 常用 `action` |
| --- | --- |
| `memory_graph_admin` | `get_graph`、`create_node`、`delete_node`、`rename_node`、`create_edge`、`delete_edge`、`update_edge_weight` |
| `memory_source_admin` | `list`、`delete`、`batch_delete` |
| `memory_episode_admin` | `query`、`list`、`get`、`status`、`rebuild`、`process_sources` |
| `memory_profile_admin` | `query`、`list`、`set_override`、`delete_override` |
| `memory_runtime_admin` | `save`、`get_config`、`self_check`、`refresh_self_check`、`set_auto_save` |
| `memory_import_admin` | `settings`、`get_guide`、`create_upload`、`create_paste`、`create_raw_scan`、`create_lpmm_openie`、`create_lpmm_convert`、`create_temporal_backfill`、`create_legacy_migration`、`list`、`get`、`chunks`、`cancel`、`retry_failed` |
| `memory_tuning_admin` | `settings`、`get_profile`、`apply_profile`、`rollback_profile`、`export_profile`、`create_task`、`list_tasks`、`get_task`、`get_rounds`、`cancel`、`apply_best`、`get_report` |
| `memory_v5_admin` | `status`、`recycle_bin`、`restore`、`reinforce`、`weaken`、`remember_forever`、`forget` |
| `memory_delete_admin` | `preview`、`execute`、`restore`、`get_operation`、`list_operations`、`purge` |

## 常用维护脚本

脚本位于 `plugins/JianerAI/memorix/scripts/`，在仓库根目录用 `uv run python` 执行：

| 脚本 | 用途 |
| --- | --- |
| `migrate_jianer_memory.py` | 迁移旧版简儿动态表记忆数据库（建议先加 `--dry-run` 预检） |
| `runtime_self_check.py` | 检查 Embedding 与存储运行时状态（支持 `--json`） |
| `process_knowledge.py` | 批量导入原始文本 |
| `import_lpmm_json.py` / `convert_lpmm.py` | 导入或转换 LPMM / OpenIE 数据 |
| `migrate_chat_history.py` / `migrate_legacy_memory.py` / `migrate_person_memory_points.py` | 迁移旧版 / MaiBot 历史数据 |
| `backfill_temporal_metadata.py` / `backfill_relation_vectors.py` | 回填时间元数据或关系向量 |
| `audit_vector_consistency.py` | 检查向量与元数据一致性 |
| `rebuild_episodes.py` | 按来源重建 Episode |
| `release_vnext_migrate.py` | 升级预检与迁移校验 |

## 常见问题

- **环境中的 SQLite 不支持 FTS5**：可在对应配置中关闭稀疏检索（`[retrieval.sparse]` `enabled = false`）。
- **向量维度不一致**：修改 Embedding 模型导致维度变化时，先运行 `uv run python plugins/JianerAI/memorix/scripts/runtime_self_check.py --json` 确认，再重建向量或恢复原维度配置。

## 许可证

本目录遵循 **AGPL-3.0**（见 [`LICENSE`](LICENSE)），上游归属与兼容命名声明见 [`NOTICE.md`](NOTICE.md)。
