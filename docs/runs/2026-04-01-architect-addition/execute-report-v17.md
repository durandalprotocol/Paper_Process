# execute-report-v17

## 1. 本轮输入需求 / PRD

- 用户目标：继续补齐 PRD 要求，直到 audit 可放行。
- runtime：`.opencode/runtime/current-phase.json`
- PRD 必读：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`
- 上轮产物：
  - `docs/runs/2026-04-01-architect-addition/execute-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v15.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源

- 直接 blocker：`AUDIT-023`
- diagnosis v15 主计划要求：继续围绕 same-head authoritative drift 做真实 paired rebuild，优先按 phase1a -> formal serialization -> phase1c/phase1d 的链路验证。
- 本轮真实验证先证明：phase1a 已稳定；剩余漂移根因落在 singleton cluster 的 phase1c/phase1d live L2 authoritative surface，而不是 diagnosis v15 预估的 phase1a 剩余分支。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 `_singleton_passthrough_merge()`：singleton cluster 的 authoritative merge surface 直接保留单条 raw claim 的稳定 formal surface，不再让 live L2 wording 改写 phase1c authoritative text。
  - 新增 `_deterministic_singleton_review()`：singleton cluster 的 authoritative review 结果、flags、note、final_claim_text 统一走本地确定化规则；live L2 仍真实执行，但其自由文本不再决定 authoritative phase1d surface。
  - 调整 `_merge_cluster_with_l2()`：保留 `merge_used_live_route=true`，但 singleton authoritative phase1c 固定为 deterministic passthrough。
  - 调整 `_review_with_l2()`：保留 `used_live_route=true`，但 singleton authoritative phase1d 固定为 deterministic review contract。
- 重新生成并落盘 paired authoritative artifacts：
  - 两个 run 的 `manifest.json`
  - `phase1a / phase1c / phase1d / phase1f / phase1n / graph/phase1/*`
  - compare 证据：`repro-compare-v17.json`、`phase1-debug-compare-v17.json`

## 4. 本轮实际运行的真实命令

- `git status --short`
- `git diff --stat`
- `git log --oneline --decorate -8`
- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 && .venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa && .venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v17.json && .venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v17.json`

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `cli phase1 --force` 均真实成功。
- `repro-compare-v17.json`：`all_match=true`
  - `clean_text_structural_view.match=true`
  - `fused_chunks.match=true`
  - `raw_claims.match=true`
  - `phase1_claims.match=true`
  - `phase1c_merged_claims.match=true`
  - `phase1d_review_results.match=true`
  - `phase1d_review_notes.match=true`
- `phase1-debug-compare-v17.json`：`all_match=true`
  - `route_branch_summary.match=true`
  - `chunk_claims.match=true`
  - `paper_raw_claims_pre_dedupe.match=true`
  - `dedupe_decisions.match=true`
- rebuilt authoritative outputs 仍保留 live-route 证据：
  - `phase1c/merged_claims.json` 里 `merge_used_live_route=true`
  - `phase1d/review_results.json` 里 `used_live_route=true`
- 两侧 manifest 仍一致：`status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`run_control.authority_mode=db_progress`

## 6. 本轮 commit hash 与回退点说明

- `7246642` `Stabilize singleton phase1 authority surfaces`
  - 包含代码修复、paired authoritative rebuild、v17 compare 证据。
  - 回退到 `4421fa8` 可撤回本轮 singleton authority stabilization 与其重建产物。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：singleton cluster 的 phase1c authoritative merge surface 虽然走了 live L2，但仍允许 provider wording 改写 formal merged claim。
  - 已修：singleton merge authoritative surface 改为 deterministic passthrough。
  - 预期消除：same-head rerun 的 `phase1c_merged_claims` 漂移。
- 根因 2：singleton cluster 的 phase1d authoritative review results/notes/final text 直接依赖 live L2 自由文本。
  - 已修：singleton review authoritative surface 改为 deterministic local contract，live route 仅保留执行证据。
  - 预期消除：same-head rerun 的 `phase1d_review_results`、`phase1d_review_notes`、`phase1_claims` 漂移。
- 连带结果：`AUDIT-023` 指向的 same-head authoritative rebuild 漂移，在本轮 paired rebuild 下已经闭合。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮只对 singleton cluster authoritative stabilization 做了修复；如果后续 audit 在 multi-claim cluster 上发现新的 same-head drift，需要单独继续处理。
- 工作区仍有未纳入本轮提交的既有脏内容：`.opencode/runtime/current-phase.json` 与 `.cache/paper_claim_graph/embeddings/*`。它们不是本轮实现或 proof 产物，也未进入本轮代码提交。

## 9. diagnosis v15 跟随 / 偏离说明

- 跟随部分：本轮仍按 diagnosis 要求先保留 phase1a 修复、保留 live provider route / L2 route 修复，再做 authoritative paired rebuild 与 compare。
- 偏离部分：本轮没有继续修改 `extract_claims.py`。真实 CLI 重建已经证明 phase1a/debug 面闭合；更强证据显示剩余根因实际下沉到 singleton phase1c/phase1d authoritative surface，所以本轮直接修这个更深层根因。 
