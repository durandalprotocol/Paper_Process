# execute-report-v2

## 1. 本轮输入需求 / PRD
- 用户要求：继续修复到验收标准，至少 5 篇论文联合测试。
- 本轮直接对齐输入：
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/ReportAssemble-claim-cluster-building.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/audit-report-v1.md`
  - `docs/runs/2026-04-11-architect-addition-fresh-card-rerun/diagnosis-report-v1.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 阻断来源：`AUDIT-B01 / P3-G01`。
- 主计划来源：`diagnosis-report-v1`。
- 本轮按 diagnosis 落地的重点：
  1. step_2：补强 report-facing result/safety claim 的 anchors/topics/theme，避免稳定 surface 被旧 theme bucket 覆盖。
  2. step_3：让同主题 outcome claim 的 candidate seeding 更稳定，避免 live relation judgement 把强语义锚点误压成 `INDEPENDENT`。
  3. step_4：做真实 fresh 5-paper rerun，以 `authoritative_synthesis_coverage_ratio` / `invalid_run` / `gate_failures` 验证，不再只看 relation_count。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase2/relation_resolution.py`
  - 新增 topic 推断：从 `anti-obesity medications / GLP-1 receptor agonists / weight_loss / glycemic_control / cardiac_structure` 等 surface 推导稳定 topic。
  - 调整 theme 选择：当已检测到稳定 outcome/topic surface 时，不再保留 `lingvay`、`associated` 这类旧 request theme 覆盖正式 theme。
  - 在 live L2 把强语义锚点 pair 误判成 `INDEPENDENT` 时，回退到 heuristic `AGREE/REFINE`，并留下 `live_independent_overridden_by_semantic_anchor` 审计标记。
- `tests/test_phase2_relation_resolution.py`
  - 新增 stale theme bucket 覆盖保护测试。
  - 新增 live `INDEPENDENT` override 测试。
  - 扩充 stable semantics 测试，校验 `obesity` topic 注入。

## 4. 本轮实际运行的真实命令
- `python -m unittest tests.test_phase2_relation_resolution`
- `python -m unittest tests.test_phase0_structured_normalization tests.test_phase1_release_fragments tests.test_phase2_relation_resolution`
- `python - <<'PY' ... build_claim_record/_build_candidate_pairs on runs/496b7086... final_claims ... PY`
- `python - <<'PY' ... resolve_cross_paper_relations on runs/496b7086... ... PY`
- `python - <<'PY' ... build_clusters on runs/496b7086... with recomputed relations ... PY`
- `python -m paper_claim_graph.cli provider-summary`
- `python -m paper_claim_graph.cli run-create --run-id 56dfa5d7-3a09-433a-9766-ba5f1fdfb74d --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 56dfa5d7-3a09-433a-9766-ba5f1fdfb74d --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 56dfa5d7-3a09-433a-9766-ba5f1fdfb74d`

## 5. 本轮验证结果
- 单测：`23/23` 通过。
- diagnosis 定向回归（基于 audit run `496b7086-...` 产物、使用当前代码重算）：
  - phase2 `candidate_pair_count=42`
  - phase3 `authoritative_synthesis_coverage_ratio=0.667`
  - phase3 `authoritative_multi_paper_cluster_count=3`
- 真实 fresh 5-paper rerun：`56dfa5d7-3a09-433a-9766-ba5f1fdfb74d`
  - `run-status`：`status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`
  - `run_manifest.json`：
    - phase2 `relation_count=4`，gate passed
    - phase3 `authoritative_synthesis_coverage_ratio=0.6`
    - phase3 `authoritative_multi_paper_cluster_count=1`
    - phase3 hard gate passed，唯一 warning=`P3-G04`
  - `phase3/claim_clusters.json`：`authoritative_linked_claim_count=3`、`authoritative_included_claim_count=5`、coverage=`0.6`

## 6. 本轮 commit hash 与回退点说明
- 代码修复 commit：`78b0461`
- 本报告提交前的回退边界：回退到 `78b0461` 可撤销本轮 relation semantics / live override 修复；fresh rerun 产物未纳入代码提交。

## 7. 本轮修复的根因、预期消除的下游症状
- 根因 1：旧 `relation_semantics.theme_bucket` 会覆盖已检测出的正式 outcome theme，导致 report-facing result claim 继续挂在 `lingvay` / `associated` 这类不稳定 bucket 下。
  - 已消除的下游症状：weight-loss / safety claim 的 anchors-topics-theme 不再漂移到非正式 bucket。
- 根因 2：同主题且已有强语义锚点的 pair，会被 live L2 的保守 `INDEPENDENT` 覆盖，导致 phase3 synthesis coverage 偏低。
  - 已消除的下游症状：phase3 `P3-G01`；fresh 5-paper rerun 不再被 phase3 hard gate 阻断。

## 8. 仍未解决的问题 / 风险 / 主动承认的缺口
- diagnosis step_3 只部分收敛：fresh rerun 虽已通过 phase3 hard gate，但 `phase2/cross_paper_relations.json` 里仍只有 `6b096273... <-> d93e9a5b...` 这一组 paper pair 进入 relation judgement，尚未做到“多个 paper pair 同时进入 relation judgement”。
- 本轮真实通过依赖的是更稳定的 authoritative coverage，而不是广泛扩展所有 paper-pair coverage；若后续 audit 继续追求更优 cross-paper breadth，还需要继续放宽合法 outcome pair 的 authoritative/seed coverage，而不能回退当前 gate contract。
