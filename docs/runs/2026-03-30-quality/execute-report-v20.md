# execute-report-v20

## 1. 本轮输入需求 / PRD
- 用户强制输入：先读 `diagnosis-report-v16.md`，按 `step_1 -> step_2 -> step_3 -> step_4` 执行，并并行修 `execute-report-v19` ledger。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v19.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v19.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v16.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-V19-authority-metadata-not-landed-into-fresh-artifacts`：必须真实重跑 `phase1`，把 `relation_authority_category` / `relation_authority_explanation` 写回 DB authoritative surface、`phase1f/final_claims.json`、Phase3 authoritative artifacts。
- 对应 `AUDIT-V19-business-prd-cross-paper-goal-still-unmet`：在 fresh authoritative surface 上正面回答 `needs_authoritative_triage` / `needs_contract_change` 是否进入 comparable surface；若仍 sparse，要把“无 comparable pair”落为 source-level truth，而不是停在旧 report 文案。
- 对应 `AUDIT-V19-execute-report-v19-ledger-mismatch`：回写 v19 正式 ledger，明确 `99e6d9b` 与 `6bb669c`。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 新增 `_assess_empty_relation_truth()`。
  - 放宽 `P2-G05`：当 fresh `candidate_coverage` 真实证明当前 authoritative surface 没有任何 reviewable candidate pair 时，不再阻断 `phase2` 持久化与 `phase3` 继续消费。
- `paper_claim_graph/phase3/cluster.py`
  - 把 `relation_count=0 && multi_paper_cluster=0` 明确投影为 `no_comparable_cross_paper_synthesis_in_authoritative_corpus`。
  - 新增 zero-pair rationale，避免 `0 relation` 被误报成已存在 linked synthesis。
- `docs/runs/2026-03-30-quality/execute-report-v19.md`
  - 回写真实 ledger：`99e6d9b` 为代码提交，`6bb669c` 为 v19 文档提交。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py" "paper_claim_graph/phase3/cluster.py" "paper_claim_graph/phase3/matrix.py" "paper_claim_graph/phase3/final_report.py" "paper_claim_graph/phase3/final_output.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/cli.py" "paper_claim_graph/phase3/cluster.py"`
- `./.venv/Scripts/python.exe -c "...fresh phase2 relation summary check..."`
- `./.venv/Scripts/python.exe -c "...triage overlap inspection..."`
- `./.venv/Scripts/python.exe -c "...fresh authority artifact summaries..."`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`

## 5. 本轮验证结果
- `phase1`：真实重跑成功，fresh `phase1f/final_claims.json` 已出现 authoritative metadata：
  - excluded category 汇总：`needs_authoritative_triage=5`、`needs_contract_change=3`、`safe_to_exclude_from_cross_paper=4`
  - 抽样核查的 excluded claims 均带 `relation_authority_explanation`
- `phase2`：
  - fresh authoritative surface 下 `candidate_pair_count=0`、`relation_count=0`
  - `candidate_coverage.paper_pairs` 三个 paper pair 全部 `selected_candidate_count=0`、`reviewable_candidate_count=0`
  - blocked reasons 真实落地为 `relation_authority_excluded` / `no_reviewable_domain_overlap`
  - 本轮没有把任何 `needs_authoritative_triage` claim 提升进 comparable surface，因为 fresh authoritative candidate coverage 没出现可审的 comparable pair，只证明当前 source surface 仍然不形成 cross-paper pair
- `phase3`：真实重跑成功
  - `run-status` => `status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`
  - `claim_clusters.json.summary` => `relation_count=0`、`linked_relation_count=0`、`multi_paper_cluster_ratio=0.0`
  - `claim_clusters.json` / `final-output.json` 的 `authoritative_surface.excluded_by_category` 已真实刷新为 `needs_contract_change=3`、`needs_authoritative_triage=5`、`safe_to_exclude_from_cross_paper=4`
  - `cross_paper_contract.status` => `no_comparable_cross_paper_synthesis_in_authoritative_corpus`
  - `cross_paper_contract.rationale` 已改为 source-level zero-pair truth：当前 authoritative inclusion + candidate seeding 后没有任何 reviewable cross-paper pair

## 6. 本轮 commit hash 与回退点说明
- 本轮代码提交：`9e8cb83` (`persist honest sparse phase2 outputs`)
- 本轮报告提交：本报告与 v19 ledger 修正由紧随其后的文档提交落地；主 agent handoff 以实际 hash 为准。
- 历史 ledger 修正：`99e6d9b` 是 v19 代码提交；`6bb669c` 是 v19 报告提交。
- 回退边界：回退到 `9e8cb83^` 可撤销本轮 phase2 zero-candidate persistence 与 phase3 zero-pair contract 改动；文档回退边界以本报告落地提交为准。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修了 diagnosis v16 的 **root_cause_1**：这次不是代码层重算表格，而是把 authoritative metadata 真实打进 fresh `phase1f` / DB / `phase3 authoritative_surface`。
- 修了 diagnosis v16 主路径里的 phase2/phase3 持久化断点：fresh authoritative surface 现在即使 `0 candidate pair / 0 relation`，也能继续写出可审计的 Phase2/Phase3 artifacts，而不是被 `P2-G05` 卡在旧快照上。
- 并行修了 diagnosis v16 的 **root_cause_3**：v19 ledger 已回写 `99e6d9b` 与 `6bb669c`。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- business blocker 仍在：fresh authoritative truth 现在不是 `6 x INDEPENDENT`，而是更上游地收敛成 `0 candidate pair / 0 relation / 0 linked cluster`；PRD §4 / §7 需要的 multi-paper claim surface 仍未形成。
- `needs_authoritative_triage` 现在已经进入 authoritative artifacts，但**没有**被提升进 comparable surface；fresh `candidate_coverage` 只证明当前 authoritative inclusion contract 仍过窄或跨论文主题确实完全不相交。
- 下一步应继续上推的不是 Phase3 文案，而是 `phase1d.final_claims` 的 authoritative inclusion/triage contract：要逐条决定哪些 relation-facing supplementary claims 允许进入 candidate seeding，哪些继续只保留在 triage/report surface。
