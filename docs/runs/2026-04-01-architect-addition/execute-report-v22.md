# execute-report-v22

## 1. 本轮输入需求 / PRD

- runtime：`.opencode/runtime/current-phase.json`
- 用户直输 blocker：`AUDIT-023 same-head forced reruns still rebuild different authoritative phase1a/phase1c/phase1d surfaces for same paper and same upstream parse bundle`
- 继续遵守 PRD：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-review-application.md`
- 基线文档：
  - `docs/runs/2026-04-01-architect-addition/execute-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v15.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源

- 主计划输入仍是 `diagnosis-report-v15.md`。
- 本轮不再重改 phase1a；直接用真实 CLI 同头强制重跑验证更强证据：剩余根因已在现有 HEAD 中落到 singleton phase1c/phase1d authoritative stabilization，并且该修复仍保持 `/responses` 与 live L2 merge/review 路由。
- 本轮目标是重新产出 authoritative paired rebuild 和 fresh proof，确认 `AUDIT-023` 现在真实闭合而不是只停留在旧报告结论。

## 3. 本轮实际修改的代码范围

- 无新增代码修改。
- 继续使用当前 HEAD 已存在的修复：`paper_claim_graph/phase1/architecture_pipeline.py` 中 singleton merge/review authoritative stabilization，且 `paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py` 保持此前 phase1a formalization / compare 契约。
- 本轮实际落盘更新：
  - 两个 authoritative run 的 `manifest.json`
  - 两个 authoritative run 的 `phase1a / phase1n / phase1d / phase1f / graph/phase1/* / extraction.json`
  - fresh compare 产物：`repro-compare-v22.json`、`phase1-debug-compare-v22.json`

## 4. 本轮实际运行的真实命令

- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase1/extract_claims.py" "paper_claim_graph/cli.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v22.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v22.json`
- `git status --short --branch`

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `cli phase1 --force` 都真实成功。
- rerun 日志继续显示 L1 走 `request_mode='responses'`、`request_path='/responses'`。
- `docs/runs/2026-04-01-architect-addition/repro-compare-v22.json`：`all_match=true`
  - `clean_text_structural_view.match=true`
  - `fused_chunks.match=true`
  - `raw_claims.match=true`
  - `phase1_claims.match=true`
  - `phase1c_merged_claims.match=true`
  - `phase1d_review_results.match=true`
  - `phase1d_review_notes.match=true`
- `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v22.json`：`all_match=true`
  - `route_branch_summary.match=true`
  - `chunk_claims.match=true`
  - `paper_raw_claims_pre_dedupe.match=true`
  - `dedupe_decisions.match=true`
  - `earliest_divergent_chunk=null`
- authoritative rebuilt JSON 继续保留 live-route 证据：
  - `phase1c/merged_claims.json` 中 singleton rows 仍有 `merge_used_live_route=true`
  - `phase1d/review_results.json` 中 rows 仍有 `used_live_route=true`
  - `phase1d/review_notes.json` 继续明确写出 `Live L2 review_application executed; authoritative singleton reviewed surface remained deterministic.`
- manifest 仍保持成功态：`status=completed`、`invalid_run=false`、`blocked_after_phase=null`。

## 6. 本轮 commit hash 与回退点说明

- 本轮将提交 fresh proof artifacts 与 `execute-report-v22`；回退到上一提交 `d47dff5` 可撤回本轮证明产物落盘。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 本轮没有新增根因修复；验证的是此前已落地根因修复仍然有效：
  - phase1a live/fallback authority barrier 与 formal serialization 分离仍成立；debug 面与 raw_claim 面未再漂移。
  - singleton phase1c passthrough merge 与 phase1d deterministic review 仍吸收 live L2 wording 漂移。
- 当前 fresh proof 直接消除了 `AUDIT-023` 所要求的 same-head authoritative equality 阻断证据。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮没有发现 `AUDIT-023` 剩余阻断；fresh same-head proof 已通过。
- 仍有未纳入本轮提交的工作区脏内容：`.opencode/runtime/current-phase.json` 与 `.cache/paper_claim_graph/embeddings/*`，它们不是本轮 proof 产物。
- 本轮只重证了用户指定这组 run/paper 的 same-head proof；若后续 audit 单独打开其他 paper 或 multi-claim cluster 漂移范围，需要另起阻断审查。

## 9. diagnosis v15 跟随 / 偏离说明

- diagnosis v15 对 phase1a -> formal serialization -> authoritative rebuild 的 fix_order 仍然有效；本轮 fresh proof 继续证明 phase1a / debug 面已稳定。
- 偏离点没有新增：更强真实证据仍支持此前 execute v17 的判断——剩余深层根因曾下沉到 singleton phase1c/phase1d live merge/review authority surface，而不是再回到 phase1a。
