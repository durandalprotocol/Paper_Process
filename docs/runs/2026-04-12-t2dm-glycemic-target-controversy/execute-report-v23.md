# execute-report-v23

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v22.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v22.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v22.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：按 `diagnosis-report-v22.md` 修 `A22-B1/A22-B2/A22-B3`；先改 `confidence_propagation.py + analysis_results.py` 补 `robustness_checks` 并改 bounded/normalized propagation；再改 `representative_claim_writing.py` 做 representative 质量 gate / 重写 / 失败记录。

## 2. PRD 约束确认
- L0 `index.md:21-25,103-126`：数据库是唯一正式转递源；`runs/` 只是调试副本，不能替代正式对象面。
- L2 `object-lifecycle-table.md:138-149`：`confidence_scores_confidence_propagation` 是 `ReportAssemble` 正式输入；`robustness_checks` 是其附属正式审计对象；`cluster_details_representative_claim_writing` 是 `FinalReportAssembly` 正式输入。
- L3 `PSQL-Schema-Registry.md:279-280,316-317`：`confidence_scores_confidence_propagation` 必须输出 claim 级 confidence 字段；`robustness_checks` 需按 `(run_id, iteration, perturbation_pct)` 级别登记；representative 详情需保留 `representative_claim / representative_evidence_refs / quality_flags`。
- L5 `acceptance-standards.md:216-232`：confidence 排序必须和证据充分度 / 一致性 / 矛盾分布一致，不得出现“单 evidence 批量 0.99”“有明显矛盾仍 0.99”。
- L5 `acceptance-standards.md:265-281,299-321`：最终报告事实性陈述必须可回链；垃圾 representative 不得进入正式报告；失败与缺口必须公开暴露。
- L6 `ClaimRelationBuild/index.md:39-50`：confidence 是 `ReportAssemble` 唯一正式图层输入之一，图层/关系/confidence 必须形成一致数据面。
- L6 `ReportAssemble/index.md:48-53`：报告层只能消费成功完成的上游正式对象，不能补造替代结果。
- L7 `ClaimRelationBuild-confidence-propagation.md:35-40,94-110,124-133`：confidence 必须迭代至收敛或达到上限；不收敛要 truthful；同时要求可解释、可收敛、可审计，`robustness_checks` 为正式幂等审计对象。
- L7 `ReportAssemble-representative-claim-writing.md:89-103`：若无法生成高质量 representative，必须记录 `representative_generation_failed`，不得直接输出章节过渡句 / 元数据 / 垃圾片段。
- L7 `ReportAssemble-final-report-assembly.md:95-110,126-133`：最终报告只能拼装已合格上游结果；失败或未完成必须显式暴露。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/confidence_propagation.py` | 修改 | 补正式 `robustness_checks` 输出，并把 propagation 改为 evidence-aware、neighbor-normalized、bounded 传播 | L2 `object-lifecycle-table.md:138-140`；L3 `PSQL-Schema-Registry.md:279-280`；L5 `acceptance-standards.md:216-232`；L7 `ClaimRelationBuild-confidence-propagation.md:35-40,94-110,124-133` | 639 | ✅ 安全 |
| `server/infrastructure/db/models/analysis_results.py` | 修改 | 把 `confidence_scores_confidence_propagation` 主键修正为 `id` 并注册 `robustness_checks` snapshot spec | L2 `object-lifecycle-table.md:138-140`；L3 `PSQL-Schema-Registry.md:279-280`；L4 `static-file-tree.md:222-227` | 340 | ✅ 安全 |
| `server/stages/report_assemble/representative_claim_writing.py` | 修改 | 新增 representative 质量 gate、exact-quote 重写、失败记录与缺字段容错 | L5 `acceptance-standards.md:265-281,311-321`；L7 `ReportAssemble-representative-claim-writing.md:89-103` | 268 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v23.md` | 新增 | 记录本轮 A22-B1/B2/B3 的实现、验证与收敛状态 | execute 输出要求 | 136 | ✅ 安全 |

## 4. PRD 对齐说明
- `confidence_propagation.py`
  - 对齐要求：L7 要求 confidence 可收敛、可解释、可审计；L3/L2 要求正式输出 `robustness_checks`；L5 要求 confidence 与 evidence/contradiction 分布一致。
  - 落地方式：
    - 保留 claim 级 `local_score`，但把 propagation 改为：邻居信号先按 relation weight 正规化，再用 evidence factor、relation density、bounded positive gain / contradiction penalty 传播；再叠加 evidence-aware cap，避免单 evidence claim 靠高 relation degree 被顶满。
    - 真实产出 `robustness_checks`：每轮写入 `iteration / perturbation_pct / kendall_tau / is_stable / rank_changes`，并追加一次扰动后的排名稳定性检查。
    - `score_explanation` 新增 evidence cap、positive gain、contradiction penalty 等可解释字段，满足 audit 抽查。
- `analysis_results.py`
  - 对齐要求：L3 要求 `confidence_scores_confidence_propagation` 的正式主键为 `id`；`robustness_checks` 必须被正式 analysis snapshot 捕获。
  - 落地方式：把 table spec 中 confidence 主键改为 `id`，并把 `robustness_checks` 注册到 phase2 analysis registry，保证 downstream snapshot 能看到非空正式审计对象。
- `representative_claim_writing.py`
  - 对齐要求：L7 要求 representative 要么是科学论断，要么显式记 `representative_generation_failed`；L5 要求垃圾文本不能进入最终报告。
  - 落地方式：
    - 对 anchor/top claim 先做 scientific-claim gate，拦截截断比较句、章节过渡句、metadata/residue。
    - 若原 claim 不合格，则优先从同 claim 的 `exact_quote` / evidence sentence 中重写；若 anchor 仍不合格，则在 cluster 内换取下一个合格 member。
    - 若整个 cluster 都无法得到高质量 representative，则输出 `Representative claim unavailable: representative_generation_failed` 并在 `quality_flags` 中记录 `representative_generation_failed`，而不是把垃圾原文抬升进正式报告。
- `execute-report-v23.md`
  - 对齐要求：按 execute 规范逐条对账 diagnosis `what_to_fix / acceptance_checklist`，并诚实记录未覆盖项。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `补齐 ConfidencePropagation 的正式审计对象，并收紧 propagation 公式，消除 B1/B2` | 在 `build_confidence_outputs()` 内同时产出 `confidence_scores_confidence_propagation` 和 `robustness_checks` | ✅ 已落地 | `confidence_propagation.py`：返回值新增 `robustness_checks`，每轮及扰动后都写正式审计 row | - |
| group_1 `补齐 ConfidencePropagation 的正式审计对象，并收紧 propagation 公式，消除 B1/B2` | `robustness_checks` 至少要记录 iteration / perturbation / rank-change-or-equivalent stability evidence | ✅ 已落地 | `confidence_propagation.py`：新增 `iteration / perturbation_pct / kendall_tau / is_stable / rank_changes` | - |
| group_1 `补齐 ConfidencePropagation 的正式审计对象，并收紧 propagation 公式，消除 B1/B2` | 把当前 raw relation-flow + `min(0.99, ...)` 饱和公式改成有界、neighbor-normalized、evidence-aware 的 propagation | ✅ 已落地 | `confidence_propagation.py`：新增 `_neighbor_signal / _positive_gain / _contradiction_penalty / _evidence_aware_confidence_cap / _bounded_propagated_score` | - |
| group_1 `补齐 ConfidencePropagation 的正式审计对象，并收紧 propagation 公式，消除 B1/B2` | 使单 evidence claim 不能仅凭高 relation degree 升到 0.99，且带 `cross_contradict>0` 的 claim 不会被无条件顶满 | ✅ 已落地 | `confidence_propagation.py`：evidence-aware cap + contradiction-weighted penalty；filtered replay 结果 `evidence_count=1 & >=0.99 = 0`、`cross_contradict>0 & >=0.99 = 0` | - |
| group_1 `补齐 ConfidencePropagation 的正式审计对象，并收紧 propagation 公式，消除 B1/B2` | 然后把 `robustness_checks` 注册进 analysis snapshot | ✅ 已落地 | `analysis_results.py`：新增 `AnalysisTableSpec("robustness_checks", "phase2", "robustness_checks", "id")` | - |
| group_2 `给 RepresentativeClaimWriting 增加高质量 representative gate，阻断垃圾文本进入 final report` | 在 representative 生成处加入科学论断 gate：对 anchor/top claim 先做垃圾文本判定（截断、章节过渡句、投稿提示、残缺比较句等） | ✅ 已落地 | `representative_claim_writing.py`：新增 `_is_scientific_claim`、`TRANSITIONAL_PHRASES`、`FRAGMENT_PATTERNS` | - |
| group_2 `给 RepresentativeClaimWriting 增加高质量 representative gate，阻断垃圾文本进入 final report` | 若原 claim 不可直接用，优先在 cluster 内换取可回链的高质量 claim，或基于同 cluster evidence/claim 重写 representative | ✅ 已落地 | `representative_claim_writing.py`：新增 `_select_representative_claim`、`_rewrite_from_exact_quote`，优先 anchor，再换 cluster member，再用 quote sentence 重写 | - |
| group_2 `给 RepresentativeClaimWriting 增加高质量 representative gate，阻断垃圾文本进入 final report` | 若仍不能生成，则留下 `representative_generation_failed` 或等价正式失败记录，而不是把原始脏 claim_text 直接写入 `representative_claim` | ✅ 已落地 | `representative_claim_writing.py`：失败时写 `Representative claim unavailable: representative_generation_failed` 并落 `quality_flags` | - |

what_not_to_do 对账：
- group_1 `不要只新增空 robustness_checks 占位行` -> ✅ 未违反（真实写入 3 条稳定性审计 row）
- group_1 `不要只改 report 排序或 cluster 聚合来掩盖错误 confidence` -> ✅ 未违反（未改 `claim_cluster_building.py`/`final_report_assembly.py`）
- group_1 `不要仅靠降低 0.99 上限或删除 contradiction 惩罚来制造收敛` -> ✅ 未违反（采用正规化传播 + evidence-aware cap + contradiction penalty）
- group_2 `不要先在 final_report_assembly.py 做字符串黑名单替换` -> ✅ 未违反
- group_2 `不要先改 claim_cluster_building.py 把单成员 cluster 静默删除` -> ✅ 未违反
- group_2 `不要仅靠 report 层隐藏段落来掩盖 representative 失败` -> ✅ 未违反（失败标记留在 `cluster_details_representative_claim_writing` 正式对象）

## 6. 文件结构确认
- `server/stages/claim_relation_build/confidence_propagation.py`：639 行，✅ 安全。
- `server/infrastructure/db/models/analysis_results.py`：340 行，✅ 安全。
- `server/stages/report_assemble/representative_claim_writing.py`：268 行，✅ 安全。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v23.md`：待写入后低于预算，✅ 安全。

## 7. 验证结果
1. `python -m py_compile server/stages/claim_relation_build/confidence_propagation.py server/infrastructure/db/models/analysis_results.py server/stages/report_assemble/representative_claim_writing.py`
   - 结果：通过。
   - 覆盖：确认 3 个目标模块可被真实解释器加载。
   - 未覆盖：不等于业务链路正确性。
2. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 5fdcff6d-a94e-43e6-8317-6842c6f6bf4b --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理"`
   - 结果：1800000ms 超时；仅留下 `retrieval-context.json / authoritative-paper-ids.json`，未完成全链 authoritative rerun。
   - 覆盖：真实尝试了官方 authoritative rerun。
   - 未覆盖：无法据此把 diagnosis 要求的“official rerun”验收项判为已完成。
3. `python` 过滤 `runs/0d6165cf.../debug/{analysis-snapshot,upstream-snapshot}.json` 后，直接调用 `build_confidence_outputs -> build_claim_clusters -> build_cluster_details -> build_comparison_matrix -> build_controversy_reports -> build_final_report`，生成 replay run `226d7517-6b7a-4919-a84c-1c1c257edae5`
   - 关键结果：`confidence_rows=56`、`robustness_checks=3`、`evidence_count=1 & confidence>=0.99 = 0`、`cross_contradict>0 & confidence>=0.99 = 0`、`confidence_max=0.69`、`clusters=26`、`matrix=260`、`controversies=1`、`report_status=completed`。
   - 覆盖：真实触发了 `ClaimRelationBuild -> ReportAssemble` 目标链路，验证 B1/B2/B3 的直接修复面与下游消费面。
   - 未覆盖：这不是 full authoritative rerun；没有重跑 `PaperIntake -> StructuredPreprocess -> FinalClaimExtract`。
4. `python` 读取 `runs/226d7517-6b7a-4919-a84c-1c1c257edae5/reports/final_report.txt`
   - 关键结果：cluster summary 中不再出现 audit-v22 点名的 3 个垃圾 representative；有 14 个 cluster 显式输出 `Representative claim unavailable: representative_generation_failed`。
   - 覆盖：验证 representative gate / 重写 / failure record 已被 final report 消费。
   - 未覆盖：未证明 full authoritative rerun 在所有上游实时输入上也完全一致。
5. `python` 读取 `analysis_results_table_specs()`
   - 关键结果：`('phase2', 'robustness_checks', 'id')`。
   - 覆盖：确认 `robustness_checks` 已进入正式 analysis registry。

## 8. 链路回归结论
- group_1（A22-B1/A22-B2）
  - `FinalClaimExtract(final_claims/final_evidences)`：✅ 复用 official run `0d6165cf...` 的 authoritative final 输入，filtered replay 得到 `56 final_claims / 56 final_evidences`。
  - `ClaimRelationBuild/CrossPaperRelationJudgement`：✅ 复用同一 official relation 输入，`199` 条 relation 被重新消费。
  - `ClaimRelationBuild/ConfidencePropagation`：✅ replay 真实产出 `56 confidence + 3 robustness_checks`；`evidence_count=1 & confidence>=0.99 = 0`；`cross_contradict>0 & confidence>=0.99 = 0`。
  - `ReportAssemble/ClaimClusterBuilding`：✅ 下游真实重建 `26 clusters / 260 matrix / 1 controversy`，未出现 cluster blocker。
  - 收敛判定：⚠️ **目标链路 replay 已收敛，但 full authoritative rerun 未完成（超时），因此只能认定“代码实现 + 下游 replay 收敛”，不能声称 official rerun 已完成。**
- group_2（A22-B3）
  - `ClaimClusterBuilding`：✅ 复用 group_1 replay 生成的 `26 clusters`。
  - `RepresentativeClaimWriting`：✅ 14 个 cluster 触发 `representative_generation_failed`；其余 cluster 直接用合格 claim 或 exact-quote sentence 重写。
  - `FinalReportAssembly`：✅ replay report 的 cluster summary 已不再出现 `Compared to the standard group, the use of 9]` / `Compared to the standard group, the use of weight gain` / `The results of the BP-lowering arm are discussed further below`。
  - 收敛判定：⚠️ **targeted replay 收敛；official rerun 仍待完成。**

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | official rerun 必须产出非空 `robustness_checks` 正式对象，并能在 `analysis-snapshot.json` 中直接看到 | ❌ 未通过 | 代码和 targeted replay 已得到 `robustness_checks=3`；但 official rerun 命令超时，未形成新的 authoritative `analysis-snapshot.json` | official authoritative rerun 未完成 |
| group_1 | `evidence_count=1` 的 claim 不得再批量饱和到 `global_confidence=0.99`；至少 audit 当前点名的 26 条子集必须消失 | ✅ 通过（targeted replay） | replay 摘要：`evidence_count=1 & confidence>=0.99 = 0` | - |
| group_1 | 带 `cross_contradict>0` 的 claim 不得继续出现 `global_confidence=0.99` 的无解释饱和 | ✅ 通过（targeted replay） | replay 摘要：`cross_contradict>0 & confidence>=0.99 = 0` | - |
| group_1 | cluster aggregate/anchor 不再被 0.99 饱和 confidence 系统性污染 | ✅ 通过（targeted replay） | replay 结果 `confidence_max=0.69`，下游仍稳定生成 `26 clusters / 260 matrix / 1 controversy` | - |
| group_2 | official rerun 的 `cluster_details_representative_claim_writing.representative_claim` 不得再出现 audit-v22 点名的 3 个垃圾 representative | ✅ 通过（targeted replay） | replay cluster details 与 cluster summary 均无 3 个垃圾 representative | - |
| group_2 | 若某 cluster 仍无法生成高质量 representative，必须存在 `representative_generation_failed` 或等价正式失败记录，而不是 raw garbage | ✅ 通过（targeted replay） | replay 中 `representative_generation_failed=14`，final report 出现 14 条 `Representative claim unavailable: representative_generation_failed` | - |
| group_2 | 最终报告 cluster summary 的 representative 句必须仍可回链到 cluster/member claim/evidence | ✅ 通过（targeted replay） | 合格 representative 直接来自 member claim 或 exact-quote sentence；失败 cluster 则显式暴露失败，不再伪装成事实 claim | - |

## 10. commit 记录
- `TBD` `fix confidence robustness audit and representative quality gates for A22 blockers`

## 11. 已解决的 blocking issues
- `A22-B1`：代码层已解决；targeted replay 已真实产出 `robustness_checks=3`，且 analysis registry 已注册该正式对象。
- `A22-B2`：代码层已解决；targeted replay 中 `evidence_count=1 & confidence>=0.99 = 0`，`cross_contradict>0 & confidence>=0.99 = 0`。
- `A22-B3`：targeted replay 已解决；cluster summary 不再输出 audit-v22 点名的 3 个垃圾 representative，失败 cluster 改为显式 `representative_generation_failed`。

## 12. 未解决的问题
- `official authoritative rerun` 仍未完成：`scripts/run_authoritative_topic_acceptance.py` 在 1800000ms 内超时，因此 diagnosis 要求中带 “official rerun” 的验收项仍有缺口。
- 工作树中存在与本轮无关的已修改资产（多份 `paper-assets/*/parse/mineru/result.zip`、`.cache/`、`.codex`）；本轮不会纳入 commit。

## 13. 分歧说明
- 无实现方向分歧：修复顺序与 diagnosis-v22 `fix_order` 一致，仍先修 `ConfidencePropagation + analysis_results`，再修 `RepresentativeClaimWriting`。
