# execute-report-v12

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- latest reports:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v11.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v12.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v11.md`
- proof / debug artifacts directly read:
  - `docs/runs/2026-04-01-architect-addition/repro-compare-v11.json`
  - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v11.json`
  - `docs/runs/2026-04-01-architect-addition/repro-compare-audit-v12.json`
  - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-audit-v12.json`
  - `runs/0e95f2a1-6c6e-4c8f-9c01-555555555555/papers/43f27450-d478-44c8-a971-ab65e99e00b4/phase1/extraction.json`
  - `runs/0e95f2a1-6c6e-4c8f-9c01-666666666666/papers/43f27450-d478-44c8-a971-ab65e99e00b4/phase1/extraction.json`
- PRD / acceptance:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-wide-recall.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-claim-normalization.md`

## 2. 本轮重点目标与对应输入来源

- 严格按 `diagnosis-report-v11.md` 的 `fix_order` / `execute_plan`，只修 `paper_claim_graph/phase1/extract_claims.py` 内最早 first-fault 层。
- 目标 1：把 live 输出改成 sentence-anchored canonical contract，避免同一 candidate sentence 在 same-HEAD rerun 中产出不同 raw-row 语义入口。
- 目标 2：把 `payload_empty` 与 `payload_nonempty_materialized_zero` 显式区分，不再混成同一种 live-empty 表象。
- 目标 3：在 raw rows 进入 paper pool 前，按 primary candidate sentence 折叠 multiplicity，先验证 pre-dedupe 是否稳定，再决定是否需要触碰 dedupe。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/extract_claims.py`
  - 新增 live candidate salience gate，只允许可 materialize 的 primary candidate sentence 进入 formal live rows。
  - 新增 `_canonicalize_live_claim(...)`，先把 provider payload 锚定到 primary candidate sentence，再基于该句重建稳定 claim row。
  - `_normalize_live_chunk_claims(...)` 改为按 `debug_primary_candidate_sentence_index` 折叠同句多条 live claims，避免同一 candidate sentence 在不同 rerun 产出 1 条或 2 条 raw rows。
  - `_extract_chunk_claims(...)` 新增 `live_payload_state / live_payload_claim_count / materialized_live_row_count` debug 字段，并把 `live_payload_claims` 改成 canonical materialized-live projection，而不是直接抄原始 provider wording。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `.venv\Scripts\python.exe -m compileall "paper_claim_graph\phase1\extract_claims.py"`
- fresh pair:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-777777777777 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-777777777777 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-777777777777`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-777777777777`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-888888888888 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-888888888888 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-888888888888`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-888888888888`
- compare proof:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-777777777777 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-888888888888 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v12.json`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-777777777777 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-888888888888 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v12.json`

## 5. 本轮验证结果

- 两次 `phase0-status` 都显示 `authority_mode=structured_preprocess_db_authority`。
- `phase1-debug-compare-v12.json`：
  - `route_branch_summary.match=true`
  - `chunk_claims.match=true`
  - `paper_raw_claims_pre_dedupe.match=true`
  - `dedupe_decisions.match=true`
  - `earliest_divergent_chunk=null`
- 新 debug 证据显示本轮修复已把此前问题点压平：
  - `chunk:0001` 两边都记录 `live_payload_state=payload_nonempty_materialized_zero`
  - `chunk:0007` 两边都记录 `live_payload_state=payload_empty`
  - `chunk:0045` / `chunk:0006` 两边都记录 `live_payload_state=materialized_nonzero`
- `repro-compare-v12.json` 仍显示 `phase1_claims.match=false`；当前 first mismatch 已不在 pre-dedupe / dedupe，而是下游 formal `phase1_claims` 生成层对相同 raw rows 仍有改写漂移。

## 6. 本轮 commit hash 与回退点说明

- 回退边界：`phase1 extract_claims canonical live-output contract + payload state split + candidate-sentence multiplicity collapse + execute-report-v12`
- commit hash：见本轮提交结果。
- 本轮提交只包含：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `docs/runs/2026-04-01-architect-addition/execute-report-v12.md`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：live payload 之前按 provider 自由文本直接进入 formal row materialization。
  - 已修：live claim 先锚定到 primary candidate sentence，再用 source sentence 重建 formal row。
  - 已消除的下游症状：`chunk:0006` metadata 漂移、`chunk:0045` wording / multiplicity 漂移不再进入 pre-dedupe pool。
- 根因 2：`payload_empty` 与 `payload_nonempty_materialized_zero` 之前被混成同一类 live-empty。
  - 已修：debug 中分开记录三种状态。
  - 已消除的下游症状：`chunk:0001` 这类“provider 给了弱 payload 但 formal rows 为 0”的情况不再伪装成真正空 payload。
- 根因 3：同一 primary candidate sentence 之前可在不同 rerun 产出不同 raw-row 条数。
  - 已修：live rows 在 `_normalize_live_chunk_claims(...)` 内按 primary candidate sentence 先折叠再出池。
  - 已消除的下游症状：`paper_raw_claims_pre_dedupe` 与 `dedupe_decisions` 已在 fresh pair 中完全收敛。

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `AUDIT-018` 未完全关闭：虽然 phase1 extraction pre-dedupe 已稳定，但 `repro-compare-v12.json` 证明 formal `phase1_claims` 仍在 same-HEAD rerun 中漂移。
- 本轮按诊断要求没有触碰 `dedupe.py`，因为证据已显示问题没有停留在 dedupe：`dedupe_decisions.match=true`。
- 当前剩余 first mismatch 已移动到 extraction 之后的 phase1 下游 claim generation / rewrite 层；下一轮若继续推进，应直接围绕相同 pre-dedupe + 相同 dedupe 决策之后仍会改写出不同 `phase1_claims` 的层级取证，而不是回头重开 StructuredPreprocess / ChunkFusion。
