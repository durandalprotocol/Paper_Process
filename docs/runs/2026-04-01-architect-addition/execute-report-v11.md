# execute-report-v11

## 1. 本轮输入需求 / PRD

- runtime: `E:\Workspace\LLM_process\.opencode\runtime\current-phase.json`
- latest reports:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v10.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v10.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v10.md`
- compared v10 artifacts:
  - `docs/runs/2026-04-01-architect-addition/repro-compare-v10.json`
  - `docs/runs/2026-04-01-architect-addition/repro-compare-audit-v10.json`
  - `docs/runs/2026-04-01-architect-addition/chunk-fusion-debug-compare-v10.json`
  - `docs/runs/2026-04-01-architect-addition/chunk-fusion-debug-compare-audit-v10.json`
- PRD / acceptance / FinalClaimExtract:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-wide-recall.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v10.md` 的 `fix_order` 先补 phase1 每 chunk 可比较证据，再把 paper 级 live/fallback 选择显式化。
- 在不回改 StructuredPreprocess / ChunkFusion 的前提下，只改 `paper_claim_graph/phase1/extract_claims.py` 与 phase1 CLI compare surface。
- 跑 fresh paired rerun，直接判断 `phase1_claims` 是否已经收敛；如果没有，留下新的 first-fault 证据而不是继续猜测。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/extract_claims.py`
  - 新增 per-chunk debug 结构：候选句、live payload 摘要、branch_mode、pre-dedupe raw claims、paper-level dedupe decisions。
  - 新增 paper-level `branch_summary`，把 `pure-live / mixed-live-fallback / pure-fallback` 显式写入 phase1 route/debug。
  - 对 `INTRO / DISCUSSION / ABSTRACT / OTHER` 与 `auditable-empty-live-fallback` 路径增加基于 candidate sentence 的稳定 materialization；同一 chunk 输出会记录 matched / primary candidate 索引。
  - 新增仅用于 debug 的 dedupe decision projection；未修改正式 dedupe 行为。
- `paper_claim_graph/cli.py`
  - phase1 extraction payload 导出新增 `debug` 字段。
  - 新增 `phase1-debug-compare` 命令，比较 `route_branch_summary / chunk_claims / paper_raw_claims_pre_dedupe / dedupe_decisions` 并输出 earliest divergent chunk。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `.venv\Scripts\python.exe -m compileall "paper_claim_graph\phase1\extract_claims.py" "paper_claim_graph\cli.py"`
- initial proof pair on current HEAD:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-111111111111 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-111111111111 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-111111111111`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-111111111111`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-222222222222 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-222222222222 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-222222222222`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-222222222222`
- initial debug compare:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-111111111111 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-222222222222 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v11.json`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-111111111111 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-222222222222 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v11.json`
- final fresh pair after candidate fallback tweak:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-333333333333 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-333333333333 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-333333333333`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-333333333333`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-444444444444 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-444444444444 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-444444444444`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-444444444444`
- final compare:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-333333333333 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-444444444444 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v11.json`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-333333333333 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-444444444444 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v11.json`

## 5. 本轮验证结果

- 两轮 fresh pair 的 `phase0-status` 都显示 `authority_mode=structured_preprocess_db_authority`。
- final `repro-compare-v11.json`：
  - `clean_text_structural_view.match=true`
  - `fused_chunks.match=true`
  - `phase1_claims.match=false`
- final `phase1-debug-compare-v11.json`：
  - `route_branch_summary.match=true`
  - `chunk_claims.match=false`
  - `paper_raw_claims_pre_dedupe.match=false`
  - `dedupe_decisions.match=false`
  - `earliest_divergent_chunk` 已能直接指出 chunk 级别差异；最终 fresh pair 的最早 debug 差异出现在 `chunk:0001` 的 live-empty payload wording，而 raw pre-dedupe 的首个差异仍落在 live path `chunk:0006`。
- 说明：本轮已把 mixed live/fallback 与 per-chunk raw-claim / dedupe 证据做成可机读 compare，但 `phase1_claims` 仍未收敛。

## 6. 本轮 commit hash 与回退点说明

- 回退边界：`phase1 debug/export/compare surface + candidate-sentence-based materialization attempt + execute-report-v11`
- commit hash：见本轮提交结果。
- 本轮提交只包含：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/cli.py`
  - `docs/runs/2026-04-01-architect-addition/execute-report-v11.md`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：phase1 之前没有 per-chunk 可比较证据，无法直接看到 earliest divergent chunk、live/fallback branch、pre-dedupe rows 与 dedupe keep/drop。
  - 已修：`phase1-debug-compare` 与 extraction `debug` 现在能直接输出这些证据。
  - 下游消除：audit/diagnosis 不再需要只靠最终 `phase1_claims` 反推 chunk-level first fault。
- 根因 2：paper-level mixed live/fallback 之前不可审计。
  - 已修：route/debug 现在显式输出 `branch_summary`。
  - 下游消除：可以直接比较 same-HEAD rerun 的 branch map，而不是只看 optimistic `degraded=false`。
- 根因 3：`INTRO / DISCUSSION / ABSTRACT / OTHER` 与 `auditable-empty-live-fallback` 输出缺少基于 candidate sentence 的稳定 materialization 尝试。
  - 已修：新增 candidate-sentence matching / fallback-to-primary-sentence materialization 逻辑。
  - 实际结果：只部分收敛；例如 final fresh pair 中 `route_branch_summary` 已一致，但 live chunk materialization 仍会漂移。

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `AUDIT-018` 仍未关闭：`repro-compare-v11.json` 证明 final fresh pair 的 canonical `phase1_claims` 仍不一致。
- 新 debug 证据表明问题还没被压到 dedupe-only：`paper_raw_claims_pre_dedupe.match=false`，所以本轮没有改 `phase1/dedupe.py`。
- final fresh pair 的 branch summary 已一致，但 live path 仍会在 stable chunk 上产出不同 raw claims；当前最有价值的新 first-fault 证据是：
  - `chunk:0006` 的 live materialization 仍会留下不同 raw-row metadata / path decisions；
  - `chunk:0001` 的 live-empty payload wording 也会波动，虽然当前它还没有进入 pre-dedupe raw claims。
- 因为 formal `phase1_claims` 仍未稳定，本轮不能宣称 done；下一轮需要继续在 phase1 live path（可能已超出 `_extract_chunk_claims`，进入 phase1b/c/d downstream materialization）收敛相同输入下的最终 claim set。
