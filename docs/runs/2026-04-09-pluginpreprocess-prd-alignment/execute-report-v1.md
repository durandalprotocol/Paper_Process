# Execute Report v1

## 1. 本轮输入需求 / PRD
- 任务：`pluginpreprocess-prd-alignment`
- 目标：把 `PluginPreprocess` 实现为 `PaperParse` 前的正式 asset-normalization 边界。
- 直接约束来源：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperIntake/PaperIntake-content-acquisition.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/PluginPreprocess-asset-normalization.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/PaperParse-mineru-structured-extraction.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源
- 本轮为首轮 execute，未读取到新的 `audit-report` 或 `diagnosis-report`。
- 重点目标：
  - 严格校验 `paper_contents_content_acquisition.pdf_object_key`
  - 仅在正式历史 parse 记录存在且 bundle 完整时才允许 reuse
  - 生成正式的 normalized PDF 与统一 parser input manifest
  - 在正式对象中显式持久化 `reuse / rerun / blocked` 决策

## 3. 本轮实际修改的代码范围
- `server/stages/plugin_preprocess/service.py`
  - 改为先校验 DB 中 `pdf_object_key` 的真实可读性
  - 新增 normalized PDF 复制与 sha256 记录
  - 只有历史 `paper_parses_mineru_structured_extraction` 存在且 authority bundle 完整时才给 `reuse_existing_bundle`
  - 在 manifest 中写入 `inspection_status / reuse_decision / blocking_reason / historical parse inspection`
- `server/infrastructure/storage/paper_assets.py`
  - 新增 plugin-prepared 归一化目录与 normalized PDF 写入 helper
- `server/infrastructure/db/repositories/upstream_authority.py`
  - 新增历史 parse / parse bundle getter
  - 让 `plugin_preprocess_jobs_asset_normalization` 对同一 `(run_id, paper_id)` 覆盖旧记录，避免多次重跑堆积脏 job
- `server/domain/contracts/upstream_repository.py`
  - 补齐 PluginPreprocess 所需的历史 parse 查询契约
- `tests/test_upstream_prd_alignment.py`
  - 补了 3 个回归：历史 bundle 不完整强制 rerun、formal `pdf_object_key` 缺失时 blocked、同一 run/paper job 覆盖更新

## 4. 本轮实际运行的真实命令
- `python -m pytest tests/test_upstream_prd_alignment.py`
  - 结果：失败，环境无 `pytest` 模块
- `python -m unittest tests.test_upstream_prd_alignment`
  - 结果：通过，`Ran 5 tests in 0.007s`

## 5. 本轮验证结果
- `PluginPreprocess` 现在不会再因为 fallback 文件存在就忽略 DB `pdf_object_key` 失效。
- 历史 parse 复用现在依赖正式历史 parse 记录 + bundle 完整性，不再只凭目录存在复用。
- parser 输入现在会先落到 `preprocess/plugin-prepared/normalized/input.pdf`，并把 normalized 路径与 hash 写入正式 manifest。
- `plugin_preprocess_jobs_asset_normalization` 对同一 run/paper 重跑后只保留最新 job 结果。

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`f757775dcf822bf934304de768a3b01367a6e826`
- 回退点：回退到该 commit 可撤销本轮 PluginPreprocess PRD 对齐实现，不影响更早的 upstream authority 改动。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：PluginPreprocess 没把 DB `pdf_object_key` 当正式 authority 校验。
  - 预期消除：`pdf_ready=true` 但 formal 路径失效、parser 吃到错误输入、DB/文件系统状态漂移。
- 根因 2：历史 parse reuse 只看本地 bundle，不看正式历史 parse 记录。
  - 预期消除：bundle 残缺仍被复用、PaperParse 错把不完整 authority 当成可复用完整 parse。
- 根因 3：PluginPreprocess 没产出稳定 normalized asset 边界。
  - 预期消除：PaperParse 直接消费 content 层原始 PDF、preprocess 与 parse 之间缺少正式 handoff。
- 根因 4：预处理 job 重跑会堆积多条记录。
  - 预期消除：同一 run/paper 的 preprocess 决策日志不可判定哪条是当前正式结果。

## 8. 本轮仍未解决的问题、风险或主动承认的缺口
- PostgreSQL migration 仍未把 `plugin_preprocess_jobs_asset_normalization` 提升为 schema 级 `(run_id, paper_id)` 唯一约束；当前先在 repository 层按 run/paper 覆盖，真实并发下仍不如 DB 约束稳。
- 本轮只完成了 PluginPreprocess 边界实现和回归；还未做新的 audit。
