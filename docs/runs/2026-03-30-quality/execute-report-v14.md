# execute-report-v14

## 1. 本轮输入需求 / PRD
- 用户要求：继续自动推进；文件树/输出树必须按 PRD 对齐。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 直接输入：`execute-report-v13.md` / `audit-report-v13.md` / `diagnosis-report-v10.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- diagnosis v10 step1：把 authoritative entity surface 收口到 Storage PRD enum，并在 final-output/schema 强校验。
- diagnosis v10 step2/3：稳定 Phase1->Phase2 relation-semantics authority boundary，并把 Phase2 candidate coverage / hub bias 显式暴露出来。
- diagnosis v10 step4/5：重建 Phase3 provenance contract，并把 independent-only 从 warning 升级为 gate failure。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/controlled_enums.py`
  - 新增 `normalize_entity_type()` 与允许枚举常量。
- `paper_claim_graph/phase1/extract_entities.py`
  - authoritative entity producer 直接改为只输出 `drug|drug_class|outcome|population`；旧 `Intervention/Metric/Comparator/Concept/Design` 不再落 authoritative surface。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 删除 final-entity projection 的 `Concept` fallback，避免 Phase1 下游重新注入非法 enum。
- `paper_claim_graph/phase2/relation_resolution.py`
  - Phase2 candidate pair 直接按 pair authority 收口，不再做 per-claim top-k 截断。
  - 新增 `candidate_coverage`，把各 paper-pair 的 reviewable/blocked 证据、target coverage 暴露到 authoritative artifact。
  - 放宽 shared-drug 低相似度阈值，减少 8 条单 hub 退化。
- `paper_claim_graph/phase3/cluster.py`
  - cluster / singleton payload 保留 per-paper provenance：`source_type`、`source_id`、`section_id`、`chunk_id`、`precise_location`、`datapoints`。
- `paper_claim_graph/phase3/final_output.py`
  - final-output 写出前强制 normalize / reject 非法 `entity_type`。
- `paper_claim_graph/phase3/final_report.py`
  - `final_report.txt` 与 section body 输出 PRD 要求的 datapoints + provenance 字段。
- `paper_claim_graph/cli.py`
  - `report_sections/*.txt` 改为导出完整 structured section。
  - Phase3 gate 新增 provenance 检查，并把 `independent_only` 升级为 hard failure。
- `schemas/phase3-final-output.schema.json`
  - `entities[*].entity_type` 改为强枚举校验。

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/controlled_enums.py paper_claim_graph/phase1/extract_entities.py paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/phase2/relation_resolution.py paper_claim_graph/phase3/cluster.py paper_claim_graph/phase3/final_output.py paper_claim_graph/phase3/final_report.py paper_claim_graph/cli.py`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --phase1-timeout-sec 180 --timeout-per-call-sec 120 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --relation-timeout-sec 120 --feedback-timeout-sec 120 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --report-timeout-sec 120`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --phase1-timeout-sec 180 --timeout-per-call-sec 120 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --relation-timeout-sec 120 --feedback-timeout-sec 120 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --report-timeout-sec 120`
- `./.venv/Scripts/python.exe -c "import json, pathlib; p=pathlib.Path('E:/Workspace/LLM_process/runs/26aae9f0-0558-4598-920e-fcfaff352f1a/reports/phase3/final-output.json'); data=json.loads(p.read_text(encoding='utf-8')); bad=sorted({e.get('entity_type') for e in data.get('entities',[]) if e.get('entity_type') not in {'drug','drug_class','outcome','population'}}); print('bad_entity_types', bad); print('entity_count', len(data.get('entities',[])))"`
- `./.venv/Scripts/python.exe -c "import json, pathlib; p=pathlib.Path('E:/Workspace/LLM_process/runs/26aae9f0-0558-4598-920e-fcfaff352f1a/graph/phase2/relations.json'); data=json.loads(p.read_text(encoding='utf-8')); print('candidate_pair_count', data['summary']['candidate_pair_count']); print('relation_count', data['summary']['relation_count']); print('paper_pairs', data.get('candidate_coverage',{}).get('paper_pairs')); print('selected_target_claim_counts', data.get('candidate_coverage',{}).get('selected_target_claim_counts'))"`

## 5. 本轮验证结果
- `final-output.json` 当前 `bad_entity_types=[]`，`entity_type` 非法值已清零；schema 已改为强枚举。
- `final_report.txt` 与 `phase3/report_sections/section_13.txt` 当前都包含 `Data points` + `Provenance: source_type / source_id / precise_location`。
- Phase3 gate 现在不会再把 provenance-missing / independent-only 静默当 completed-good；两次真实 rerun 都在 Phase3 以 `P3-G01-independent-only` 明确失败。
- relation coverage 面比 audit-v13 的 8 条单 target 好一些：当前 authoritative `candidate_pair_count=24`、`relation_count=24`，不再只有一个 target claim，`selected_target_claim_counts` 分布到 `9e4e...:final:002/003/007` 以及 8 个 source-side claims。
- 但关键 blocker 仍未完全收敛：
  - 同代码同 run 连续 rerun 仍漂移：第一次真实 rerun `relation_count=18`，第二次真实 rerun `relation_count=24`。
  - 第三篇论文仍未进入 reviewable relation surface；`candidate_coverage.paper_pairs` 明确记录 `8600... <-> d9d5...` 为 `reviewable_candidate_count=0`、`blocked_reasons.no_reviewable_domain_overlap=108`，`9e4e... <-> d9d5...` 为 `reviewable_candidate_count=0`、`blocked_reasons.no_reviewable_domain_overlap=63`。

## 6. 本轮 commit hash 与回退点说明
- 代码提交：待提交。
- 报告提交：待提交。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1：entity authority 已在 Phase1 producer 收口，Phase3/schema 也会拒绝非法 enum；预期消除 final-output 非法 `entity_type`。
- root_cause_3：Phase3 report/section contract 已保留并渲染 provenance；预期消除 final_report / report_sections 缺 provenance 的 blocker。
- root_cause_2（部分）：Phase2 不再做 per-claim top-k 截断，candidate coverage 与 blocked reasons 已进入 authoritative artifact；预期让后续 audit 能直接定位 third-paper 缺席与 hub bias 证据，而不是只看到下游症状。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- rerun 稳定性仍未达标：两次真实 rerun 的 relation_count 仍有 18 -> 24 漂移。
- 第三篇论文仍未进入 relation surface；当前只能证明它是被 seeding boundary 全量挡掉，不能证明这是最终正确语义。
- 当前 24 条关系仍全部为 `INDEPENDENT`，所以新的 hard gate 会阻断 Phase3；这是刻意收紧 gate，不是最终质量通过。
