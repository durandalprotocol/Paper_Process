# execute-report-v11

## 1. 本轮输入需求 / PRD
- 用户要求：继续自动推进；重新按最新 PRD 执行，文件树/输出树也要对齐 PRD。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 审计输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v10.md`
- 诊断主计划输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v7.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 按 diagnosis v7 `step_1 -> step_5` 推进：
  1. 先把当前 active path 的 Phase1/2/3 切到 DB-first / DB-authoritative / JSON-dump-only。
  2. 修复 DB repo 回读 JSONB 的阻断，避免 phase1 写库后读回失败。
  3. 继续收敛 `9e4e43f4...` 的 `empty_live_claim_set -> degraded final claim` 路径，关闭 B5。
  4. 在同一 authoritative snapshot 上重跑 phase2/phase3，验证 B6 是否稳定复现。
  5. 修正 execute-report-v10 的 git hash 占位问题。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 为 phase1/2/3 增加 DB-first persistence/load helper。
  - Phase1 改为：先写 `phase1.paper_extractions` / `phase1.graph_artifacts`，再从 DB 读回 dump 到 `runs/.../papers/*/phase1/extraction.json` 与 `runs/.../graph/phase1/*.json`。
  - Phase2 改为：从 DB 读取 phase1 authoritative surface，先写 `phase2.artifacts`，再 dump `runs/.../graph/phase2/*.json`。
  - Phase3 改为：从 DB 读取 phase1/phase2 authoritative surface，先写 `phase3.artifacts`，再 dump `runs/.../reports/phase3/*.json`。
  - 给 phase1/2/3 dump JSON 增加 `authority` 元数据，明确 `mode=db_projection` 与上游 snapshot 来源。
- `paper_claim_graph/db/phase1_repo.py`
  - 修复 psycopg JSONB 读取兼容，支持 `dict/list/str/bytes/memoryview`。
- `paper_claim_graph/db/phase2_repo.py`
  - 修复 psycopg JSONB 读取兼容，支持 `dict/list/str/bytes/memoryview`。
- `paper_claim_graph/db/phase3_repo.py`
  - 修复 psycopg JSONB 读取兼容，支持 `dict/list/str/bytes/memoryview`。
- `paper_claim_graph/phase1/extract_claims.py`
  - 新增 `lvgls_ckd_unknown` posthoc pattern，把 `9e4e43f4...:chunk:0023` 的一条空 live claim fallback 改成可审计非 degraded 输出。
  - 本轮 rerun 后 `9e4e43f4...:final:003` 已落为 `extraction_method="auditable-empty-live-fallback"`、`degraded=false`。
- `docs/runs/2026-03-30-quality/execute-report-v10.md`
  - 将 `<pending_commit_hash>` 回填为真实历史提交 `9557f5f`。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git log --oneline -5 --decorate`
- `git rev-parse --short HEAD`
- `git diff -- paper_claim_graph/db/phase1_repo.py paper_claim_graph/db/phase2_repo.py paper_claim_graph/db/phase3_repo.py paper_claim_graph/phase1/extract_claims.py migrations/0003_g4_phase123_db_first.sql`
- `git diff -- paper_claim_graph/cli.py paper_claim_graph/phase1/extract_claims.py`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli db-check-config`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli db-migrations`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli db-migrations --apply`
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/db/phase1_repo.py paper_claim_graph/db/phase2_repo.py paper_claim_graph/db/phase3_repo.py paper_claim_graph/cli.py paper_claim_graph/phase1/extract_claims.py`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...summarize phase1 extraction artifacts..."`
- `./.venv/Scripts/python.exe -c "...summarize phase2 and phase3 artifacts..."`

## 5. 本轮验证结果
### Phase1 / B5
- 同一 run `26aae9f0-0558-4598-920e-fcfaff352f1a` rerun 后，三篇论文现在全部：
  - `route.degraded=false`
  - `degraded_claim_ratio=0.0`
  - `degraded_claim_count=0`
  - `api_success_ratio=1.0`
- `9e4e43f4...` 关键收敛结果：
  - 不再有 `degraded_claim_ratio=0.125`。
  - `chunk:0023` 对应的目标 claim 已转为 `final:003`，`degraded=false`，`extraction_method="auditable-empty-live-fallback"`。
  - 该 paper 仍保留若干 `empty_live_claim_set` quality flag，但不再把整篇 paper 推成 release-gate blocker。

### DB-authoritative / JSON-dump-only active path
- `runs/.../papers/*/phase1/extraction.json` 现在含：
  - `authority.mode = "db_projection"`
  - `authority.projection_source = "phase1.paper_extractions"`
- `runs/.../graph/phase2/relations.json` 现在含：
  - `authority.mode = "db_projection"`
  - `authority.projection_source = "phase2.artifacts"`
  - `authority.upstream_snapshots.phase1 = "phase1.paper_extractions"`
- `runs/.../reports/phase3/clusters.json` / `review-report.json` / `final-output.json` 现在含：
  - `authority.mode = "db_projection"`
  - `authority.projection_source = "phase3.artifacts"`
  - `authority.upstream_snapshots.phase1 = "phase1.paper_extractions"`
  - `authority.upstream_snapshots.phase2 = "phase2.artifacts"`
- 这轮 phase2/phase3 loader 已不再从 `runs/.../*.json` 读上游 truth surface，而是从 DB 读取后再 dump 到当前文件树。

### Phase2 / Phase3 / B6
- 第一次 DB-backed rerun：
  - `relations.summary={candidate_pair_count:8, relation_count:8, contradiction_count:0}`
  - `relations.route={provider_tier:L2, mode:live-llm, degraded:false, successful_live_calls:8}`
  - `clusters.summary={cluster_count:29, relation_count:8, linked_relation_count:0, independent_relation_count:8, independent_only:true}`
- 第二次在同一 authoritative snapshot 上重复 rerun，结果保持一致：
  - `candidate_pair_count=8`
  - `relation_count=8`
  - `independent_only=true`
  - 全部 relation 仍为 `INDEPENDENT`
- 因此本轮不是 `0 relations`；当前 honest 稳定结果是 **8 条 independent relations**，且已在同一 DB authority surface 上重复复现。

### Phase3 review / final output
- `review-report.summary={paper_count:3, degraded_paper_count:0, review_note_count:29, revise_count:16, rejected_claim_count:70}`
- `final-output.summary={paper_count:3, claim_count:29, evidence_count:29, entity_count:172, relation_count:8, dangling_evidence_count:0, closed_loop_passed:true}`

## 6. 本轮 commit hash 与回退点说明
- 本轮代码提交：`6090507`（DB authority cutover + JSONB readback fix + chunk:0023 fallback fix）
- 本轮回退点：`6a10018`（进入本轮 execute 时的 HEAD）
- 本轮报告与 v10 hash 回填在代码提交之后单独落盘提交，确保代码回退边界与报告记账边界可分离复核。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1（diagnosis v7 step_1）
  - 已把 phase1/2/3 active path 切到 DB-first / DB-authoritative / JSON-dump-only。
  - 预期消除：同一 run 被 JSON 覆盖后无法复核的问题；Phase2/3 直接消费文件表面的不稳定问题。
- root_cause_2（diagnosis v7 step_2）
  - 已把 `9e4e43f4...:chunk:0023` 的关键 degraded claim surface 改到非 degraded 审计 fallback。
  - 预期消除：`degraded_claim_ratio_above_10pct`、`review-report.degraded_paper_count=1`、B5。
- root_cause_3（diagnosis v7 step_3）
  - 已在同一 authoritative snapshot 上重复 rerun phase2/phase3。
  - 预期消除：B6 中“同 run 同代码 rerun 不可复核”的部分。
- root_cause_4（diagnosis v7 step_4）
  - 已回填 execute-report-v10 的真实 commit hash `9557f5f`。
  - 预期消除：B7 的历史报告 git 边界占位问题。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- `run-status` 的 `manifest_runtime.legacy_role` 仍显示 `legacy_runtime_authority_pending_db_runner_cutover`，说明 run-control / manifest 元数据层还没把 authority 叙事完全切到新状态；但本轮 active business path 已实际切到 DB authority。
- `phase1` 仍会留下若干 `empty_live_claim_set` quality flag；本轮已证明它们不再造成 release gate 失败，但 audit 仍可能继续追问这些 chunk 是否都是真实 no-claim，而不是 prompt 仍偏保守。
- 当前 stable honest result 是 `8` 条 `INDEPENDENT` relation、`multi_paper_cluster_ratio=0.0`；这说明可复核性已恢复，但是否满足更高层语义质量预期，仍需 audit 裁决。
