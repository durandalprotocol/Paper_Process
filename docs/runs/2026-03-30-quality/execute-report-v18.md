# execute-report-v18

## 1. 本轮输入需求 / PRD
- 用户强制输入：先读 `diagnosis-report-v14.md`，按 `step_1 -> step_2 -> step_4` 执行；只有 triage 发现真实漏配时才回到 Phase2 authority inclusion。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v17.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v17.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v14.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-V17-authoritative-run-still-blocked-at-phase3-independent-only`：先判定当前 `independent-only` 是否 honest sparse，再决定改 gate 还是改 Phase2。
- 对应 `AUDIT-V17-authoritative-cross-paper-synthesis-still-fails-prd`：核对 paper-2 / paper-3 全部 `relation_authority_included=false` claim，确认是否真有 same-outcome / same-question 漏配。
- 依 diagnosis v14：本轮不再改 Phase3 wording/export，只改 Phase3 acceptance semantics。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 给 `_evaluate_phase3_gate()` 增加 `relations` 输入。
  - 新增 independent-only truth assessment：只有在 `candidate_coverage` 缺失、`selected_target_claim_counts` 缺失、`selected_examples` 缺失、relation 非法、`suspicious_independent`、或 live suggestion 不支持 `INDEPENDENT` 时，才继续失败 `P3-G01-independent-only`。
  - 对当前这类有完整 candidate coverage、6 条 relation 全带合法 viability 原因、且 live suggestion 同样判独立的 run，仅降为 warning：`P3-G01-honest-sparse-independent-only`。
  - `run_phase3()` 改为把 `relations` 传进 gate。

## 4. truth triage（paper-2 / paper-3 excluded claims）

| paper | excluded claims | triage | 直接结论 |
|---|---:|---|---|
| paper-2 (`9e4...`) | `final:001/003/004/005/006` | 全部 `safe-to-ignore` | 没有任何一条与其他 authoritative paper 形成 same-outcome pair；`final:003/006` 虽与 paper-1 共享 `SGLT2/heart_failure` surface，但 outcome 是 `cardiac_structure`，不是当前 authoritative corpus 中可比较的问题。 |
| paper-3 (`d9d...`) | `final:002/009/010` | 全部 `safe-to-ignore` | 全部仍是 `stroke/antiplatelet/bleeding/insulin_resistance` 语义面，和 paper-1 / paper-2 authoritative claims 无 same-outcome、same-question pair。 |

补充核对：当前 6 条已审 relation 仍全部是 honest `disjoint_outcomes`，不是 heuristic 假阴性；`classification_basis.seed.viability.blocked_reason` 均为 `disjoint_outcomes`，live L2 suggestion 也全部继续给 `INDEPENDENT`。

## 5. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -c "...final_claims exclusion triage..."`
- `./.venv/Scripts/python.exe -c "...same-outcome match check for excluded claims..."`
- `./.venv/Scripts/python.exe -m compileall "paper_claim_graph/cli.py"`
- `./.venv/Scripts/python.exe -c "..._evaluate_phase3_gate() current vs missing-candidate-coverage check..."`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`

## 6. 本轮验证结果
- triage 结果：paper-2 / paper-3 被排除 claims 中，没有发现任何 `missed-comparable-candidate`。
- gate 自检结果：
  - 当前真实 authoritative artifacts -> `passed=True`，warning=`P3-G01-honest-sparse-independent-only`。
  - 人工移除 `candidate_coverage` 再评估 -> 重新失败 `P3-G01-independent-only`，说明保护能力仍在。
- authoritative rerun：
  - `phase2` 成功；`relations.json.summary.relation_counts={"INDEPENDENT": 6}`，`candidate_pair_count=6`。
  - `phase3` 成功；`claim_clusters.json.summary.independent_only=true`、`linked_relation_count=0`、`multi_paper_cluster_ratio=0.0`。
  - `run-status` 返回 `status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
  - `run_manifest.json` 的 phase3 gate 已记录 `warnings=["P3-G01-honest-sparse-independent-only"]`、`independent_only_honest_sparse=true`。

## 7. 本轮 commit hash 与回退点说明
- 代码提交：`35f364d` (`accept honest sparse phase3 runs`)
- 报告定稿提交：`b57da4f` (`finalize execute report v18`)
- 回退边界：回退到 `35f364d^` 可完整撤销 honest-sparse `P3-G01` gate 语义调整。

## 8. 本轮修了哪些根因、预期会消除哪些下游症状
- 修的是 diagnosis v14 `root_cause_3`：原 gate 把“真实独立且证据链完整”的稀疏 authoritative run 一律当失败。
- 预期消除的下游症状：
  - authoritative run 不再因为 honest sparse `independent_only` 卡死在 phase3；
  - audit 可直接基于 fresh、非 blocked 的 authoritative artifacts 继续审查，而不是被 acceptance boundary 假阻断。

## 9. 本轮仍未解决的问题 / 风险 / 缺口
- cross-paper payload 仍然是 `6 x INDEPENDENT / 0 linked relation / 0 multi-paper cluster`；这次修的是 acceptance boundary，不是把语义事实改成多论文聚合。
- PRD 的最终充分性仍需下一轮 audit 重新判断：当前 run 已不再 blocked，但 authoritative truth 依旧稀疏，audit 仍可能继续质疑“当前 authoritative corpus 是否足以满足 PRD §4 / §7 的业务目标”。
