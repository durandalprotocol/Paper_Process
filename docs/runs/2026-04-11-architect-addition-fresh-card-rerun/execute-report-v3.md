# execute-report-v3

## 1. 本轮输入需求 / PRD
- 用户目标：继续按 `human_input_doc/2026-04-01-architect-addition/` 修到验收标准，并至少完成 5 篇论文联合测试。
- 本轮正式输入：
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/execute-report-v2.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/audit-report-v2.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/diagnosis-report-v2.md`
- 本轮直接对齐 PRD：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`

## 2. 本轮重点目标与对应 diagnosis 输入来源
- 对应 `diagnosis-report-v2` step_1 / action_1：先清理工作区，只让 rerun 基于单一已提交代码边界执行，消除 provenance/commit-boundary 歧义。
- 对应 step_2 / action_2：修 `paper_claim_graph/phase1/architecture_pipeline.py`，让 mixed population-profile + efficacy 长 claim 直接失去 authoritative 资格。
- 对应 step_3 / step_4：扩 atomic authoritative surface，让 weight-loss / safety atomic claims 能进入正式关系图，不再把 breadth 压在 `d93e...:final:012` 上。
- 对应 step_5 / action_3：用 fresh rerun `7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c` 验证 phase2/phase3 已改为依赖 atomic authoritative result surfaces。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 mixed population-profile/context + efficacy 长 claim veto；`population_profile_surface` 不再只在纯 descriptive 场景下降级。
  - 扩 `observed_result_signal`，让真正 atomic 的 weight-loss claim 仍可保留 authoritative lane。
  - 对 safety anchor 放宽稳定 surface 判定，允许 atomic AE surface 成为 authoritative claim。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 扩 `adverse_events` anchor 识别，覆盖 `AE`、`withdrawn due to`、`liver enzyme elevations`、`ectopic pregnancy` 等 safety 结果表述。
  - 扩 `weight_loss` anchor 识别，覆盖 `lost much more weight` 这类 atomic weight-loss 表述。
- `tests/test_phase2_relation_resolution.py`
  - 新增 mixed population-profile + efficacy 用例，断言不会再被判成 authoritative。
  - 新增 atomic weight-loss authoritative 保留用例。
  - 新增 safety surface authoritative / candidate seeding 用例。

## 4. 本轮实际运行的真实命令
- `git status --short --branch`
- `git restore -- "paper-assets/047df938-9adf-4249-b4ff-f329659c4149/parse/parse-artifact-manifest.json" "paper-assets/6b096273-6ddd-406f-838d-753be2b99ff0/parse/parse-artifact-manifest.json" "paper-assets/d314718b-6bec-4967-b2f9-6bf64e6c8ecb/parse/parse-artifact-manifest.json" "paper-assets/d93e9a5b-ccfd-4beb-bb50-9990b9176da3/parse/parse-artifact-manifest.json" && rm -rf "paper-assets/047df938-9adf-4249-b4ff-f329659c4149/preprocess" "paper-assets/6b096273-6ddd-406f-838d-753be2b99ff0/preprocess" "paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826/preprocess" "paper-assets/d314718b-6bec-4967-b2f9-6bf64e6c8ecb/preprocess" "paper-assets/d93e9a5b-ccfd-4beb-bb50-9990b9176da3/preprocess"`
- `python -m unittest tests.test_phase2_relation_resolution tests.test_phase1_release_fragments`
- `git add "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py" "tests/test_phase2_relation_resolution.py" && git commit -m "Tighten atomic cross-paper claim shaping"`
- `python -m paper_claim_graph.cli run-create --run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c`
- `python - <<'PY' ... extract rerun relation summary metrics ... PY`

## 5. 本轮验证结果
- workspace provenance：清理后 `git status --short --branch` 为干净工作区；代码 rerun 基于代码提交 `c8357d3` 完成。
- 单测：`tests.test_phase2_relation_resolution tests.test_phase1_release_fragments` 共 `27/27` 通过。
- fresh rerun `7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c`：
  - `run-status`：`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`
  - phase3 gate：`passed=true`，warnings 仅 `P3-G04`
  - `authoritative_multi_paper_cluster_count=2`
  - `report_multi_paper_cluster_ratio=0.167`
  - `authoritative_synthesis_coverage_ratio=0.857`
  - `authoritative_linked_claim_ids` =
    - `6b096273-6ddd-406f-838d-753be2b99ff0:final:011`
    - `6b096273-6ddd-406f-838d-753be2b99ff0:final:014`
    - `d314718b-6bec-4967-b2f9-6bf64e6c8ecb:final:004`
    - `d314718b-6bec-4967-b2f9-6bf64e6c8ecb:final:008`
    - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:003`
    - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:014`
  - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:012` 在 `phase1f/final_claims.json` 中已变为 `triage_reviewable / recommendation_or_population_profile_surface`，且不在 `authoritative_linked_claim_ids` 中。
  - atomic rerun 主证据：`phase2/cross_paper_relations.json` 明确保留 `6b09...:final:014 <-> d93e...:final:003`（`relation:001`, `REFINE`）。
  - breadth 结果：`relation_count=8`；`selected_candidate_count>0` 的正式 paper pair 已扩到两组：
    - `6b096273-6ddd-406f-838d-753be2b99ff0 <-> d93e9a5b-ccfd-4beb-bb50-9990b9176da3`：`reviewable=6`, `selected=6`
    - `d314718b-6bec-4967-b2f9-6bf64e6c8ecb <-> d93e9a5b-ccfd-4beb-bb50-9990b9176da3`：`reviewable=2`, `selected=2`
  - representative 已不再被 population-profile 长句主导；两条 multi-paper cluster representative 分别是：
    - `Another subject from the placebo cohort was withdrawn due to an AE of ruptured ectopic pregnancy.`
    - `Liraglutide 1.8mg (22 studies, 8,259 participants) achieved significantly greater weight loss...`

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`c8357d3` (`Tighten atomic cross-paper claim shaping`)
- 报告提交：`82d695b`（最终报告提交；首个报告提交为 `780a04c`）
- 回退边界：回退到 `c8357d3^` 可撤销本轮 phase1/phase2/test 修复；回退到本报告提交的前一个 commit 可撤销 execute 文档沉淀。

## 7. 本轮修复的根因、消除的下游症状
- 根因 1：mixed population-profile long claim 会穿透 authoritative lane。
  - 已修：`d93e...:final:012` 被强制降为 triage。
  - 消除：phase3 不再依赖该 claim 充当 authoritative linked coverage。
- 根因 2：atomic weight-loss / safety surfaces 识别不稳。
  - 已修：`6b09...:final:011`、`d314...:final:004/008` 现在能成为 authoritative relation source。
  - 消除：正式关系图不再只剩单一 `6b09 <-> d93e` paper pair。
- 根因 3：representative 受坏上游 surface 放大。
  - 已修：rerun 后 multi-paper representative 已落在 atomic safety / weight-loss result claim，而不是 population-profile 长句。

## 8. 仍未解决的问题 / 风险 / 缺口
- `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 仍未贡献 authoritative cross-paper claim；5 篇论文里仍有 1 篇只停留在 excluded surface。
- phase3 gate 仍有 warning `P3-G04`，虽然本轮没有触发 blocking gate，但 audit 仍可能要求继续压缩 sparse warning。
- fresh rerun 生成了 `runs/7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c/` 调试/验证产物；这些未纳入本轮提交。
