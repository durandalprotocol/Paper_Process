# execute-report-v9

## 1. 本轮输入需求 / PRD
- 用户要求：继续当前 quality execute 轮次，直接执行，不等待人工确认。
- PRD：`E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v2.md`
- 验收标准：`E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v3.md`、`E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality.md`
- 审计输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v8.md`
- 诊断主计划输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v5.md`

## 2. 本轮重点目标与对应输入来源
- 按 diagnosis v5 `step_1 -> step_4` 修 Phase1 semantic surface、Phase2 candidate seeding、Phase3 hard gate，并真实 rerun phase1/2/3。
- 并行关闭 diagnosis v5 `step_5`：在本报告中纠正 git 边界记账，明确代码提交与文档提交边界。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 给 `_project_final_claim()` 注入 cluster-level relation semantics。
  - 新增 `_build_cluster_relation_semantics()`，把 merged claim + member claims 的药物、outcome、topic、theme 聚合后再投影到 final claims。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 补强药物别名归一化（含 `dapaglifozin -> dapagliflozin`）。
  - 让 `extract_relation_semantics()` 产出更稳定的 `theme_bucket/topic_terms`，避免退化成 `among/after/according/analysis`。
  - 把 candidate seeding 从 final relation viability 中分层：新增 `explain_candidate_seed()`，让同领域可审查 pair 进入 Phase2，再由 relation 判断输出 `INDEPENDENT/AGREE/REFINE/...`。
- `paper_claim_graph/cli.py`
  - 把 `_evaluate_phase3_gate()` 改成 opportunity-aware：`no-semantic-links` / `independent-only` 不再对多论文 run 无条件 hard fail；只有存在 linked relations 却仍没有 multi-paper cluster 时才继续视为失败。

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/phase2/relation_resolution.py paper_claim_graph/cli.py`
- `./.venv/Scripts/python.exe -c "...build_claim_record / explain_candidate_seed / explain_relation_viability probe on refreshed artifacts..."`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...summarize refreshed relations/clusters/theme buckets/sample relations..."`

## 5. 本轮验证结果
- Phase1 semantic surface：已刷新并落盘。
  - `runs/.../graph/phase1/phase1d.json.generated_at=2026-03-31T12:26:28Z`
  - 刷新后 sampled final claims 不再出现 `among/after/according/analysis` 主题桶；`bad_theme_count=0`。
  - `860...:final:002` -> `theme_bucket=infection_outcomes`，`topic_terms=['heart_failure']`。
  - `860...:final:003` -> `theme_bucket=medication_adherence`，不再保留 `dapaglifozin` 脏别名。
  - `9e4...:final:005` -> `theme_bucket=quality_of_life`。
- Phase2 candidate seeding：已从 0 打开为非 0 的真实 reviewable surface。
  - probe：当前代码对同 run 的 eligible claims 重新计算得到 `candidate_seed_count=18`，`relation_viable_count=0`，说明“可审查候选”已与“最终可链接 relation”分层。
  - 真 rerun 后 `runs/.../graph/phase2/relations.json.generated_at=2026-03-31T12:41:24Z`。
  - `relations.json.summary={candidate_pair_count:13, relation_count:13, contradiction_count:0}`。
  - 13 条 relation 全为真实 `INDEPENDENT`，样例：
    - `860...:final:008 -> 9e4...:final:004`：同属 dapagliflozin/SGLT2 + heart-failure 语境，但 outcome 分别是 genital fungal infection vs 6MWT，故判 `INDEPENDENT`。
    - `860...:final:005 -> 9e4...:final:002`：同属 SGLT2 / heart-failure domain，但 outcome 分别是 infection+adherence vs cardiac_structure，故判 `INDEPENDENT`。
- Phase3 hard gate：已改为 honest no-overlap 可完成。
  - `runs/.../reports/phase3/clusters.json.generated_at=2026-03-31T12:43:04Z`。
  - `clusters.json.summary={relation_count:13, linked_relation_count:0, independent_relation_count:13, multi_paper_cluster_ratio:0.0, independent_only:true}`。
  - `run-status` 真实结果：`status=completed`、`blocked_after_phase=null`、`gate_failures=[]`。
  - 当前语料仍没有真实 multi-paper cluster，但现在是带证据的 `independent-only` 完成态，不再被 `P3-G01-no-semantic-links` 错层硬失败误伤。

## 6. 本轮 commit hash 与回退点说明
- 本轮代码提交：`b860dec` `repair relation seeding and no-overlap gating`
- 本轮代码回退点：`4e7ac86`（进入本轮前的 `HEAD`，也是上一轮 execute 文档提交）
- 本轮最后一个“上一代码提交”边界：`05897a4`（进入本轮前最近的代码提交）
- 本报告写作时仓库代码边界含义：
  - `last code commit = b860dec`
  - `rollback point for this execute code round = 4e7ac86`
  - 本报告随后若产生文档提交，应与 `b860dec` 明确区分，不把文档提交冒充代码回退点。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1：final-claim semantic surface 丢失 cluster/topic 语义。
  - 已修：final claims 继承 cluster-level 药物/outcome/topic/theme surface。
  - 预期消除：`among/after/according/analysis` 这类噪声桶；药物别名碎片化。
- root_cause_2：Phase2 把候选生成和最终 relation eligibility 混成一层。
  - 已修：先保留 reviewable candidate，再输出真实 `INDEPENDENT/AGREE/REFINE/...`。
  - 预期消除：`candidate_pair_count=0 / relation_count=0` 的早筛空图症状。
- root_cause_3：Phase3 把 honest no-overlap 当成 pipeline failure。
  - 已修：多论文但无真实 link opportunity / 仅 independent-only 时不再无条件 hard fail。
  - 预期消除：`P3-G01-no-semantic-links` 对 honest no-overlap run 的误阻断。
- root_cause_4：git 边界记账不清。
  - 已修：本报告显式区分当前代码提交、进入本轮前 HEAD、进入本轮前最后代码提交、以及文档提交边界。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 当前真实产物仍是 `independent-only`：`linked_relation_count=0`、`multi_paper_cluster_ratio=0.0`。这不再是“零候选/零关系”缺陷，但 audit 仍需核查这是否与当前 3 篇语料的真实语义边界一致。
- Phase1 paper-level route 仍明显 degraded（多次 provider JSON / connection error），虽然未阻断本轮 Phase1/2/3 闭环，但仍可能压缩可形成真实 cross-paper overlap 的语义面。
- 仍有少量 theme bucket 偏弱（例如 `efficacy`、`advantage`），它们已不再是 diagnosis v5 点名的噪声桶，但后续若 audit 认为还需更稳定主题面，需继续收敛。
