# execute-report-v5

## 1. 本轮输入需求 / PRD
- 用户要求继续修 `AUD-005-REOPEN` 和 `AUD-006`，并强制读取：
  - `.opencode/runtime/current-phase.json`
  - `docs/runs/2026-04-10-architect-addition-prd-refresh/execute-report-v4.md`
  - `docs/runs/2026-04-10-architect-addition-prd-refresh/audit-report-v4.md`
  - `docs/runs/2026-04-10-architect-addition-prd-refresh/diagnosis-report-v4.md`
- 本轮直接对齐的 PRD 约束：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源
- 直接目标：
  - `AUD-005-REOPEN`：禁止 punctuation-only / malformed residue 进入 authoritative final。
  - `AUD-006`：禁止 residue 改名后落入 `context_claims`。
- 主计划输入：`diagnosis-report-v4.md`
  - `action_1`：把 malformed-fragment detection 提升为一等判定。
  - `action_2`：split/polish 后立即拒绝 malformed residue。
  - `action_3`：在 final/context routing 前加入 explicit invalid-output 分支。
  - `action_4`：新 fresh run 真实重跑并核对 Phase1/2/3 artifacts。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 `_malformed_release_fragment_reason()`，把 punctuation-only、study-count-leading、leading-connector、unmatched-closing-paren 等 residue 判定集中化。
  - `_is_atomic_release_candidate()` 改为直接依赖新的 malformed reason，避免 split child 在 atomicity 里漏过。
  - 在 `run_architecture_pipeline()` 的 final/context 分流前写入 `invalid_output_reason` 并先走 invalid-output reject branch，阻止脏 residue 落入 context。
- `tests/test_phase1_release_fragments.py`
  - 新增 split residue rejection regression test。
  - 新增 malformed fragment 不可进入 context regression test。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `python -m unittest tests.test_phase1_release_fragments`
- `python -m compileall paper_claim_graph`
- `python - <<'PY' ... _malformed_release_fragment_reason / _is_atomic_release_candidate direct checks ... PY`
- `python -m paper_claim_graph.cli run-create --run-id 513dc56e-4e44-4840-bf82-418100865079 --input-root paper-assets --paper-ids-file <tmp>`
- `python -m paper_claim_graph.cli phase0 --run-id 513dc56e-4e44-4840-bf82-418100865079 --input-root paper-assets`
- `python -m paper_claim_graph.cli phase1 --run-id 513dc56e-4e44-4840-bf82-418100865079`
- `python -m paper_claim_graph.cli phase2 --run-id 513dc56e-4e44-4840-bf82-418100865079`
- `python -m paper_claim_graph.cli phase3 --run-id 513dc56e-4e44-4840-bf82-418100865079`
- `python -m paper_claim_graph.cli run-status --run-id 513dc56e-4e44-4840-bf82-418100865079`
- `python - <<'PY' ... inspect phase1d/final_release_checks/context_claims/phase1f final_claims/phase2 relations/phase3 clusters ... PY`

## 5. 本轮验证结果
- 直接 helper 验证：
  - `_is_atomic_release_candidate('.') == False`
  - `_is_atomic_release_candidate('2 studies, n =5 6 0).') == False`
  - `_is_atomic_release_candidate('1 study, n=98) and physical functioning mean difference 6.10 points lower.') == False`
  - 合法 guideline context sentence 仍返回 atomic candidate。
- focused regression：`python -m unittest tests.test_phase1_release_fragments` 通过，`Ran 16 tests ... OK`。
- 新 fresh run：`513dc56e-4e44-4840-bf82-418100865079` 已真实完成 `phase0 -> phase1 -> phase2 -> phase3`，`run-status` 显示：
  - `status=completed`
  - `invalid_run=false`
  - `gate_failures=[]`
  - `completed_phases=[phase0, phase1, phase2, phase3]`
- Artifact 核对结果：
  - `graph/phase1/phase1d.json` 与 `phase1f/final_claims.json` 中不存在 `claim_text='.'`、study-count-leading residue、certainty-only residue。
  - `phase1d/context_claims.json` 中未发现 `.`、`1 study...`、`2 studies...` 这类 malformed context residue。
  - `phase1n/normalization_log.json`、`phase1d/review_notes.json` 记录了 `invalid_output_rejected` 与 `Rejected malformed release residue`。
  - `graph/phase2/relations.json.summary` 仍为 `candidate_pair_count=0`、`relation_count=0`。
  - `reports/phase3/clusters.json.cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`。
  - `reports/phase3/final-output.json.summary.closed_loop_passed=true`。

## 6. 本轮 commit hash 与回退点说明
- `d97100d` — Harden phase1 malformed residue rejection

回退边界：
- 回退到 `087a4c8`：会丢失更严格的 malformed residue 判定、invalid-output 路由标记，以及新增的 split/context regression coverage。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：Phase1 malformed-fragment 判定过于分散，导致 punctuation-only / hybrid residue 可从 split child 漏进 release path；本轮已集中到 `_malformed_release_fragment_reason()`。
- 根因 2：final/context 分流前缺少显式 invalid-output branch；本轮已先拦 invalid residue，再决定 final/context，避免 context 继续充当垃圾桶。
- 预期消除的下游症状：
  - `AUD-005-REOPEN` 中的 punctuation-only authoritative final。
  - `AUD-006` 中的 malformed context residue。
  - 同家族 split residue 在后续 phase1 rerun 中再次靠 signature 漏过的问题。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 未发现新的阻断问题。
- fresh run 仍是 honest-sparse cross-paper state（`candidate_pair_count=0`）；这与上一轮收紧后的 Phase2/Phase3 行为一致，本轮未改动该路径。
