# execute-report-v3

## 1. 本轮输入需求 / PRD
- 用户要求：继续 `architect-addition-prd-refresh`，严格按 `diagnosis-report-v2.md` 修复 `AUDIT-003`，并用新的 fresh run 证明 cited/background 文本从 final 移到 context。
- 本轮直接采用的正式上游约束：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`

## 2. 本轮重点目标与对应输入来源
- 主计划输入：`docs/runs/2026-04-12-architect-addition-prd-refresh/diagnosis-report-v2.md`
- 对应执行目标：
  1. 收紧 protocol 论文对 cited/background 文本的 `claim_role/source_scope/ownership` 判定。
  2. 在 `final_release_checks` 增加 semantic ownership backstop，并让它能把误标 current-paper 的对象导回 context。
  3. 做新的 fresh run，证明 `reviewed:012/013` 型文本已从 final/report authoritative surface 移出，且 final/report 仍非空、closed-loop 通过。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 扩展 protocol cited/background 识别模式，补上 `meta-analysis`、`included studies`、`[47]` 这类 cited 语义信号。
  - 新增 `_assess_claim_semantic_ownership(...)`，把 cited/background 语义判定集中化。
  - 在 `_evaluate_final_release_checks(...)` 加入 `semantic_ownership_gate`。
  - 在 `_routes_to_context_layer(...)` 接入 semantic ownership gate 失败时的 context 分流兜底。
- `tests/test_phase1_release_fragments.py`
  - 新增 protocol + meta-analysis + citation regression case。
  - 新增 mislabel current-paper 时由 semantic ownership gate 拦截并路由到 context 的测试。

## 4. 本轮实际运行的真实命令
- `python -m unittest tests.test_phase1_release_fragments`
- `python -m unittest tests.test_upstream_prd_alignment tests.test_phase1_release_fragments`
- `python -m paper_claim_graph.cli run-all --input-root paper-assets`
  - 新 fresh run：`53d66d09-20d2-4623-8424-ef7d8ef18463`
- `python -m paper_claim_graph.cli run-status --run-id 53d66d09-20d2-4623-8424-ef7d8ef18463`
- `python -m paper_claim_graph.cli authoritative-snapshot --run-id 53d66d09-20d2-4623-8424-ef7d8ef18463`
- `rg -n "meta-analysis of 26 studies|included studies|\[47\]" runs/53d66d09-20d2-4623-8424-ef7d8ef18463/phase1d/context_claims.json runs/53d66d09-20d2-4623-8424-ef7d8ef18463/phase1d/context_evidences.json`
- `rg -n '"claim_id": ".*:final:012"|"claim_id": ".*:final:013"|"node_id": ".*:final:012"|"node_id": ".*:final:013"' runs/53d66d09-20d2-4623-8424-ef7d8ef18463/phase1f/final_claims.json runs/53d66d09-20d2-4623-8424-ef7d8ef18463/phase2/graph/nodes.json runs/53d66d09-20d2-4623-8424-ef7d8ef18463/reports/phase3/final-output.json`

## 5. 本轮验证结果
- 单测结果：
  - `tests.test_phase1_release_fragments` 14/14 通过。
  - `tests.test_upstream_prd_alignment + tests.test_phase1_release_fragments` 共 28/28 通过。
- fresh run `53d66d09-20d2-4623-8424-ef7d8ef18463`：
  - `run-status` 显示 `status=completed`、`invalid_run=false`、`gate_failures=[]`。
  - `authoritative-snapshot` 显示 `final_claim_count=2`、`context_claim_count=10`、`cluster_count=2`、`relation_count=0`。
  - `phase1d/context_claims.json` 中：
    - `context:009` 对应 `review:012`，`claim_role=cited_background_finding`、`source_scope=cited_paper`。
    - `context:010` 对应 `review:013`，`claim_role=cited_background_finding`、`source_scope=cited_paper`。
  - `phase1f/final_claims.json` 只剩 `final:007`、`final:008`，不再包含 `final:012` / `final:013`。
  - `phase2/graph/nodes.json` 不再出现两条 cited meta-analysis claim node。
  - `reports/phase3/final-output.json` 的 `summary.claim_count=2`、`summary.evidence_count=2`、`summary.closed_loop_passed=true`，final/report authoritative surface 仍非空。
  - cited meta-analysis 文本仍会出现在 `review-report` / review lineage 段落中，但不再属于 final claims surface。

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`a0b8e3e` (`Harden protocol cited-context release gating`)
- 报告提交：待本报告提交后补充。
- 回退边界：
  - 回退 `a0b8e3e`：恢复到 protocol cited/background 文本仍可能污染 authoritative final/report surface、且 gate 缺少 semantic ownership backstop 的状态。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：protocol 分支对 cited/background 语义识别过宽，未覆盖 `meta-analysis`、`included studies`、citation marker 等模式。
  - 已修复后果：`reviewed:012/013` 型文本改判为 `cited_background_finding/cited_paper`，进入 `context_claims`。
- 根因 2：final gate 只信投影标签，没有 semantic ownership backstop。
  - 已修复后果：即使未来再把 cited/background 文本误标成 current-paper，`semantic_ownership_gate` 也会拦截 final 放行，并通过 context 路由兜底，不会 silently disappear。
- 预期自动收敛的下游症状：
  - `phase1f/final_claims.json` 不再混入 cited meta-analysis 文本。
  - `phase2/graph/nodes.json` 不再消费这两条 claim。
  - `reports/phase3/final-output.json` 不再把这两条 cited/background 文本暴露为 authoritative final surface。

## 8. 仍未解决的问题 / 风险 / 缺口
- `authoritative-snapshot` 的 `phase2_generated_at` 仍为空字符串；这是上一轮留下的非阻断项，本轮未处理。
- `reports/phase3/final-output.json` 内仍保留 review lineage / review report 段落，因此 cited 文本可在审查痕迹中被搜到；本轮已确认它不再属于 final claims / phase2 nodes / final report-facing claims surface。
