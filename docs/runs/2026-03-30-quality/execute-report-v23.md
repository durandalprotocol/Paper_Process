# execute-report-v23

## 1. 本轮输入需求 / PRD
- 用户要求：按 `diagnosis-report-v19.md` 的 `step_1 -> step_5` 执行；先锁定 authoritative snapshot，再把 execute accounting / claim mapping 改为直接绑定当前 artifact；即使 anchoring 修好，也必须承认 PRD cross-paper goal 仍 blocked。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v22.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v22.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v19.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-V22-execute-report-not-anchored-to-reproducible-fresh-rerun`：先验证同入口 rerun 是否还会改写 authoritative surface，再把本轮正式结论绑定到单次 snapshot。
- 对应 `AUDIT-V22-target-claim-mapping-in-v22-does-not-match-fresh-artifacts`：不再手写 mapping；新增 `authoritative-snapshot` 导出，直接从 `final_claims.json / cross_paper_relations.json / claim_clusters.json / final-output.json` 生成 counts 与点名 claim mapping。
- 对应 `AUDIT-V22-prd-cross-paper-goal-still-unmet`：把 reproducibility/accounting 结论与 business truth 结论拆开写；不把 report 锚定修复包装成 PRD 通过。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 为 `phase1 / phase2 / phase3` 增加 completed-phase resume reuse；默认同入口 rerun 不再重跑 live L1，而是复用已完成 snapshot；显式 `--force` 才允许重算。
  - 新增 `authoritative-snapshot` CLI，直接导出当前 authoritative snapshot 的 counts、paper-pair blocked reasons、claim-level mapping。
  - 给 `phase1f/final_claims.json` 补写 `generated_at / authority`，让 snapshot 绑定可直接落到 artifact。
- `docs/runs/2026-03-30-quality/authoritative-snapshot-v23.json`
  - 本轮绑定的 authoritative snapshot 证据文件。
- `docs/runs/2026-03-30-quality/execute-report-v23.md`
  - 本轮正式执行报告。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git rev-parse --short HEAD`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...artifact summary with target presence..."`
- `./.venv/Scripts/python.exe -m py_compile "paper_claim_graph/cli.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --force && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --force && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --force && ./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli authoritative-snapshot --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --claim-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826:final:004 --claim-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826:final:005 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:001 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:002 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:009 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:010`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli authoritative-snapshot --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --claim-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826:final:004 --claim-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826:final:005 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:001 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:002 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:009 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:010 --output docs/runs/2026-03-30-quality/authoritative-snapshot-v23.json`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`

## 5. 本轮验证结果

### 5.1 step_1 / step_4：先验证 rerun 漂移，再修 snapshot 锁定
- 我先按旧入口真实 rerun 一次，直接读到的 authoritative summary 是：`final_claim_count=23`、`needs_authoritative_triage=3`、`needs_contract_change=3`、`safe_to_exclude_from_cross_paper=2`、`candidate_pair_count=0`、`cluster_count=23`。
- 这说明 diagnosis-v19 指出的 drift 仍真实存在；同一 `run_id` 的 fresh rerun 会改写 authoritative surface。
- 因此我进入 diagnosis-v19 `step_4`，修 `cli.py`：completed phase 默认 resume reuse，只有显式 `--force` 才允许重算 live Phase1/2/3。

### 5.2 本轮绑定的 authoritative snapshot
- 本轮正式绑定文件：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\authoritative-snapshot-v23.json`
- 绑定时间：
  - `run_manifest.updated_at = 2026-04-01T00:28:40Z`
  - `phase2.generated_at = 2026-04-01T00:28:39Z`
  - `phase3.generated_at = 2026-04-01T00:28:40Z`
  - `final_output.generated_at = 2026-04-01T00:28:40Z`
- 绑定 counts：
  - `final_claim_count=27`
  - `authoritative_included=17`
  - `needs_authoritative_triage=3`
  - `needs_contract_change=3`
  - `safe_to_exclude_from_cross_paper=4`
  - `candidate_pair_count=0`
  - `relation_count=0`
  - `cluster_count=27`
  - `linked_relation_count=0`
  - `multi_paper_cluster_ratio=0.0`

### 5.3 同入口 rerun 稳定性结论
- 修后我再次用**同入口、不带 `--force`** 连续执行 `phase1 -> phase2 -> phase3`。
- 三个 phase 都返回 `resume_skip`，并且随后导出的 `authoritative-snapshot-v23.json` 与修后 force 生成的 snapshot 完全一致：`generated_at`、counts、claim mapping 都没有变化。
- 本轮结论：**默认同入口 rerun 的 authoritative snapshot 已锁定；强制重算 (`--force`) 仍会触发 live L1 重建，不应和当前 authoritative snapshot 混为一谈。**

### 5.4 step_2：claim mapping 改为直接由 artifact 生成
- 当前正式 mapping 以 `authoritative-snapshot-v23.json` 为准：
  - `9e4e...:final:004` = `excluded / safe_to_exclude_from_cross_paper`；blocked example 仅存在于 `8600↔9e4e` 的 `relation_authority_excluded`。
  - `9e4e...:final:005` = `excluded / safe_to_exclude_from_cross_paper`；没有 selected relation，也没有 blocked example 留样。
  - `d9d5...:final:001` = `authoritative_included`；只在当前 artifact 中留下 `no_reviewable_domain_overlap` / `relation_authority_excluded` blocked evidence，没有 selected pair。
  - `d9d5...:final:002` = `triage_reviewable / needs_authoritative_triage`；blocked evidence 为 `no_reviewable_domain_overlap`，没有 selected pair。
  - `d9d5...:final:009` = `triage_reviewable / needs_authoritative_triage`；`selected_relation_count=0`、`blocked_example_count=0`。
  - `d9d5...:final:010` = `excluded / needs_contract_change`；在 `8600↔d9d5` 与 `9e4e↔d9d5` 中都只留下 `relation_authority_excluded` blocked evidence。
- 本轮没有发现 concrete false-negative pair；因此我没有改 `paper_claim_graph/phase2/relation_resolution.py` 或 `paper_claim_graph/phase3/cluster.py`。

## 6. 本轮 commit hash 与回退点说明
- 本轮自然边界：1 组提交，包含 snapshot 锁定机制、authoritative snapshot 导出、v23 正式报告。
- 回退边界：回退本轮 commit 会同时撤销 `cli.py` 的 resume/authoritative-snapshot 改动，以及 `authoritative-snapshot-v23.json` / `execute-report-v23.md`。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修了 diagnosis-v19 `root_cause_1` 的 execute 侧主链问题：同一 `run_id` 默认 rerun 不再覆盖已完成 authoritative snapshot。
- 修了 diagnosis-v19 `root_cause_2`：正式 execute accounting / claim mapping 现在由 `authoritative-snapshot` 直接从当前 artifact 生成，不再手工口述。
- 预期消除的下游症状：
  - 下一轮 audit 可以直接复核 `authoritative-snapshot-v23.json`，不需要绕过 execute 报告重建 mapping。
  - 同入口 rerun 不会再把 execute 绑定的 snapshot 立刻改写掉。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- **reproducibility/accounting 结论**：对默认同入口 rerun，已修复；当前正式报告已经绑定可复核 snapshot。
- **business truth 结论**：仍 blocked。当前 authoritative snapshot 仍然是 `0 candidate pairs / 0 relations / 0 linked relation / 0 multi-paper cluster`，`cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`；PRD §4 / §7 仍未满足。
- 我本轮明确看到了 force 重算前后 snapshot 漂移（同一 run 先出现 `23` claims，修后 force snapshot 变成 `27` claims）。本轮用 resume-snapshot contract 把 execute truth 锁住了，但 live L1 强制重算本身仍非稳定 authoritative source。
- 当前没有任何 concrete false-negative pair 证据；在这个证据面下继续修改 Phase2/Phase3 业务逻辑会偏离 diagnosis-v19 主链。
