# execute-report-v21

> Correction on 2026-04-01: this report's section 5 business accounting was invalidated by a fresh rerun after commit `1f274ab`. The current authoritative execute conclusion is `execute-report-v22.md`; do not use v21 section 5 as the fresh business truth.

## 1. 本轮输入需求 / PRD
- 用户强制输入：直接按 `diagnosis-report-v17.md` 的 `step_1 -> step_5` 执行，重点收口 `AUDIT-V20-business-prd-cross-paper-goal-still-unmet` 与 `AUDIT-V20-execute-report-v20-artifact-and-ledger-mismatch`。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v20.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v20.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v17.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-V20-business-prd-cross-paper-goal-still-unmet`：按 diagnosis v17 重构 `needs_authoritative_triage` contract，并让 Phase2 真实消费 triage lane，区分“contract 过窄”与“题域真的不相交”。
- 对应 diagnosis v17 `step_1 ~ step_4`：必须对三条重点 triage claims 给出 fresh authoritative downstream outcome，并对三组 paper pair 收敛成可审计 verdict。
- 对应 `AUDIT-V20-execute-report-v20-artifact-and-ledger-mismatch` / diagnosis v17 `step_5`：回写 `execute-report-v20.md` 的 fresh artifact 统计与 `a11fa9a` ledger 锚定。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 重构 `_build_relation_authority_metadata()`：新增 `relation_authority_lane`、`relation_authority_phase2_reviewable`。
  - `needs_authoritative_triage` 不再只是 visible label，而是显式标记为 `triage_reviewable` lane。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 修改 `claim_is_eligible_for_cross_paper()`：允许 `triage_reviewable` claim 进入 Phase2 candidate seeding / blocked-reason audit。
  - `build_claim_record()`、`_pair_audit_surface()` 写出 authority lane / category，便于 fresh artifacts 审计 triage lane 是否真实被消费。
- `paper_claim_graph/phase3/cluster.py`
  - 在 authoritative surface summary 中补充 `excluded_by_lane`，并把 lane 写进 excluded claim mapping，便于 Phase3 artifact 审计 triage lane 与真正排除的区分。
- `docs/runs/2026-03-30-quality/execute-report-v20.md`
  - 把 fresh authoritative artifact 统计修正为 `3/3/5`，并把 `a11fa9a` 写成已落地的 v20 报告提交。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git rev-parse --short HEAD`
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py"`
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/phase3/cluster.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...fresh authority metadata summary..."`
- `./.venv/Scripts/python.exe -c "...fresh phase2 coverage summary..."`
- `./.venv/Scripts/python.exe -c "...fresh phase3 contract summary..."`
- `./.venv/Scripts/python.exe -c "...targeted triage claim outcomes..."`
- `./.venv/Scripts/python.exe -c "...paper-pair blocked examples..."`

## 5. 本轮验证结果
- `run-status`：`status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
- fresh `phase1f/final_claims.json`：
  - `excluded_by_category` = `needs_authoritative_triage=3`、`needs_contract_change=3`、`safe_to_exclude_from_cross_paper=5`。
  - `9e4e...:final:004` 与 `d9d5...:final:009` 已从旧的“visible but included=false”变成 `relation_authority_lane=triage_reviewable`、`relation_authority_phase2_reviewable=true`，真实进入 Phase2 comparable / blocked-reason 链路。
  - `9e4e...:final:001` 在 fresh rerun 中被重分类为 `claim_type=limitation`，因此不再属于 triage lane，而是收敛为 `safe_to_exclude_from_cross_paper` / `relation_authority_lane=excluded`。
- fresh `phase2/cross_paper_relations.json`：
  - `candidate_pair_count=0`、`relation_count=0`，但 `9e4e...:final:004` 与 `d9d5...:final:009` 已不再只停留在 eligibility exclusion；相关 pair 出现了 `no_reviewable_domain_overlap`，证明 triage lane 已被真实消费。
  - 三组 paper pair 最终 verdict：
    - `8600... <-> 9e4e...`：**domain-disjoint**。`relation_authority_excluded=62` 主要来自 `9e4e...` 的非 triage excluded claims；`no_reviewable_domain_overlap=10` 已覆盖 `8600...:final:001 <-> 9e4e...:final:004`，说明 triage lane 打开后仍无可审候选。
    - `9e4e... <-> d9d5...`：**domain-disjoint**。`no_reviewable_domain_overlap=9` 的示例已是 `9e4e...:final:004 <-> d9d5...:final:001`，双方都在 triage lane，但 shared drugs / anchors / topics 仍为空。
    - `8600... <-> d9d5...`：**domain-disjoint**。`no_reviewable_domain_overlap=90`，示例显示 `8600...:final:001` 与 `d9d5...` triage lane claim 在 theme / anchors / topics 上都不相交；这条 pair 继续印证 diagnosis v17 的 root_cause_2。
- fresh `phase3/claim_clusters.json`：
  - `summary` 仍为 `relation_count=0`、`linked_relation_count=0`、`multi_paper_cluster_ratio=0.0`、`cluster_count=28`。
  - `authoritative_surface.excluded_by_lane` = `excluded=8`、`triage_reviewable=3`，说明 triage lane 已单独落入 fresh authoritative artifacts。
  - `cross_paper_contract.status` 仍是 `no_comparable_cross_paper_synthesis_in_authoritative_corpus`，且这次是“triage lane 已打开但仍真实不相交”的 zero-pair truth，不再只是 eligibility 层整体挡掉。

## 6. 本轮 commit hash 与回退点说明
- 本轮代码提交：`8dcca31` (`open authoritative triage lane`)。
- 本报告提交：由紧随其后的文档提交落地；主 agent 交接以实际 report commit hash 为准。
- 回退边界：回退到 `8dcca31^` 可撤销 authoritative triage lane contract、Phase2 triage consumption、Phase3 lane summary 与 `execute-report-v20` 修正；本报告回退边界以其落地提交为准。
- 历史锚点：`a11fa9a` 是已落地的 `execute-report-v20` 提交，不再写成未来时。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修了 diagnosis v17 的 **root_cause_1**：`needs_authoritative_triage` 不再只是 artifact visibility，而是进入可消费的 `triage_reviewable` contract，并被 Phase2 真实消费。
- 修了 diagnosis v17 的 **root_cause_3**：`execute-report-v20` 已按 fresh authoritative artifacts 与真实 git 落点回写，消除 `3/5/4` 与未来时 ledger 的记账漂移。
- 预期消除的下游症状：下一轮 audit 不应再把 triage claims 视为“仍在 eligibility 层整体挡掉”，也不应再把 v20 ledger / artifact 统计视为不可信。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- business blocker 仍在：即使 triage lane 已打开，三组 paper pair 仍未形成任何 reviewable / selected candidate pair，当前论文集仍未满足 PRD §4 / §7 所需 cross-paper overlap。
- `9e4e...:final:001` 在 fresh rerun 中已经不是 triage claim，而是 limitation claim；这说明 triage 清单会受 fresh Phase1 wording / type 变化影响，audit 需要以 fresh artifact 而不是旧 claim 分类为准。
- 目前最终 verdict 已收敛为“当前 authoritative corpus 在 triage lane 打开后仍然 domain-disjoint”，但这不等于 PRD 已满足，只是把阻断点从 contract 假阴性收敛成输入论文集合缺少可比较主题这一真实业务缺口。
