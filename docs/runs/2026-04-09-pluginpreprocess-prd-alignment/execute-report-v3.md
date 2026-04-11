# Execute Report v3

## 1. 本轮输入需求 / PRD
- 任务：`pluginpreprocess-prd-alignment`
- 直接输入：`.opencode/runtime/current-phase.json`
- 主计划输入：`docs/runs/2026-04-09-pluginpreprocess-prd-alignment/diagnosis-report-v2.md`
- 阻断来源：`docs/runs/2026-04-09-pluginpreprocess-prd-alignment/audit-report-v2.md`
- PRD 约束：`PluginPreprocess-asset-normalization.md` 的 `(run_id, paper_id)` 幂等键；`PSQL-Schema-Registry.md` 的 `plugin_preprocess_jobs_asset_normalization UNIQUE(run_id, paper_id)`

## 2. 本轮重点目标与对应的 audit / diagnosis 输入来源
- 关闭阻断：`pluginpreprocess-job-unique-constraint-live-db-unapplied`
- 按 diagnosis v2 `fix_order` 执行：
  1. 走仓库支持的 live migration apply 路径
  2. 回读 `meta.schema_migrations` 的 `0009`
  3. 回读 live unique constraint
  4. 回读 duplicate groups
  5. 重证 `ON CONFLICT (run_id, paper_id)`

## 3. 本轮实际修改的代码范围
- 未改业务代码或 migration SQL。
- 本轮只新增：`docs/runs/2026-04-09-pluginpreprocess-prd-alignment/execute-report-v3.md`
- 运行态指针改到本报告：`.opencode/runtime/current-phase.json`
- 原因：仓库内 migration apply 路径本身可用，live repair 可直接通过正式 apply 路径完成，无需重开已对齐的 architecture 代码。

## 4. 本轮实际运行的真实命令
- `python -m paper_claim_graph.cli db-check-config`
  - 结果：live DB 已配置，来源 `repo_credentials`，目标 `postgresql://paper:<password>@192.168.8.184:5434/paper`
- `python -m paper_claim_graph.cli db-migrations --apply`
  - 结果：成功，`applied_versions = ["0009"]`
- `python - <<'PY' ... query meta.schema_migrations / pg_constraint / duplicate groups ... PY`
  - 结果：`0009` 已存在；`plugin_preprocess_jobs_asset_normalization_run_id_paper_id_key` 已存在；duplicate groups 为空；当前表总行数 `120`
- `python - <<'PY' ... EXPLAIN INSERT ... ON CONFLICT (run_id, paper_id) ... PY`
  - 结果：成功返回 Insert plan，不再报 `there is no unique or exclusion constraint matching the ON CONFLICT specification`
- `python -m unittest tests.test_upstream_prd_alignment`
  - 结果：`Ran 10 tests in 0.012s`，`OK`

## 5. 本轮验证结果
- live migration ledger 现已包含：`0001`-`0009`，其中 `0009` 的 `applied_at` 为 `2026-04-11 22:51:20.130339+08`
- live `plugin_preprocess_jobs_asset_normalization` 约束回读结果：
  - `plugin_preprocess_jobs_asset_normalization_pkey = PRIMARY KEY (preprocess_job_id)`
  - `plugin_preprocess_jobs_asset_normalization_run_id_paper_id_key = UNIQUE (run_id, paper_id)`
- live duplicate probe 结果：`[]`
- live `EXPLAIN INSERT ... ON CONFLICT (run_id, paper_id)` 原始结果：

```text
Insert on plugin_preprocess_jobs_asset_normalization  (cost=0.00..0.01 rows=0 width=0)
  Conflict Resolution: UPDATE
  Conflict Arbiter Indexes: plugin_preprocess_jobs_asset_normalization_run_id_paper_id_key
  ->  Result  (cost=0.00..0.01 rows=1 width=184)
```

## 6. 本轮 commit hash 与回退点说明
- 本轮 git 提交在本报告写完后创建；精确 hash 记录在本轮更新后的 `.opencode/runtime/current-phase.json` `last_commit_hash`。
- 回退点：回退到该 hash 可撤销本轮 execute 文档提交；live DB 的 `0009` 已通过正式迁移路径落库，不属于 git 回退范围。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因：`0009` 只存在于 repo，但 configured live authority DB 未真正跨过 migration apply 边界。
- 本轮通过正式 apply 路径修复后，预期消除：
  - live `ON CONFLICT (run_id, paper_id)` 直接报错
  - live `plugin_preprocess_jobs_asset_normalization` 同一 `(run_id, paper_id)` 多行并存
  - repo/doc/metadata/test 与 live authority schema 的 contract 偏移

## 8. 本轮仍未解决的问题、风险或主动承认的缺口
- 本轮没有改代码，因为本轮 blocker 不在代码层，而在 live migration 未应用。
- git 无法回滚 live DB 已应用的 `0009`；若要回退 DB，需要单独的数据库回滚方案。
- 工作区仍存在大量无关 `.cache/` 未跟踪文件；本轮不会把它们纳入提交。
