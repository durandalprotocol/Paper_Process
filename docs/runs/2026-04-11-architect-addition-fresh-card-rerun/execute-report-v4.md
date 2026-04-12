# execute-report-v4

## 1. 本轮输入需求 / PRD
- 用户目标：继续按 `human_input_doc/2026-04-01-architect-addition/` 修到验收标准，并至少完成 5 篇论文联合测试。
- 本轮正式输入：
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/execute-report-v3.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/audit-report-v3.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/diagnosis-report-v2.md`
- 本轮直接对齐 PRD：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-B05`：移除 `phase1 -> phase2.relation_resolution` 反向依赖，恢复 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 的正向依赖方向。
- 对应 `AUDIT-B02`：本轮报告如实记录实现提交边界与当前 HEAD，不再复用上一轮错误的 report hash 说明。
- 对应 `diagnosis-report-v2`：继续把 mixed population-profile/context-heavy surface 作为 authoritative veto，并证明 phase3 不依赖这类 claim 仍可通过。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/relation_contract.py`
  - 新增共享中立 relation contract 模块，承接 phase1/phase2/phase3 共用的 relation semantics、population-profile surface、authority contract、eligibility 逻辑。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 改为从 `paper_claim_graph.relation_contract` 读取 `build_claim_record / claim_has_population_profile_surface / extract_relation_semantics`，删除对 `phase2.relation_resolution` 的直接 import。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 改为消费共享 contract；保留 phase2 judgement 逻辑，但不再成为 phase1 authoritative gate 的被反向依赖源。
- `paper_claim_graph/phase2/build_graph.py`
- `paper_claim_graph/phase3/cluster.py`
- `paper_claim_graph/cli.py`
  - 统一切到共享 contract 的 `build_claim_record`。

## 4. 本轮实际运行的真实命令
- `git status --short --branch`
- `git rev-parse --short HEAD`
- `python -m unittest tests.test_phase2_relation_resolution tests.test_phase1_release_fragments`
- `git add "paper_claim_graph/relation_contract.py" "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py" "paper_claim_graph/phase2/build_graph.py" "paper_claim_graph/phase3/cluster.py" "paper_claim_graph/cli.py" && git commit -m "Restore relation contract layering"`
- `python -m paper_claim_graph.cli run-create --run-id 39cb8a10-bf75-4545-acf5-b29f80ec76a6 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 39cb8a10-bf75-4545-acf5-b29f80ec76a6 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 39cb8a10-bf75-4545-acf5-b29f80ec76a6`
- `python - <<'PY' ... inspect fresh run 39cb8a10 phase1/phase2/phase3 artifacts ... PY`
- `python -m unittest tests.test_phase2_relation_resolution tests.test_phase1_release_fragments`
- `git add "paper_claim_graph/relation_contract.py" && git commit -m "Restore shared claim eligibility contract"`
- `python -m paper_claim_graph.cli run-create --run-id 5d690fa4-cd73-4492-baf0-58e2f12f0718 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 5d690fa4-cd73-4492-baf0-58e2f12f0718 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 5d690fa4-cd73-4492-baf0-58e2f12f0718`
- `python - <<'PY' ... extract final gate summary / authoritative_linked_claim_ids / relation:001 evidence ... PY`

## 5. 本轮验证结果
- 单测：`tests.test_phase2_relation_resolution tests.test_phase1_release_fragments` 共 `27/27` 通过。
- 架构边界：代码中 `phase1/architecture_pipeline.py` 已不再 import `paper_claim_graph.phase2.relation_resolution`。
- fresh rerun `39cb8a10-bf75-4545-acf5-b29f80ec76a6`：
  - 暴露共享 contract 初版遗漏 eligibility 逻辑；结果为 `relation_count=0`、`authoritative_linked_claim_ids=[]`。
  - 该结果没有被当作通过结论，本轮据此继续修复并单独 commit。
- fresh rerun `5d690fa4-cd73-4492-baf0-58e2f12f0718`：
  - `run-status`：`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`
  - phase3 gate：`passed=true`，warnings=`["P3-G04"]`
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
  - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:012`：`relation_authority_lane=triage_reviewable`、`relation_authority_reason=recommendation_or_population_profile_surface`、`relation_authority_included=false`
  - phase2 atomic 主证据：`runs/5d690fa4-cd73-4492-baf0-58e2f12f0718/phase2/cross_paper_relations.json` 的 `relation:001`
    - `relation=REFINE`
    - `source_claim_id=6b096273-6ddd-406f-838d-753be2b99ff0:final:014`
    - `target_claim_id=d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:003`
    - `theme_bucket=weight_loss_effect`
    - `classification_basis.seed.shared_surface.shared_anchors=["weight_loss"]`
    - `classification_basis.seed.shared_surface.shared_semantic_families=["metabolic_result"]`
  - 这条 atomic relation 证明 phase3 的 authoritative coverage 由 atomic weight-loss result surface 提供，而不是由 `d93e...:final:012` 这类 mixed population-profile claim 提供。

## 6. 本轮 commit hash 与回退点说明
- 实现提交 1：`91b40bc` — `Restore relation contract layering`
  - 回退到 `91b40bc^` 可撤销共享 relation contract 抽取，以及 phase1/phase2/phase3/cli/build_graph 的依赖重接。
- 实现提交 2：`a3a3cb7` — `Restore shared claim eligibility contract`
  - 回退到 `a3a3cb7^` 可撤销 eligibility 补修，并回到第一次 fresh rerun 仍无 relation 的状态。
- 当前写报告时的真实 `HEAD`：`a3a3cb7`
- 本报告随后以单独 report-only commit 落盘；审计应以该报告提交后的最新 `HEAD` 为最终文档边界。

## 7. 本轮修复的根因、预期消除的下游症状
- 根因 1：phase1 authoritative gate 反向依赖 phase2 relation semantics 实现。
  - 已修：共享 contract 已抽到中立模块，phase1 不再 import `phase2.relation_resolution`。
  - 消除：后续 relation judgement 调整不会再反向污染 phase1 的阶段边界。
- 根因 2：mixed population-profile/context-heavy claim 会污染 authoritative denominator。
  - 已保留修复：`d93e...:final:012` 继续停留在 `triage_reviewable`，不会进入 `authoritative_linked_claim_ids`。
  - 消除：phase3 不再依赖该类 claim 获得 authoritative coverage。
- 根因 3：共享 contract 抽取初版遗漏 eligibility，导致 phase2 候选全空。
  - 已修：把 eligibility 一并收敛到共享 contract，并在第二次 fresh rerun 验证恢复 `relation_count=8` 与 2 个 authoritative multi-paper clusters。

## 8. 仍未解决的问题 / 风险 / 缺口
- `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 仍未贡献 authoritative cross-paper claim；5 篇论文里仍有 1 篇没有进入 authoritative linked set。
- phase3 gate warning `P3-G04` 仍存在，本轮未继续压缩该 warning。
- fresh rerun 产生了 `paper-assets/*/preprocess/` 与 parse manifest 改动，这些是运行产物，未纳入本轮提交。
