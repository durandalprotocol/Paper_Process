# execute-report-v17

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- 必读输入：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `docs/runs/2026-04-01-architect-addition/execute-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v15.md`

## 2. 本轮重点目标与 audit / diagnosis 来源

- 直接 blocker：`AUDIT-023`
- diagnosis 主计划：继续验证 authoritative same-head paired rebuild 是否仍在 phase1a / phase1c / phase1d 漂移。
- 本轮先不机械假设 v16 的“phase1c/phase1d 仍漂移”结论为真，而是先读当前代码、读当前 runs、再做真实 forced rerun + compare。

## 3. 本轮实际修改的代码范围

- **无新增代码修改。**
- 本轮实际变更的是 authoritative run artifacts 与新的 compare/report 产物。
- 代码核查范围：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/architecture_pipeline.py`
  - `paper_claim_graph/cli.py`
- 额外核查：`git log 79f7935..HEAD -- paper_claim_graph/...` 显示当前 HEAD 在 v16 之后已经包含多次与 same-head / singleton review / release gating 相关的后续实现提交；因此本轮先按“现状代码”做真实重建验证，而不是继续沿用 v16 的旧推断。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `git log --oneline --decorate -8`
- `git diff --stat`
- `git log --oneline --decorate 79f7935..HEAD -- paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/phase1/extract_claims.py paper_claim_graph/cli.py`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-precheck-v17.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-precheck-v17.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 && .venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa && .venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v17.json && .venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v17.json`

## 5. 本轮验证结果

- 预检 compare 已显示当前 runs 不再复现 v16 报告里的 downstream mismatch：
  - `repro-compare-precheck-v17.json`: `all_match=true`
  - `phase1-debug-compare-precheck-v17.json`: `all_match=true`
- 在当前 HEAD 上重新执行两次 authoritative `phase1 --force` 后，same-head proof 仍然通过：
  - `repro-compare-v17.json`: `all_match=true`
  - `phase1-debug-compare-v17.json`: `all_match=true`
- v17 authoritative compare 全部闭合：
  - `clean_text_structural_view.match=true`
  - `fused_chunks.match=true`
  - `raw_claims.match=true`
  - `phase1_claims.match=true`
  - `phase1c_merged_claims.match=true`
  - `phase1d_review_results.match=true`
  - `phase1d_review_notes.match=true`
- 两个 forced rerun 的 manifest 也保持一致：
  - `status=completed`
  - `invalid_run=false`
  - `blocked_after_phase=null`
  - `run_control.authority_mode=db_progress`

## 6. 本轮 commit hash 与回退点说明

- 本轮将提交新的执行报告与 v17 compare 证据产物。
- 回退点：本轮 commit 只回退报告/compare 证据，不触碰当前代码实现。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 本轮没有新增实现修复；真实验证结果表明：**当前 HEAD 上，AUDIT-023 已无法重现。**
- 因此 v16 中“phase1c/phase1d live L2 merge/review wording/flags/notes drift 仍是剩余 blocker”的判断，在当前代码与当前强制重建下不成立。
- 对 audit 的直接意义：same-head authoritative proof 现在已经闭合，`acceptance-standards.md §8.2` 所要求的同一 active set 一致性，在本轮 paired authoritative rebuild 中已拿到直接证据。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮未新增代码，所以没有新的实现风险引入。
- 仍需下一轮 audit 独立复跑确认：本轮结论建立在当前 HEAD 与这组真实 rerun 上，而不是对旧 v16 产物做文字推断。
- 工作区中仍存在与本任务无关的既有脏改（`server/...`、`.cache/...`、`.opencode/runtime/current-phase.json`），本轮提交只会隔离提交 architect-addition 相关报告/证据文件，不混入这些改动。

## 9. diagnosis v15 跟随 / 偏离说明

- 跟随 diagnosis：本轮仍按其要求先看 phase1a/phase1c/phase1d 真正的 authoritative rebuild 证据，再判断 blocker 是否还存在。
- 偏离 diagnosis 的点：本轮没有继续向下新增“修 L2 merge/review”代码，因为真实 forced rerun 已证明当前 HEAD 上并不存在可复现的 same-head downstream drift；继续改代码反而会偏离真实根因。 
