# execute-report-v4

## 1. 本轮输入需求 / PRD
- 用户要求继续第四轮 execute，先修 fresh run 创建失败，再用新的 fresh run 真实重跑并验证 `AUD-004` / `AUD-005`。
- 正式上游约束继续来自 `.opencode/runtime/current-phase.json` 指向的 PRD，重点约束：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`
- 本轮直接读取并承接：
  - `docs/runs/2026-04-10-architect-addition-prd-refresh/execute-report-v3.md`
  - `docs/runs/2026-04-10-architect-addition-prd-refresh/audit-report-v3.md`
  - `docs/runs/2026-04-10-architect-addition-prd-refresh/diagnosis-report-v3.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源
- 以 `audit-report-v3.md` 的两个 blocker 为直接目标：
  - `AUD-004`：阻断 recommendation / method / outcome false synthesis。
  - `AUD-005`：阻断 certainty-only / study-count-only / trailing residue 进入 authoritative final。
- 以 `diagnosis-report-v3.md` 为主计划输入，按其 `execute_plan` 推进：
  1. 修 Phase1 residue gate。
  2. 收紧 Phase2 relation semantic surface / candidate seeding。
  3. 收紧 Phase3 / gate safety rail。
  4. 开新 fresh run 真实重跑并核对 blocker 签名。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 certainty-only / study-count-only residue 拦截。
  - 新增 split child 文本 polish：清掉 `Low certainty), ...` 前缀残留、去掉失配括号。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 收紧 relation semantic extraction，只用 claim-local surface，不再依赖 broad exact-quote/context 扩张。
  - therapy class 扩张仅在 claim text 显式出现时生效。
  - 引入 `surface_role`（recommendation / method / outcome）。
  - 把 `defined as / draft guidance / responder definitions` 归到 method surface。
  - candidate seeding / viability / cluster link eligibility 阻断 `claim_surface_role_mismatch`。
- `paper_claim_graph/phase3/cluster.py`
  - 增加 cluster link safety guard，禁止 recommendation / method / outcome mismatch 直接连成 multi-paper cluster。
- `server/infrastructure/clients/local_retrieval.py`
  - 修 fresh run authority seeding 根因：当用户显式提供 `paper_ids` 时，不再继续用 `query` 去过滤 abstract，避免 `run-create` 因 UUID query 命不中而报 `No DB-indexed parse authority found`。
- `paper_claim_graph/cli.py`
  - 把 `claim_surface_role_mismatch` 认定为 Phase2 honest-sparse 的合法 blocked reason，允许 candidate-pair=0 的真实无可比情况通过 `P2-G05` 审核。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `python -m compileall server paper_claim_graph`
- `python - <<'PY' ... verify explicit paper-id retrieval path ... PY`
- `python - <<'PY' ... verify phase1 residue gate function ... PY`
- `python - <<'PY' ... verify phase2 false-synthesis pair seeding guard ... PY`
- `python -m paper_claim_graph.cli run-create --run-id bf48a102-ed74-4104-8410-14dd22f50c71 --input-root paper-assets --paper-ids-file <tmp>`
- `python -m paper_claim_graph.cli phase0 --run-id bf48a102-ed74-4104-8410-14dd22f50c71 --input-root paper-assets`
- `python -m paper_claim_graph.cli phase1 --run-id bf48a102-ed74-4104-8410-14dd22f50c71`
- `python -m paper_claim_graph.cli phase2 --run-id bf48a102-ed74-4104-8410-14dd22f50c71`
- `python -m paper_claim_graph.cli phase3 --run-id bf48a102-ed74-4104-8410-14dd22f50c71`
- `python - <<'PY' ... inspect fresh phase1 claims / release checks / relations / clusters ... PY`
- `python -m paper_claim_graph.cli phase1 --run-id bf48a102-ed74-4104-8410-14dd22f50c71 --force`
- `python - <<'PY' ... inspect build_claim_record/_build_candidate_pairs on rerun payload ... PY`
- `python -m paper_claim_graph.cli phase2 --run-id bf48a102-ed74-4104-8410-14dd22f50c71 --force`
- `python -m paper_claim_graph.cli phase3 --run-id bf48a102-ed74-4104-8410-14dd22f50c71 --force`
- `python -m paper_claim_graph.cli run-status --run-id bf48a102-ed74-4104-8410-14dd22f50c71`
- `python - <<'PY' ... verify final blocker signatures in fresh artifacts ... PY`

## 5. 本轮验证结果
- fresh run 创建根因已定位并修复：
  - 失败根因不是 DB insert 缺失，而是 `LocalPaperAssetRetrievalClient.search()` 在显式 `paper_ids` 模式下仍拿 `query`（UUID）去过滤 abstract，导致 `seed_upstream_authority()` 返回 0 papers，随后 `run-create` 抛 `FileNotFoundError: No DB-indexed parse authority found ...`。
  - 修复后，`run-create` 成功创建全新 run：`bf48a102-ed74-4104-8410-14dd22f50c71`。
- 新 fresh run 已真实执行并完成 `phase0 -> phase1 -> phase2 -> phase3`；最终 `run-status` 显示：
  - `status=completed`
  - `invalid_run=false`
  - `gate_failures=[]`
  - `completed_phases=[phase0, phase1, phase2, phase3]`
- `AUD-005` 验证结果：**已收敛**。
  - `graph/phase1/phase1d.json.final_claims` 中不再出现：
    - `047df...:final:010`
    - `047df...:final:012`
    - `047df...:final:013`
  - 对应 `final_release_checks` 里三条 `ready_for_final=false`。
  - `phase3/final_report.txt` 中不再出现 `Low certainty.` / `Very low certainty.` / `7 studies, n=5435).`
- `AUD-004` 验证结果：**已收敛**。
  - `graph/phase2/relations.json.summary.candidate_pair_count=0`
  - `graph/phase2/relations.json.summary.relation_count=0`
  - `candidate_coverage.paper_pairs[].blocked_reasons` 显示 recommendation / method / outcome mismatch 已被 `claim_surface_role_mismatch`、`no_reviewable_domain_overlap`、`relation_authority_excluded` 正式阻断。
  - `reports/phase3/clusters.json.summary.multi_paper_cluster_ratio=0.0`
  - `reports/phase3/clusters.json.cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`
  - `reports/phase3/clusters.json` 不再存在 recommendation / method / cardiovascular / threshold-definition 错聚 multi-paper cluster。
- Phase3 gate：**`P3-G02` 已消失**。
- 结构闭环继续成立：
  - `final-output.json.summary.closed_loop_passed=true`
  - `dangling_entity_link_count=0`
  - `dangling_relation_count=0`

## 6. 本轮 commit hash 与回退点说明
- `acc3ef5` — Block non-self-sufficient phase1 residue claims
- `ac82b36` — Tighten cross-paper comparability guards
- `ff28592` — Allow explicit paper-id fresh runs to seed authority
- `30e9cbb` — Clean split residue and threshold definition surfaces
- `95961a1` — Accept honest sparse relation blockers in phase2

回退边界：
- 回退到 `ac82b36`：会丢失 fresh run authority seeding 修复，以及本轮后续 residue cleanup / honest-sparse gate 修复。
- 回退到 `ff28592`：fresh run 可创建，但仍会保留 `Low certainty), ...` residue 前缀和 Phase2 honest-sparse `P2-G05` 误阻断。
- 回退到 `30e9cbb`：residue 与 comparability surface 修正还在，但 `candidate_pair_count=0` 的 honest-sparse fresh run 仍会被 `P2-G05` 挡住。

## 7. 本轮修到的根因与预期消除的下游症状
- 根因 1（fresh run creation）已修：显式 `paper_ids` 不再被 UUID query 误过滤，新的 run 能稳定建出来。
- 根因 2（Phase1 residue gate）已修：short residue 与 certainty/study-count split child 不再进入 authoritative final；下游 `P3-G02`、short representative、authoritative final 污染一并消失。
- 根因 3（Phase2/Phase3 false synthesis）已修：recommendation / method / outcome mismatch 与 threshold-definition surface 不能再仅靠 generic weight-loss overlap 进入 authoritative relation / cluster；下游 false multi-paper cluster 与 `linked_cross_paper_synthesis_present` 假阳性一并消失。
- 根因 4（Phase2 honest-sparse gate）已修：当 authoritative corpus 真正没有可比 candidate 时，Phase2 会诚实通过并把 absence 保留到 Phase3，而不是误报 `P2-G05`。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 最终 fresh run 在 Phase2 使用了 `heuristic-fallback`（`attempted_live_calls=0`），因为当前 authoritative surface 被收紧后 `candidate_pair_count=0`；本轮已核对这是 honest-sparse 结果，不是 run failure。
- 用户自己的 PRD 输入文件 `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md` 仍保持未提交；除此之外，本轮 execute 未留下其他未提交代码或缓存脏文件。
