# Execute Report v13 — phase3 relation-semantic clustering fix pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- 计划意图类型：feature execute / fresh-session blocker fix for phase3 semantic mismatch, plus narrow 860 RESULTS-skip risk reduction
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v14.md`、`execute-report-v13.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase3/cluster.py`、`paper_claim_graph/cli.py`、`paper_claim_graph/phase1/extract_claims.py`
- 日志要求：继续复核 `invalid_run`、`gate_failures`、`relation_count`、`relation_counts`、`cluster_count`、`independent_only`、`skipped_chunk_ids`
- 校验要求：compile smoke + failing-run offline phase3 proof + single-paper `860...` proof lane + exact non-replay three-paper rerun
- 预期提交分组与关键回退点：单组 `Group Z`；回退到本次 commit 前一提交

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`
- `docs/cards/2026-03-28-prd-refactor/test-report-v3.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `README.md`
- `AGENTS.md`
- `ENVIRONMENT.md`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- failing formal artifacts from `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/*`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- replay 资产只作 execute 边界参考；正式 acceptance 仍以 non-replay real rerun 为准
- 本次按用户锁定范围，只修 Phase3 relation/clustering semantic mismatch，并在直接相关范围内收窄 `860...:chunk:0007` RESULTS skip 风险

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次不修改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v14.md`、`execute-report-v13.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | Phase3 relation-connected clustering + independent-only gate warning + narrow Phase1 priority filter |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 `phase2-relations`、`phase3-clusters`、`phase3-matrix`、`phase3-report`、`run-manifest` 等契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group Z — relation-semantic phase3 fix + narrow 860 skip-risk reduction

- 修改文件：
  - `paper_claim_graph/phase3/cluster.py`
  - `paper_claim_graph/cli.py`
  - `paper_claim_graph/phase1/extract_claims.py`
- 目的：
  1. 让 Phase3 clustering 只依赖 Phase2 relation semantics（`EQUIVALENT` / `AGREE` 连通性），不再按 broad theme bucket 把无关 claim 强行聚成 `AGREE` cluster；
  2. 在 all-`INDEPENDENT` 的 exact lane 下保留结构绿色，但把 Phase3 结果改为 `independent_only=true` 的语义一致输出；
  3. 把 `860...:chunk:0007` 这段 MMAS-8 measurement-scaffold `RESULTS` 段落从 priority lane 移除，避免继续作为 skipped RESULTS chunk 落盘。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- offline failing-run proof：
  - `".venv/Scripts/python.exe" -c "...build_clusters/build_matrix/build_report/_evaluate_phase3_gate on runs/4d71..."`
- real single-paper proof（因为改动涉及 phase1 skip behavior）：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id ca724c70-b70d-4fad-bf2d-365b688e18ef --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120`
  - `".venv/Scripts/python.exe" -c "...summarize runs/ca724c70.../phase1/extraction.json"`
- exact requested rerun：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- offline proof on failing run `4d71a126-7155-465e-9ad6-1ff1a1866198`：
  - `relations.summary.relation_counts = {"INDEPENDENT": 3}` 保持不变；
  - rebuilt `clusters.summary` becomes `cluster_count=0`, `relation_count=3`, `linked_relation_count=0`, `independent_relation_count=3`, `independent_only=true`;
  - Phase3 gate switches from forced fake-cluster failure pressure to semantic-consistent warning path.
- single-paper proof `ca724c70-b70d-4fad-bf2d-365b688e18ef` (`860...`)：
  - `priority_chunk_count=11`（原 `12`）；
  - `skipped_chunk_ids` no longer contains `8600173d-3f5a-454b-8a18-1616e2f83a74:chunk:0007`;
  - `claim_count=10`, `entity_count=8`, route remains degraded but the targeted RESULTS-skip risk is reduced.
- final exact rerun `18bc2eda-6f15-4cfb-93a1-440fad6ecec5`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `relations.summary.relation_counts = {"INDEPENDENT": 3}`
  - `clusters.summary = {cluster_count: 0, independent_only: true, linked_relation_count: 0}`
  - no `INDEPENDENT` cross-paper pair is synthesized into an `AGREE` cluster
  - `860...:chunk:0007` is absent from final `skipped_chunk_ids`

## 步骤 8：接入日志

本次未新增日志代码，但复核了以下 telemetry / artifact 字段仍可见且与修复点直接相关：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `manifest.json::run_phases.phase3.gate.metrics.cluster_count`
- `graph/phase2/relations.json.summary.relation_counts`
- `reports/phase3/clusters.json.summary.independent_only`
- `phase1/extraction.json.route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- exact rerun `18bc2eda-6f15-4cfb-93a1-440fad6ecec5` 能正常落盘 `manifest.json`、`relations.json`、`clusters.json`、`matrix.json`、`controversy-report.json`，说明现有 schema 契约仍闭合。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v14.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase3/cluster.py`
- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`

### 关键 evidence

- **semantic mismatch before**：`runs/4d71.../graph/phase2/relations.json` 明确 3 对 cross-paper pairs 全是 `INDEPENDENT`，但 `runs/4d71.../reports/phase3/clusters.json` 却把 `dapagliflozin adherence`、`HFpEF 6MWT`、`ticagrelor recurrent-stroke` claim 合成同一 `AGREE` cluster。
- **semantic behavior after**：exact rerun `runs/18bc2eda...` 仍保留 `INDEPENDENT` relations，但 `clusters.json` 不再产出任何 cross-paper `AGREE` cluster，改为 `independent_only=true`、`cluster_count=0`。
- **specific skip-risk delta**：`860...:chunk:0007`（MMAS-8 results measurement scaffold）从 priority lane 中移除，因此不再作为 skipped RESULTS chunk 出现在 single-paper proof 与 exact rerun 的 `skipped_chunk_ids` 中。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖当前代码修复、当前 execute artifacts，以及已存在但未提交的 `test-report-v3.md`。

### 当前 blockers / 未完成项

1. exact rerun 仍然是 `phase1 route.degraded=true` for all three papers；本次只收窄了特定 `860...:chunk:0007` risk，没有宣称已完成全部 Phase1 degraded closure。
2. exact rerun `860...` claim count 从 `10` 变为 `9`；虽然当前 structural gate 仍通过，但若 primary-agent 要求继续压降 degraded risk，下一轮 execute 可能需要更细的 priority-selection/claim-preservation权衡。
3. 当前 head 已修掉用户锁定的 phase3 semantic blocker，适合 primary-agent review；是否继续留在 execute 取决于 primary-agent 对剩余 degraded 风险的容忍度。

## 检查点

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在
- [x] git 管理卡确认章节存在
- [x] regression profile 确认章节存在
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在（本次明确无需新增）
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在
- [x] 小步修改与最小相关回归章节存在
- [x] 高频全仓 commit 章节存在
- [x] git-management 回写章节存在
- [x] execute-report 回写章节存在
- [x] 执行检查清单存在
