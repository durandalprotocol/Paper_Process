# execute-report-v22

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v21.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v21.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v21.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：只优先修 `server/stages/claim_relation_build/confidence_propagation.py`，把 `confidence_stable` 改回逐 claim 收敛语义，把 propagation 从固定 3 轮改为“直到收敛或达到轮数上限”，重新跑 official authoritative run，对账 confidence_stable 分布与 `relations/clusters/matrix/report_status`。

## 2. PRD 约束确认
- L3 `PSQL-Schema-Registry.md` §`confidence_scores_confidence_propagation`：`(run_id, final_claim_id)` 唯一，`confidence_stable` 是逐条 claim 字段，不是 run 级总开关。
- L5 `acceptance-standards.md` §5.1/§5.2/§5.3：confidence 排序、稳定性与 explanation 必须和 evidence / relation 分布一致、可解释。
- L5 `acceptance-standards.md` §7.4/§8.2/§8.4：若 confidence 真不稳定，最终报告必须 truthful 保留不确定性；若已收敛，不得继续伪造 blocked；上下游必须是同一批同步视图。
- L6 `ClaimRelationBuild/index.md` §正式传递原则：`confidence_scores_confidence_propagation` 是 `ReportAssemble` 的唯一正式输入之一。
- L6 `ReportAssemble/index.md` §交付条件：报告层只能消费成功完成的上游正式对象，不得补造替代结果。
- L7 `ClaimRelationBuild-confidence-propagation.md` §核心任务/§失败处理与恢复：必须“迭代直到收敛或达到轮数上限”；只有 propagation 不收敛时才写 `confidence_stable=false`。
- L7 `ReportAssemble-final-report-assembly.md` §失败处理与恢复：若上游 confidence 未完成，报告必须 truthful blocked；本轮不得通过改 report/cluster/matrix 绕过 confidence 根因。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/confidence_propagation.py` | 修改 | 把稳定性写回改为逐 claim delta，并把 fixed 3 rounds 改成收敛循环 + max rounds | L3 `PSQL-Schema-Registry.md` §`confidence_scores_confidence_propagation`；L7 `ClaimRelationBuild-confidence-propagation.md` §核心任务/§失败处理与恢复 | 277 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v22.md` | 新增 | 记录 A21-B1 修复、official authoritative rerun 与对账结果 | execute 输出要求 | 102 | ✅ 安全 |

## 4. PRD 对齐说明
- `server/stages/claim_relation_build/confidence_propagation.py`
  - 对齐要求：L3 要求 `confidence_stable` 是 claim 级字段；L7 要求迭代直到收敛或达到轮数上限。
  - 落地方式：删除共享 `max_delta` 写回；改为每轮记录 `round_deltas[claim_id]`，最终按 claim 自身 delta 写 `confidence_stable`。同时把裸 `for _ in range(3)` 改成 `while rounds_executed < MAX_PROPAGATION_ROUNDS`，在全体 claim 都低于阈值时提前收敛退出。
  - 结果：无 relation flow、且自身分数未变化的 claim 不再被别的 claim 振荡污染；仍未收敛的 claim 也保留 claim 自身的 `stability_delta` 与 `propagation_rounds` 解释。
- `execute-report-v22.md`
  - 对齐要求：按 execute 输出规范逐条对账 diagnosis `what_to_fix` 与 `acceptance_checklist`，并真实记录官方 rerun 结果。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 修复 confidence_stable 的 claim 级收敛语义，切断 run-level max_delta 污染 | 把稳定性判定从共享 `max_delta` 改成 claim 级 delta/轨迹 | ✅ 已落地 | `confidence_propagation.py`：新增 `claim_deltas` / `round_deltas`，row 写回改为 `claim_deltas[claim_id] < STABILITY_THRESHOLD` | - |
| group_1 修复 confidence_stable 的 claim 级收敛语义，切断 run-level max_delta 污染 | 确保无 relation flow、分数未变化的 claim 不会因为其他 claim 的振荡而被一起写成 unstable | ✅ 已落地 | official run `0d6165cf-...`：`no_flow_claims=25`，`no_flow_unstable_claim_ids=[]` | - |
| group_2 把 propagation loop 改成“直到收敛或达到轮数上限”，只修 confidence 算法本体 | 把当前固定 `for _ in range(3)` 改成真正的收敛循环（带明确 max rounds） | ✅ 已落地 | `confidence_propagation.py`：`while rounds_executed < MAX_PROPAGATION_ROUNDS` + 全量 delta 阈值收敛退出 | - |
| group_2 把 propagation loop 改成“直到收敛或达到轮数上限”，只修 confidence 算法本体 | 必要时把阈值、阻尼、per-claim delta 记录做成可解释输出，但仍保持同一正式对象面 | ✅ 已落地 | `score_explanation` 新增 `propagation_rounds` / `stability_delta` / `propagation_converged` | - |
| group_3 仅在 group_1/group_2 后仍有真实 subset unstable 时，局部回查该 subset 的 relation weight / contradiction flow | 只针对 group_1/group_2 后仍真实 unstable 的 subset 做定点解释与定点修正 | ✅ 条件未触发 | official run `0d6165cf-...`：`confidence_stable=false` 为 0；未改 report/cluster/matrix | - |

what_not_to_do 对账：
- group_1 `不要改 ReportAssemble 去忽略 unstable` -> ✅ 未违反
- group_1 `不要把 confidence_stable 全部强行写 true` -> ✅ 未违反（仍由每条 claim 的最终 delta 判定）
- group_1 `不要通过降低 blocked 门槛掩盖 confidence 结果错误` -> ✅ 未违反
- group_2 `先不要改 cross_paper_relation_judgement.py、claim_cluster_building.py、final_report_assembly.py` -> ✅ 未违反
- group_2 `不要通过删掉 contradiction 惩罚或抹平 relation flow 来换取“稳定”` -> ✅ 未违反
- group_3 `不要先碰 server/stages/report_assemble/*` -> ✅ 未违反
- group_3 `不要先改 candidate_triage.py 或 cross_paper_relation_judgement.py` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/claim_relation_build/confidence_propagation.py`：277 行，✅ 安全。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v22.md`：102 行，✅ 安全。

## 7. 验证结果
1. `python -m py_compile server/stages/claim_relation_build/confidence_propagation.py`
   - 结果：通过。
   - 覆盖：确认本轮 confidence 模块可被真实解释器加载。
   - 未覆盖：真实官方链路行为仍需 authoritative rerun。
2. `python -m server.orchestrator.entrypoint run-topic --run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
   - 关键结果：`final_claims=56`、`relations=199`、`clusters=26`、`matrix=260`、`controversy=1`、`report_status=completed`、`failure_reason=null`。
   - 覆盖：官方 authoritative 全链 `StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，直接验证 A21-B1 是否消失。
   - 未覆盖：audit 仍可独立复跑并抽检 claim 语义质量、relation 语义质量。
3. `python` 读取 `runs/0d6165cf-d8c2-4340-871c-f623b8d387f2/debug/analysis-snapshot.json` + `reports/final_report.txt`
   - 关键结果：`confidence_rows=56`，`confidence_stable=true=56 / false=0`；`no_flow_claims=25` 且 `no_flow_unstable_claim_ids=[]`；报告不再含 `Uncertainty and blocking conditions` 段。
   - 覆盖：直接对账 diagnosis-v21 对 group_1/group_2 的 acceptance 要求。
   - 未覆盖：若未来换更大 official paper set，仍需再看是否出现 genuinely unstable subset。

## 8. 链路回归结论
- `FinalClaimExtract(final set)`：✅ official authoritative run `final_claims_semantic_deduplication=56`。
- `ClaimRelationBuild / CrossPaperRelationJudgement`：✅ `cross_paper_relations_cross_paper_relation_judgement=199`，未因本轮 confidence 改动回退。
- `ClaimRelationBuild / ConfidencePropagation`：✅ `confidence_scores_confidence_propagation=56`，`confidence_stable` 分布为 `56 true / 0 false`；`no-flow` claim 无一被误判 unstable。
- `ReportAssemble / ClaimClusterBuilding + ComparisonMatrixBuilding + ControversyReportWriting`：✅ `clusters=26`、`matrix=260`、`controversy=1`，未受负面影响。
- `ReportAssemble / FinalReportAssembly`：✅ `report_status=completed`，`failure_reason=null`，不再因 `confidence_propagation_unstable` blocked。
- 收敛判定：**A21-B1 已收敛。**

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `confidence_propagation.py` 不得再用单个 run-level `max_delta` 直接写所有 row 的 `confidence_stable`。 | ✅ 通过 | 代码直读：row 写回改为 `claim_deltas.get(claim_id, 0.0) < STABILITY_THRESHOLD`，不再引用共享 `max_delta` | - |
| group_1 | official rerun 中，`score_explanation` 为 `positive_relation_flow=0 via []; negative_relation_flow=0 via []` 的 claim 不得再系统性出现 `confidence_stable=false`。 | ✅ 通过 | official run `0d6165cf-...`：`no_flow_claims=25`，`no_flow_unstable_claim_ids=[]` | - |
| group_1 | official rerun 的 `uncertainty=N/N` 不能再保持全量覆盖；若仍 blocked，必须缩小到真实未收敛 subset。 | ✅ 通过 | `final_report.txt` 不再出现 uncertainty 段；`report_status=completed` | - |
| group_2 | 代码必须实现“直到收敛或达到轮数上限”，不允许继续固定 3 轮直接退出。 | ✅ 通过 | 代码直读：`while rounds_executed < MAX_PROPAGATION_ROUNDS`，并在全体 delta 达阈值后 break | - |
| group_2 | official rerun 后，剩余 `confidence_stable=false` 的 claim 必须都能在 `score_explanation` 中看到真实非零传播依据。 | ✅ 通过 | official run `0d6165cf-...`：剩余 unstable claim 数量为 0，此条 vacuously satisfied | - |
| group_2 | 若 official rerun 已无 unstable claim，则 `final_reports_final_report_assembly.failure_reason` 不得再是 `confidence_propagation_unstable`。 | ✅ 通过 | `final_report.txt`：`report_status=completed`，无 `failure_reason: confidence_propagation_unstable` | - |
| group_3 | 若仍存在 unstable subset，必须能逐条解释其 relation/evidence 依据；不能再出现无 flow 却 unstable 的 claim。 | ✅ 通过 | official run `0d6165cf-...`：不存在 unstable subset；同时 `no_flow_unstable_claim_ids=[]` | - |
| group_3 | 在 group_1/group_2 未完成前，不得修改 `final_report_assembly.py`、`claim_cluster_building.py`、`comparison_matrix_building.py`。 | ✅ 通过 | 本轮 git diff 仅改 `confidence_propagation.py` 与本报告文件 | - |

## 10. commit 记录
- 本报告写入时尚未生成 commit hash；本轮只计划提交一个 confidence 修复 commit，message：`fix claim-level confidence convergence for A21-B1`。

## 11. 已解决的 blocking issues
- `A21-B1`：已解决。official authoritative run `0d6165cf-d8c2-4340-871c-f623b8d387f2` 中 `confidence_stable=false` 从 audit-v21 的全量覆盖收敛为 `0/56`，`final_reports_final_report_assembly` 不再被 `confidence_propagation_unstable` 阻断。

## 12. 未解决的问题
- 无本轮已知未解决 blocker。

## 13. 分歧说明
- 无。实现顺序与 diagnosis-v21 `fix_order` 一致；且 group_1/group_2 已足以让 official authoritative run 完整收敛，因此 group_3 未触发。
