# execute-report-v5

## 1. 本轮输入需求 / PRD
- 用户要求按 `diagnosis-report-v4.md` 修复剩余两个 blocker：`AUD-005-REOPEN`、`AUD-006`。
- 直接读取 `.opencode/runtime/current-phase.json` 中 PRD 集，重点约束：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源
- 直接承接 `audit-report-v4.md` 的两个 blocker：
  - `AUD-005-REOPEN`：punctuation-only residue `.` 仍进入 authoritative `final_claims`。
  - `AUD-006`：malformed residue fragments 被改名流入 `context_claims`。
- 按 `diagnosis-report-v4.md` 的 `fix_order / execute_plan` 执行：
  1. 在 `paper_claim_graph/phase1/architecture_pipeline.py` 建立更严格的 malformed-fragment 判定。
  2. 在 `_complete_review_release()` split/polish 后直接拒绝 malformed residue，并记录 `rejected_residue`。
  3. 在 final/context routing 前增加 invalid-output 分支，合法 context 才进 `context_claims`。
  4. 新建 fresh run，真实执行 `phase0 -> phase1 -> phase2 -> phase3` 验证闭环。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 `_is_malformed_release_fragment()`，把 punctuation-only、certainty-only、study-count-only、study-count-leading、unmatched-closing-paren residue 统一判为 invalid output。
  - `_is_atomic_release_candidate()` 先走 malformed-fragment 判定，避免残片继续被当作 atomic claim。
  - `_complete_review_release()` 统一过滤 malformed `release_claims`，把被拒绝文本写入 `rejected_residue` / `review_note` / `normalization_log`。
  - 当 split/passthrough 最终只剩 malformed residue 时，不再回退生成默认 release claim。
  - `_routes_to_context_layer()` 和 final/context routing 前显式拦截 malformed output，避免它进入 final 或 context。
- `tests/test_phase1_release_fragments.py`
  - 新增回归覆盖：punctuation-only、study-count-only、study-count-leading+content、unmatched-closing-paren residue、合法 context claim routing、passthrough residue rejection记录。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `python -m compileall paper_claim_graph tests`
- `python -m unittest tests.test_phase1_release_fragments`
- `python -m paper_claim_graph.cli run-create --run-id cb191c31-4a58-47c8-992d-87f40f6ccf06 --input-root paper-assets --paper-ids-file /tmp/cb191c31-4a58-47c8-992d-87f40f6ccf06-paper-ids.txt`
- `python -m paper_claim_graph.cli phase0 --run-id cb191c31-4a58-47c8-992d-87f40f6ccf06 --input-root paper-assets`
- `python -m paper_claim_graph.cli phase1 --run-id cb191c31-4a58-47c8-992d-87f40f6ccf06`
- `python -m paper_claim_graph.cli phase2 --run-id cb191c31-4a58-47c8-992d-87f40f6ccf06`
- `python -m paper_claim_graph.cli phase3 --run-id cb191c31-4a58-47c8-992d-87f40f6ccf06`
- `python -m paper_claim_graph.cli run-status --run-id cb191c31-4a58-47c8-992d-87f40f6ccf06`
- `python - <<'PY' ... inspect phase1/phase2/phase3 artifacts for rejected residue, final/context cleanliness, honest-sparse output ... PY`
- `python - <<'PY' ... print sample fresh-run context claims ... PY`

## 5. 本轮验证结果
- 回归测试：`6 tests` 全部通过。
- direct helper / release-path 覆盖确认：
  - `.`、`2 studies, n =5 6 0).`、`1 study, n=98) and physical functioning mean difference 6.10 points lower.`、`and physical functioning mean difference 6.10 points lower).` 均被判定为 malformed，且不再是 atomic release candidate。
  - 合法 context claim 仍可通过 `_routes_to_context_layer()`。
- fresh run：`runs/cb191c31-4a58-47c8-992d-87f40f6ccf06`
  - `run-status` 显示 `status=completed`、`invalid_run=false`、`gate_failures=[]`、`completed_phases=[phase0, phase1, phase2, phase3]`。
  - `phase1f/final_claims.json`、`phase1d/context_claims.json`、`phase1d/reviewed_claims.json` 中均不再包含 `.`、`2 studies, n =5 6 0).`、`1 study, n=98) and physical functioning mean difference 6.10 points lower.`。
  - `graph/phase1/phase1d.json.normalization_log` 已记录 `rejected_residue`，说明 malformed split children 在 Phase1 已被正式拒绝，而不是被改名下放。
  - fresh `context_claims.json` 仍保留合法 context，如：
    - `017e...:context:001` Fang 2016 trial background
    - `047d...:context:001` GRADE approach context
  - `graph/phase2/relations.json.summary` 仍为 `candidate_pair_count=0`、`relation_count=0`。
  - `reports/phase3/clusters.json.cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`。
  - `reports/phase3/final-output.json.summary.closed_loop_passed=true`。

## 6. 本轮 commit hash 与回退点说明
- `dca8e4a` — Harden phase1 malformed residue gating

回退边界：
- 回退到 `60f4a2f`：本轮所有 malformed residue gate、invalid-output routing、回归覆盖都会丢失，`AUD-005-REOPEN` / `AUD-006` 会重新暴露。
- 回退到 `dca8e4a^` 等同于移除本轮代码修复。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：Phase1 release candidate validity gate 过窄。
  - 现在 malformed-fragment 是 first-class predicate，punctuation/stat/study-count residue 不再被视为 atomic claim。
  - 预期消除下游症状：punctuation-only `final_claim`、study-count-leading final leakage、reviewed/current authoritative surface 污染。
- 根因 2：context routing 没有 invalid-output reject branch。
  - 现在 malformed residue 在 context routing 前被直接拦截，合法 context 继续保留，垃圾不再借 context 伪装通过。
  - 预期消除下游症状：`AUD-006`、future “context as garbage sink” 类审计 reopen。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 本轮 fresh run 里 `review:022` 的 split family 还会产生较多被拒绝的统计残片，但它们现在被记录为 `rejected_residue`，未再流入 final/context；是否还要继续提升 split 质量，应交下一轮 audit 判断，不在本轮伪装成已消失。
- 用户自己的未提交输入文件 `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md` 仍保持脏改；除此之外，本轮未新增 execute 自己的未提交代码或缓存脏文件。
