# execute-report-v5

## 1. 本轮输入需求 / PRD
- 用户目标：继续按 `human_input_doc/2026-04-01-architect-addition/` 修到验收标准，并完成 fresh 5 篇论文联合测试。
- 本轮正式输入：
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/execute-report-v4.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/audit-report-v4.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/diagnosis-report-v3.md`
- 本轮直接对齐 PRD：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-B06`：封住 phase3 authoritative render lane，禁止 `d93e...:final:012` 这类 `triage_reviewable` claim 进入正式 cluster member / representative / final report 主结论面。
- 直接按 `diagnosis-report-v3` 的 `step_1` / `step_2` / `step_3` / `step_4` 执行：
  - 收紧 `paper_claim_graph/phase3/cluster.py` eligibility；
  - representative/core claim 改为 authoritative-first；
  - 新增 phase3 回归测试；
  - fresh 5-paper rerun 证明 gate 仍 pass，`relation:001` 仍在，渲染面已干净。
- 在第一次 fresh rerun 暴露 `P3-G10` 后，继续补修 `paper_claim_graph/phase3/final_output.py`，让 final output 与 authoritative phase3 surface 对齐，而不是把 triage/excluded claims 再算进 `claims_without_cluster_count`。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase3/cluster.py`
  - `_include_in_phase3()` 现在要求 `relation_authority_included=true`，不再允许 triage/excluded claim 仅因出现在 relation 中而进入 authoritative cluster。
  - 删除 `claim_id in relation_claim_ids` 的旁路提升逻辑。
  - `_representative_claim()` 改为 authoritative-first；仅在无 authoritative 候选时才 fallback。
  - cluster payload 中显式保留 `relation_authority_included`，供 representative 排序与测试断言使用。
- `paper_claim_graph/phase3/final_output.py`
  - authoritative final output 改为仅聚合 `relation_authority_included=true` 的 claims/evidences/entities，消除 `P3-G10` 的统计/渲染口径分叉。
- `tests/test_phase3_cluster.py`
  - 新增 phase3 回归：triage relation 可保留，但 triage claim 不得进入 authoritative cluster member、representative、core_claim；final output 也不得再把它算进 `claims_without_cluster_count`。

## 4. 本轮实际运行的真实命令
- `git status --short --branch`
- `python -m unittest tests.test_phase3_cluster tests.test_phase2_relation_resolution tests.test_phase1_release_fragments`
- `git add "paper_claim_graph/phase3/cluster.py" "tests/test_phase3_cluster.py" && git commit -m "Lock phase3 clusters to authoritative claims"`
- `python - <<'PY' ... print(uuid.uuid4()) ... PY` → `a1d08854-825a-4e35-8e8c-da7d034eab26`
- `python -m paper_claim_graph.cli run-create --run-id a1d08854-825a-4e35-8e8c-da7d034eab26 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id a1d08854-825a-4e35-8e8c-da7d034eab26 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id a1d08854-825a-4e35-8e8c-da7d034eab26`
- `git add "paper_claim_graph/phase3/final_output.py" "tests/test_phase3_cluster.py" && git commit -m "Align final output to authoritative phase3 surface"`
- `python - <<'PY' ... print(uuid.uuid4()) ... PY` → `78aa98a4-9354-4f3d-b1cb-e15842f13636`
- `python -m paper_claim_graph.cli run-create --run-id 78aa98a4-9354-4f3d-b1cb-e15842f13636 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 78aa98a4-9354-4f3d-b1cb-e15842f13636 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 78aa98a4-9354-4f3d-b1cb-e15842f13636`

## 5. 本轮验证结果
- 单测：`tests.test_phase3_cluster tests.test_phase2_relation_resolution tests.test_phase1_release_fragments` 共 `28/28` 通过。
- 第一次 fresh rerun `a1d08854-825a-4e35-8e8c-da7d034eab26`：
  - triage claim 已退出 authoritative cluster/render surface；
  - 但 `run-status` 显示 `invalid_run=true`、`blocked_after_phase=phase3`、`gate_failures=["P3-G10"]`；
  - 根因是 `final_output.summary.claims_without_cluster_count` 仍把 triage/excluded claims 算入 authoritative final output 口径。
- 第二次 fresh rerun `78aa98a4-9354-4f3d-b1cb-e15842f13636`：
  - `run-status`：`status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
  - `run_manifest.json` phase3 gate：`passed=true`、`failures=[]`、`warnings=["P3-G04"]`。
  - `phase3/claim_clusters.json:860-866` 的 `authoritative_linked_claim_ids` 仍为：
    - `6b096273-6ddd-406f-838d-753be2b99ff0:final:011`
    - `6b096273-6ddd-406f-838d-753be2b99ff0:final:014`
    - `d314718b-6bec-4967-b2f9-6bf64e6c8ecb:final:004`
    - `d314718b-6bec-4967-b2f9-6bf64e6c8ecb:final:008`
    - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:003`
    - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:014`
  - 上述列表不含 `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:012`。
  - `phase2/cross_paper_relations.json:9-17` 仍保留 `relation:001`：`6b09...:014 -> d93e...:003`。
  - `phase3/claim_clusters.json:368-381`、`phase3/cluster_details/cluster_2.json:97-110`：cluster 2 的 `claim_ids` / `representative` / `core_claim` 只用 authoritative claims，已不含 `:012`。
  - `phase3/comparison_matrix.txt:3-5`、`phase3/final_report.txt:22-27, 80-126`：主结论层不再渲染 `:012`。
  - `reports/phase3/final-output.json:823-836`：`claim_count=7`、`claims_without_cluster_count=0`、`closed_loop_passed=true`。

## 6. 本轮 commit hash 与回退点说明
- 实现提交 1：`cf64f66` — `Lock phase3 clusters to authoritative claims`
  - 回退到 `cf64f66^` 可撤销 authoritative-only cluster eligibility、representative/core claim authoritative-first 与 phase3 回归测试首版。
- 实现提交 2：`f860c48` — `Align final output to authoritative phase3 surface`
  - 回退到 `f860c48^` 可撤销 final output authoritative-only 聚合，并回到第一次 rerun 的 `P3-G10` 失败状态。
- 本报告写入前的真实 `HEAD`：`f860c48`

## 7. 本轮修复的根因、预期消除的下游症状
- 根因 1：phase3 authoritative render cluster eligibility 旁路了 authority lane。
  - 已修：triage/excluded claim 不再进入 authoritative cluster member set。
  - 消除：`claim_clusters`、`cluster_details`、`comparison_matrix`、`final_report` 主结论层不再把 triage claim 当正式 cluster member。
- 根因 2：representative/core claim 选择未做 authoritative-first。
  - 已修：representative 先在 authoritative claims 中选；当前 cluster 2 已回到 authoritative atomic claim `d93e...:003`。
  - 消除：comparison matrix / final report 不再被 triage high-confidence claim 抢占代表表述。
- 根因 3：phase3 final output 仍按全量 final_claims 统计，导致 gate clean 但 `claims_without_cluster_count` 脏。
  - 已修：final output 只聚合 authoritative phase3 surface。
  - 消除：`P3-G10`、`invalid_run=true`、`blocked_after_phase=phase3` 自动消失。

## 8. 仍未解决的问题 / 风险 / 缺口
- `phase3` 仍有 warning `P3-G04`，本轮未继续压缩。
- `d93e...:final:012` 仍会出现在 `authoritative_surface.paper_mapping.*.excluded_claims` 这类诊断 metadata 中；本轮保留它作为 triage/excluded 审计痕迹，但它已不再进入 authoritative cluster/render/final-output 主结论面。
- rerun 继续产生 `.opencode/runtime/current-phase.json`、`paper-assets/*/parse/parse-artifact-manifest.json` 与 `paper-assets/*/preprocess/` 运行产物改动；这些未纳入提交。
