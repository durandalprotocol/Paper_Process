# Execute Report v2

## 1. 本轮输入需求 / PRD
- 任务：`pluginpreprocess-prd-alignment`
- 主计划输入：`docs/runs/2026-04-09-pluginpreprocess-prd-alignment/diagnosis-report-v1.md`
- 直接约束：runtime `prd_paths` 中的 architect-addition PRD，重点包括 `PluginPreprocess-asset-normalization.md` 与 `PSQL-Schema-Registry.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源
- 目标：修复 `pluginpreprocess-job-unique-constraint-missing`
- audit 输入：`docs/runs/2026-04-09-pluginpreprocess-prd-alignment/audit-report-v1.md`
- diagnosis 输入：`docs/runs/2026-04-09-pluginpreprocess-prd-alignment/diagnosis-report-v1.md`
- 按 diagnosis `fix_order` 执行：补 DB 唯一性、对齐 schema registry / 本地 metadata、改 repository upsert 冲突目标、把测试升级为 DB-contract proof

## 3. 本轮实际修改的代码范围
- `migrations/0009_g10_plugin_preprocess_job_idempotence.sql`
  - 新增迁移：先按 `(run_id, paper_id)` 清理旧重复 job，再加 `UNIQUE(run_id, paper_id)`
- `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - 把 `plugin_preprocess_jobs_asset_normalization` 注册表约束改成 `UNIQUE(run_id, paper_id)`
- `server/infrastructure/db/repositories/upstream_authority.py`
  - Postgres upsert 改为直接 `ON CONFLICT (run_id, paper_id)`，删除预读旧 `preprocess_job_id` 的补丁路径
  - in-memory repository 也改成按 business key 覆盖
- `server/domain/models/upstream.py`
  - 为 preprocess job record 显式补 `business_key`
- `server/infrastructure/db/models/upstream_authority.py`
  - 本地 schema metadata 显式登记各表 `unique_keys`，其中 job 表包含 `(run_id, paper_id)`
- `server/orchestrator/entrypoint.py`
  - `schema-plan` 输出 `unique_keys`，便于直接核查本地 schema metadata
- `tests/test_upstream_prd_alignment.py`
  - 把 job 覆盖测试改成 business-key 语义
  - 新增 migration / registry / repository contract 联动断言
  - 新增本地 schema metadata 唯一键断言

## 4. 本轮实际运行的真实命令
- `python -m unittest tests.test_upstream_prd_alignment`
  - 结果：`Ran 10 tests in 0.014s`，`OK`
- `python -m server.orchestrator.entrypoint schema-plan`
  - 结果：输出 8 张 upstream authority 表的 schema metadata；`plugin_preprocess_jobs_asset_normalization.unique_keys` 含 `['run_id', 'paper_id']`

## 5. 本轮验证结果
- 迁移层现在明确提供 `plugin_preprocess_jobs_asset_normalization(run_id, paper_id)` 的 DB 唯一边界，并包含重复清理步骤。
- schema registry 与本地 schema metadata 现在都把 job 表的正式 business key 登记为 `(run_id, paper_id)`。
- Postgres repository 不再依赖先查旧 PK 再覆盖，已直接对正式 business key upsert。
- 回归测试从“内存覆盖行为”升级成“迁移 + registry + repository + metadata”一致性证明。

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`f6e73ab`
- 回退点：回退到该提交可撤销本轮 DB-first idempotence 修复，不会混入无关 `.cache/` 脏文件。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因：`plugin_preprocess_jobs_asset_normalization` 缺少 PRD 要求的 DB 级 `(run_id, paper_id)` 唯一边界，导致 repository 只能用预读覆盖模拟幂等。
- 本轮修复后，预期消除：
  - 同一 run/paper 出现多条正式 preprocess job 行的 authority 歧义
  - repository 先查再写带来的 DB-first 语义漂移
  - schema registry / 本地 metadata / repository / tests 对同一 business key 的不一致

## 8. 本轮仍未解决的问题、风险或主动承认的缺口
- 本轮没有在真实 Postgres 实例上执行迁移或并发写入复现；当前证据来自 migration DDL、repository 代码路径、schema-plan 输出和真实单元回归。
- `migrations/0004_g5_architect_addition_upstream.sql` 仍保留初始建表形态；正式唯一性由新的 follow-up migration `0009` 补齐。
