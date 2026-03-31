# execute-report-v15

## 1. 本轮输入需求 / PRD
- 用户直接输入：`AUDIT-V14-rerun-authoritative-surface-still-drifts`、`AUDIT-V14-cross-paper-synthesis-still-degenerate`、`AUDIT-V14-phase3-report-contract-still-not-prd-complete`
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v14.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v14.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v11.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 按 diagnosis v11 critical path 执行：先收紧 Phase1 authoritative relation 语义边界，再补 Phase2 pair-level 证明面，并并行重构 Phase3 论证式报告结构。
- 目标不是制造假 link，而是把 `posthoc-heuristic / auditable-empty-live-fallback` 从 authoritative relation surface 中隔离出去，并让 remaining pair 的 blocked / independent 理由可导出、可审计。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 统一对 member claims 做稳定排序。
  - `_build_cluster_relation_semantics()` 优先只用非 supplementary extraction methods 构 relation semantics，消除 tie-order 漂移。
  - `_project_final_claim()` 增加 `relation_authority_included` / `relation_authority_reason`，把 supplementary claim 与 authoritative relation surface 解耦。
- `paper_claim_graph/phase1/extract_claims.py`
  - 保留 raw claim gate 所需的 fallback/posthoc 产物，但不再在此处直接承担 authoritative relation 边界治理。
- `paper_claim_graph/phase2/relation_resolution.py`
  - `claim_is_eligible_for_cross_paper()` 显式排除 `relation_authority_included=false` 的 final claims。
  - `build_claim_record()` 暴露 authority inclusion metadata。
  - `_build_candidate_pairs()` 新增 `relation_authority_excluded` blocked reason、selected/blocked pair examples、eligibility proof surface。
  - `explain_candidate_seed()` 区分 generic shared topics 与 specific shared topics，避免“仅同药+泛 topic”自动进入 reviewable 面。
  - relation item 新增 `classification_basis`，固定 authoritative relation 使用 heuristic 结果，live L2 只作为 `live_suggestion` 旁路记录。
- `paper_claim_graph/phase3/cluster.py`
  - 为 cluster/singleton 产出 `section_contract`：`supporting_papers / opposing_papers / unrelated_or_absent_papers`。
- `paper_claim_graph/phase3/final_report.py`
  - 报告 section 改为 `Supporting papers / Opposing papers / Papers without linked support-opposition / Cross-paper relation narrative` 结构，并写出 shared surface 摘要。

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/phase1/extract_claims.py" "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py" "paper_claim_graph/phase3/cluster.py" "paper_claim_graph/phase3/final_report.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --phase1-timeout-sec 180 --timeout-per-call-sec 120 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --relation-timeout-sec 120 --feedback-timeout-sec 120 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --report-timeout-sec 120`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --phase1-timeout-sec 180 --timeout-per-call-sec 120`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`

## 5. 本轮验证结果
- 编译通过：5 个改动文件均 `compileall` 成功。
- 第一次真实 rerun 暴露新问题：过度抑制 supplementary claims 导致 `9e4e...` 纸面 raw claim 数跌到 1，Phase1 gate 以 `P1-G03` 阻断；随后已把 raw-claim gate 面恢复，仅把 supplementary claims 从 authoritative relation surface 排除。
- 第二次真实 rerun 未完成闭环验证：L1 provider 在 Phase1 过程中连续返回 `401 invalid token`，`run-status` 最终记录 `blocked_after_phase=phase1`、`gate_failures=["P1-AUTH-DEGRADED-RERUN"]`。
- 因 provider 401，中断后没有生成一套新的 post-fix authoritative `relations.json / final_report.txt` 可用于 back-to-back 比对；本轮无法诚实宣称“同一 authoritative snapshot 连续重跑已证实不漂移”。

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`c943692` (`stabilize relation authority and report contract`)
- 回退边界：回退到 `c943692^` 可完整撤销本轮 authoritative relation boundary / pair diagnostics / report contract 改动。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1（部分）：把 supplementary extraction methods 从 authoritative relation surface 拆出去，并让 cluster relation semantics 只优先使用稳定 member claims；预期消除 rerun 时因 posthoc/fallback/tie-order 触发的 semantics 漂移。
- root_cause_2（部分）：把 pair-level `blocked_examples / selected_examples / classification_basis / live_suggestion` 写进 authoritative Phase2 artifact；预期让 audit 能直接看到“被 authority exclusion 挡掉”与“remaining independent”的具体证据，而不是只剩 aggregate count。
- root_cause_4（部分）：Phase3 section contract 改为论证块结构，不再只有平铺的 singleton bullet；预期补齐 quality-v4 7.1/7.4 所要求的 support / absence / relation narrative 框架。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- **关键风险：本轮真实 rerun 被 provider 401 中断。** 当前无法用 post-fix 代码完成用户要求的 back-to-back authoritative rerun 证明。
- `current-phase.json` 与 `tmp/auto-continue-debug.log` 仍有工作区脏改动，但未纳入本轮提交。
- 由于 Phase1 rerun 在 provider 侧失效，本轮还没有拿到新的 authoritative `relations.json` 去验证 `8600...↔9e4e...` 是否已从“independent-only”收敛成“honest exclusion + auditable proof surface”。
