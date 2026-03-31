# execute-report-v19

## 1. 本轮输入需求 / PRD
- 用户强制输入：先读 `diagnosis-report-v15.md`，按 `step_1 -> step_2 -> step_4 -> step_5` 收口；只有 Step1 发现 concrete missed-authoritative-claim 时才允许回到 Phase1F inclusion 扩面。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v18.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v18.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v15.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-V18-authoritative-output-still-fails-prd-cross-paper-goal`：
  - 先澄清 `Phase1F authoritative surface vs full FinalClaims surface` contract。
  - 再把 Phase3/report contract 升级为可解释 `no comparable cross-paper synthesis exists in current authoritative corpus`。
- 对应 `AUDIT-V18-execute-report-commit-ledger-mismatch`：补齐 `execute-report-v18` 的 `35f364d` / `b57da4f` ledger。
- 依 diagnosis v15：本轮结论落在 **C**，其中 **A 是主阻断，本轮用 contract 方案处理；B 仍是已澄清但未证实为 missed-authoritative-claim 的上游风险**。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 抽出 `SUPPLEMENTARY_RELATION_METHODS`。
  - 新增 `_build_relation_authority_metadata()`，把 supplementary-route FinalClaims 细分为：
    - `safe_to_exclude_from_cross_paper`
    - `needs_authoritative_triage`
    - `needs_contract_change`
- `paper_claim_graph/phase2/relation_resolution.py`
  - 把 `relation_authority_category` / `relation_authority_explanation` 带入 Phase2 claim record，供下游 contract 使用。
- `paper_claim_graph/phase3/cluster.py`
  - 新增 authoritative surface summary。
  - 为每个 `ABSENT` paper 生成显式 absence rationale：
    - `disjoint_outcomes`
    - `drug_only_without_outcome_alignment`
    - `excluded_claims_outside_authoritative_surface`
    - `no_comparable_cross_paper_surface`
  - 新增 `cross_paper_contract.status/rationale`，把 honest sparse authoritative reality 显式化。
- `paper_claim_graph/phase3/matrix.py`
  - matrix 单元格从 `--` 改为 `ABSENT[reason-code]`，不再把 absence 伪装成空白。
- `paper_claim_graph/phase3/final_report.py`
  - 新增 `Authoritative Cross-Paper Status` 章节。
  - cluster 段落显式展示 absence reason、nearby authoritative example、nearby excluded claims。
- `paper_claim_graph/phase3/final_output.py`
  - 导出 `authoritative_surface` 与 `cross_paper_contract`，让 PRD-facing final output 能说明 why no synthesis exists。
- `docs/runs/2026-03-30-quality/execute-report-v18.md`
  - 补齐 v18 ledger：`35f364d` 与 `b57da4f`。

## 4. authoritative inclusion mapping（paper-2 / paper-3 全量 excluded claims）

| paper | claim_id | claim_type | section | 分类 | 结论 |
|---|---|---|---|---|---|
| paper-2 | `final:001` | limitation | DISCUSSION | `safe_to_exclude_from_cross_paper` | 引用型 LVMi 背景/限制信息，不是当前 authoritative cross-paper synthesis unit。 |
| paper-2 | `final:003` | gap | DISCUSSION | `safe_to_exclude_from_cross_paper` | LV-GLS 在 CKD/kidney failure 的 knowledge gap，属于研究缺口，不是当前可合成跨论文结论。 |
| paper-2 | `final:004` | limitation | DISCUSSION | `safe_to_exclude_from_cross_paper` | ongoing trial 设计限制说明，不是 authoritative relation claim。 |
| paper-2 | `final:005` | limitation | DISCUSSION | `safe_to_exclude_from_cross_paper` | preclinical / cited-source / validation-needed 限制性叙述，不应直接进当前 authoritative synthesis。 |
| paper-2 | `final:006` | limitation | DISCUSSION | `safe_to_exclude_from_cross_paper` | prior mixed-LVMi literature 背景说明，属于限制/背景面。 |
| paper-3 | `final:002` | comparison | ABSTRACT | `needs_authoritative_triage` | 属于 PRD-facing relation claim，但当前是 supplementary route；应保持不扩 Phase2 surface，同时显式纳入 authoritative triage 风险面。 |
| paper-3 | `final:009` | safety | ABSTRACT | `needs_authoritative_triage` | 属于 PRD-facing safety relation claim，但当前是 supplementary route；需要 triage，而不是静默当作 matrix 空洞。 |
| paper-3 | `final:010` | epidemiological | ABSTRACT | `needs_contract_change` | 是 report-worthy 总结/解释性 claim，不应直接视作 authoritative relation unit；需要由 report contract 显式解释其 absence。 |

补充核对：
- 直接脚本检查这 8 条 excluded claim 的 `shared_anchor_match_count` 全部为 `0`。
- 结论：**本轮仍未发现 concrete missed-authoritative-claim**，因此按 diagnosis v15 保持 **不扩 Phase2 authoritative surface**。

## 5. 本轮实际运行的真实命令
- `git status --short`
- `git log --oneline -8`
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py" "paper_claim_graph/phase3/cluster.py" "paper_claim_graph/phase3/matrix.py" "paper_claim_graph/phase3/final_report.py" "paper_claim_graph/phase3/final_output.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...authoritative inclusion mapping audit..."`
- `./.venv/Scripts/python.exe -c "...excluded claims shared-anchor match audit..."`

## 6. 本轮验证结果
- compileall：通过。
- fresh authoritative rerun：通过。
  - `run-status` => `status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
  - `cross_paper_contract_status` => `no_comparable_cross_paper_synthesis_in_authoritative_corpus`。
  - `claim_clusters.json.summary` => `relation_count=6`、`linked_relation_count=0`、`independent_only=true`、`multi_paper_cluster_ratio=0.0`。
- fresh report contract：通过。
  - `comparison_matrix.txt` 不再是单纯 `✓ + --`，而是显式 `ABSENT[disjoint-outcomes]` / `ABSENT[no-comparable-cross-paper-surface]`。
  - `final_report.txt` 新增 `Authoritative Cross-Paper Status`，明确写出当前 authoritative corpus 没有可合成跨论文簇。
  - cluster section 现在能直接解释 absent paper 是因为 `disjoint_outcomes` 还是因为 `no_comparable_cross_paper_surface`。
- inclusion mapping audit：
  - paper-2 excluded claims：`5 x safe_to_exclude_from_cross_paper`
  - paper-3 excluded claims：`2 x needs_authoritative_triage`、`1 x needs_contract_change`
  - shared-anchor cross-paper match：`8 / 8 = 0`

## 7. 本轮 commit hash 与回退点说明
- 代码 / contract 提交：`99e6d9b` (`clarify authoritative absence contract`)
- 报告与 ledger 定稿：本报告与 `execute-report-v18` ledger 修正将在下一提交落地；主 agent handoff 会同时给出最终文档提交 hash。
- 回退边界：回退到 `99e6d9b^` 可完整撤销本轮 authoritative absence contract 与 Phase3 absence rationale 改动。

## 8. 本轮修了哪些根因、预期会消除哪些下游症状
- 修的是 diagnosis v15 的 **root_cause_1（主业务阻断）**：
  - truthful sparse authoritative payload 以前只能表现成 paper-local dump；
  - 现在 report / matrix / final-output 会显式声明 `no comparable cross-paper synthesis exists in current authoritative corpus`。
- 同时显式治理了 diagnosis v15 的 **root_cause_2（上游 contract 风险）**：
  - 不再把 `relation_authority_included=false` 简化成单一 `supplementary_extraction_method`；
  - 至少在 execute 代码与本轮 mapping 里把 excluded claims 区分成 `safe` / `triage` / `contract_change` 三类。
- 并行修复 diagnosis v15 的 **root_cause_3**：
  - `execute-report-v18` 已补记 `35f364d` 与 `b57da4f`。

## 9. 本轮仍未解决的问题 / 风险 / 缺口
- 当前 authoritative rerun 仍是 `6 x INDEPENDENT / 0 linked relation / 0 multi-paper cluster`；本轮没有把语义事实改成多论文聚合。
- 本轮**没有重跑 Phase1**，因此 fresh `phase3 authoritative_surface.excluded_by_category` 仍沿用旧快照只显示 `safe_to_exclude_from_cross_paper`；最终三分类结论来自我对 fresh `phase1f/final_claims.json` 的直接核查脚本与本轮新 contract 逻辑，而不是来自重投影后的 Phase1 artifact。
- 因为仍无 concrete missed-authoritative-claim，本轮故意没有扩大 authoritative Phase2 surface；audit 下一轮若要求把三分类直接写回 fresh Phase1/Phase3 snapshot，需要单独重跑上游投影。
