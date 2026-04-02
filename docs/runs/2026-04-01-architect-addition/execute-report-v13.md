# execute-report-v13

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- latest reports:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v12.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v13.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v12.md`
- compare / proof artifacts directly read:
  - `docs/runs/2026-04-01-architect-addition/repro-compare-v12.json`
  - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v12.json`
  - `docs/runs/2026-04-01-architect-addition/repro-compare-audit-v13.json`
  - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-audit-v13.json`
- PRD / acceptance directly read:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-wide-recall.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-claim-normalization.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-review-application.md`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v12.md` 的最小安全顺序先关掉 `AUDIT-019`，再处理 `AUDIT-020`。
- 目标 1：把 raw-claim 边界上的 `section_id` 明确降级为稳定 provenance anchor，而不是沿用 run-local block id；把 live `score` 改成从 canonical sentence 重新计算的稳定值。
- 目标 2：用 formal persisted `raw_claims` 直接做 same-HEAD 对比，不再只靠 debug projection。
- 目标 3：把 `run_phase1` 的 raw surface 与 downstream final-claims surface 拆开，避免 `claims` 被 `phase1d.final_claims` 隐式覆盖。
- 目标 4：把 authoritative phase1c / phase1d persisted path 收敛到确定性 merge/review 输出，停止 live L2 改写直接支配 formal persisted claims。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/cli.py`
  - 新增 phase1 formal compare 视图：`raw_claims`、`phase1c_merged_claims`、`phase1d_review_results`、`phase1d_review_notes`。
  - `run_repro_compare` 现在直接比较 persisted `raw_claims` 与 downstream final surfaces。
  - `_rebuild_phase0_runtime_inputs(...)` 新增稳定 section anchor 重写，把 phase1 runtime 内的 run-local section ids 映射为稳定 `section:{order}:{hash}`。
  - `run_phase1` 不再把 top-level `claims/evidences/entities` 覆盖成 `phase1d` 结果；raw 与 final 现在分开持久化为 `claims/raw_claims/...` 和 `final_claims/...`。
  - PRD 导出树同步改成 phase1a 使用 raw，phase1d/phase1f 使用 final。
- `paper_claim_graph/phase1/extract_claims.py`
  - `_canonicalize_live_claim(...)` 不再沿用 provider 返回的 live score；改为对 canonical sentence 重新算 deterministic score。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - `_best_member_claim(...)` 增加稳定 tie-break，避免同分时依赖输入顺序。
  - authoritative `phase1c` merge / `phase1d` review 改为确定性 persisted path：formal merged/final text 与 review note 不再直接采用 live L2 改写结果。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `.venv\Scripts\python.exe -m compileall "paper_claim_graph\phase1\extract_claims.py" "paper_claim_graph\phase1\architecture_pipeline.py" "paper_claim_graph\cli.py"`
- fresh pair:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- compare proof:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v13.json`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v13.json`
- artifact split check:
  - `.venv\Scripts\python.exe -c "...check extraction.json claims/raw_claims/final_claims lengths and equality..."`

## 5. 本轮验证结果

- 两次 `phase0-status` 都显示 `authority_mode=structured_preprocess_db_authority`。
- `repro-compare-v13.json`：
  - `raw_claims.match=true`
  - `phase1_claims.match=true`
  - `phase1c_merged_claims.match=true`
  - `phase1d_review_results.match=true`
  - `phase1d_review_notes.match=true`
  - `all_match=true`
- `phase1-debug-compare-v13.json` 仍保持：`route_branch_summary/chunk_claims/paper_raw_claims_pre_dedupe/dedupe_decisions` 全部 `match=true`。
- extraction artifact split check 结果：top-level `claims` 与 `raw_claims` 相等，且不再等于 `final_claims`；artifact 表面已不再混层。
- fresh run sample raw rows 已持久化稳定 provenance section anchors，例如 `section:0021:f40af0634016`，不再是 run-local block ids。

## 6. 本轮 commit hash 与回退点说明

- 回退边界：`phase1 raw-claim authority closure + raw/final persistence split + deterministic phase1c/phase1d persisted path + execute-report-v13`
- commit hash：见本轮提交结果。
- 本轮提交只应包含：
  - `paper_claim_graph/cli.py`
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/architecture_pipeline.py`
  - `docs/runs/2026-04-01-architect-addition/execute-report-v13.md`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：raw formal boundary 混入 run-local `section_id` 和 provider-echo `score`。
  - 已修：section provenance 改成稳定 section anchor；live score 改成从 canonical sentence 重算。
  - 已消除的下游症状：same-HEAD rerun 下 persisted `raw_claims` 的 `section_id/score` 漂移消失，`AUDIT-019` 所指的 debug-vs-formal 分裂被直接关掉。
- 根因 2：`run_phase1` 把 `claims` 隐式别名到 `phase1d.final_claims`。
  - 已修：raw 和 final surface 拆开持久化，compare/export 都按层读取。
  - 已消除的下游症状：`extraction.json` 不再让 raw wide-recall surface 和 downstream reviewed/final surface 混在一起。
- 根因 3：authoritative persisted `phase1c/phase1d` 直接受 live L2 rewrite 漂移支配。
  - 已修：formal persisted merge/review path 改成确定性输出；review note / final claim text 不再跟随 same-HEAD live rewrite 波动。
  - 已消除的下游症状：`phase1c_merged_claims`、`phase1d_review_results`、`phase1d.review_notes`、persisted final `claims` 在 paired rerun 中全部收敛。

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- 本轮只把 persisted authoritative path 收敛为确定性；live L2 merge/review 原始 rewrite 结果没有作为 formal artifact 保留，也没有继续作为 authoritative final-text 来源。
- 工作区仍有用户已有的无关脏文件（PRD markdown、`.gitignore`、`paper-assets` manifest 等）；本轮提交必须继续只挑选代码文件与 `execute-report-v13.md`，不能把这些无关改动混入。
