# execute-report-v2

## 1. 本轮输入需求 / PRD
- 用户要求：继续按 `human_input_doc/2026-04-01-architect-addition/` 修到验收标准；至少对 5 篇论文做联合测试；本轮必须继续修复 fresh rerun 的 phase3 阻断。
- 本轮直接对齐文档：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- audit 输入：`AUDIT-B01` 指出 fresh 5-paper rerun 仍在 phase3 因 `P3-G01` 被阻断。
- diagnosis 输入：按 `diagnosis-report-v1` 的 `fix_order` / `execute_plan` 继续修根因：
  1. 从 authoritative denominator 清掉 protocol / method planning 与 recommendation / population-profile dead nodes。
  2. 给 report-facing result / comparison / safety claim 补稳定 semantics。
  3. 放宽 candidate seeding，让同一 outcome theme / metabolic family 的可比 pair 进入 relation judgement。
  4. 用真实 fresh 5-paper rerun 验证 phase3 gate 指标，而不是只看 relation_count。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 保留 protocol / method planning claim 的 authoritative 排除。
  - 新增 recommendation / population-profile surface 降级到 `triage_reviewable`，避免它们继续计入 authoritative denominator。
  - 修正 population-profile 判定只看 `claim_text` 主体，不再被 `exact_quote` 中混入的结果性句子误抬回 `authoritative_included`。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 增加 population-profile surface 识别工具，供 phase1 authoritative lane 判定复用。
  - 扩展 `extract_relation_semantics()`：从 `outcomes` / relation metadata 回填 outcome anchors，不再要求 surface 逐字命中。
  - 新增 `semantic_families`（如 `metabolic_result` / `safety_result`），让 weight-loss / glycemic / agent-comparison 这类 report-facing result claim 有稳定的可比族。
  - 放宽 `explain_candidate_seed()` 与 `_build_candidate_pairs()`：同一 semantic family 的 outcome claim 即使 theme 不完全一致，也可进入 candidate pool。
- `tests/test_phase2_relation_resolution.py`
  - 覆盖 recommendation / population-profile authoritative 降级。
  - 覆盖 metabolic family semantics 与 candidate seeding。

## 4. 本轮实际运行的真实命令
- `python -m unittest tests.test_phase2_relation_resolution`
- `python -m unittest tests.test_phase1_release_fragments tests.test_phase2_relation_resolution`
- `python -m paper_claim_graph.cli run-create --run-id 05c76905-3f9c-48b1-b663-c387e6680b86 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 05c76905-3f9c-48b1-b663-c387e6680b86 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 05c76905-3f9c-48b1-b663-c387e6680b86`
- `python - <<'PY' ... _build_relation_authority_metadata(...) / explain_candidate_seed(...) spot checks ... PY`

## 5. 本轮验证结果
- 测试：`tests.test_phase2_relation_resolution` 7/7 通过；`tests.test_phase1_release_fragments + tests.test_phase2_relation_resolution` 23/23 通过。
- authoritative lane spot check：
  - `9e4e...:final:001`、`9e4e...:final:004` 继续被判定为 `excluded / protocol_or_method_planning_claim`。
  - `d93e...:final:015` 改为 `triage_reviewable / recommendation_or_population_profile_surface`，不再进入 authoritative denominator。
- fresh 5-paper rerun `05c76905-3f9c-48b1-b663-c387e6680b86`：
  - `run_status`: `invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
  - `phase2/cross_paper_relations.json`：`relation_count=4`，其中 `AGREE=1`、`REFINE=1`、`INDEPENDENT=2`；`candidate_pair_count=4`。
  - `phase2/candidate_coverage`：`6b09... <-> d93e...` 从上一轮 0 candidate 提升为 `reviewable_candidate_count=4`、`selected_candidate_count=4`。
  - `phase3/claim_clusters.json`：
    - `authoritative_linked_claim_count=3`
    - `authoritative_included_claim_count=5`
    - `authoritative_synthesis_coverage_ratio=0.6`
    - `authoritative_multi_paper_cluster_count=1`
  - `run_manifest.json` phase3 gate：`passed=true`，仅 warning=`P3-G04`，不再触发 `P3-G01`。

## 6. 本轮 commit hash 与回退点说明
- 本轮 commit hash：`dffc671`
- 回退点说明：本轮提交仅包含 phase1 authoritative lane 修复、phase2 semantics / seeding 修复、对应测试、execute-report-v2；不包含 `.cache`、secrets 或 fresh rerun 大量运行产物。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：authoritative denominator 混入 protocol / recommendation / population-profile dead nodes。
  - 已修：这些 claim 改为 `excluded` 或 `triage_reviewable`，不再稀释 authoritative coverage。
  - 预期消除：`claim_surface_role_mismatch` 被 dead nodes 主导、coverage ratio 被无效 claim 拉低。
- 根因 2：result-facing claim 的 semantics 过稀，只在 surface 逐字命中时才有 anchors/topics/theme。
  - 已修：从 `outcomes` 和 relation metadata 回填 anchors，并补 `semantic_families`。
  - 预期消除：weight-loss / glycemic / metabolic result claim 落成空 anchors/topic 的情况。
- 根因 3：candidate seeding 只接受过窄的 shared anchors / shared topics。
  - 已修：允许同一 semantic family 的 outcome claim 进入 candidate judgement。
  - 预期消除：`6b09... <-> d93e...` 这类可比 pair 长期 `reviewable_candidate_count=0`。

## 8. 仍未解决的问题 / 风险 / 缺口
- 本轮 fresh rerun 已不再被 `P3-G01` 阻断，但 `authoritative_multi_paper_cluster_count` 仍只有 1；说明 authoritative synthesis 通过门槛后，跨论文连通性仍偏集中，不是全面铺开。
- 多个 paper pair 仍保持 `selected_candidate_count=0`；本轮重点是先修掉阻断 run 的根因，没有把所有 pair 都扩展到有关系输出。
- fresh rerun 产生了新的 `runs/05c76905-3f9c-48b1-b663-c387e6680b86/` 与 `paper-assets/*/preprocess/` 调试/运行产物；它们用于真实入口验证，不纳入本轮提交。
