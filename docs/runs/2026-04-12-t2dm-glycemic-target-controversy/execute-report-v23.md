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
2. `python -m server.orchestrator.entrypoint run-topic --run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
   - 结果：通过；官方 authoritative rerun 真实完成。
   - 关键输出：`final_claims=60`、`final_evidences=60`、`relations=220`、`confidence=60`、`robustness_checks=3`、`clusters=26`、`matrix=260`、`controversy=1`、`report_status=completed`。
   - 覆盖：真实重跑 `PaperIntake -> ... -> ClaimRelationBuild -> ReportAssemble` 全链 authoritative run，覆盖 diagnosis-v22 的 official rerun 要求。
   - 未覆盖：audit 仍可独立复跑并抽检 claim/relation 语义质量。
3. `python` 读取 `runs/0d6165cf-d8c2-4340-871c-f623b8d387f2/debug/analysis-snapshot.json` 并按 `run_id` 过滤
   - 关键结果：`confidence_rows=60`、`robustness_rows=3`、`evidence_count=1 & global_confidence=0.99 = 0`、`cross_contradict>0 & global_confidence=0.99 = 0`、`max_confidence=0.69`。
   - 覆盖：直接验证 A22-B1/A22-B2 的核心 acceptance 条件。
   - 未覆盖：不代替 audit 对 ranking 合理性的人工抽检。
4. `python` 读取同一 `analysis-snapshot.json` 中 `cluster_details_representative_claim_writing`
   - 关键结果：26 个 cluster detail 中，`representative_generation_failed=14`、`representative_claim_rewritten=4`；`Compared to the standard group, the use of 9]` / `Compared to the standard group, the use of weight gain` / `The results of the BP-lowering arm are discussed further below` 均不再出现在 `representative_claim` 字段。
   - 覆盖：验证 representative gate / rewrite / failed semantics 已真实落到正式对象。
   - 未覆盖：不等于 upstream `final_claims_semantic_deduplication.claim_text` 已整体清洁。
5. `python` 读取 `runs/0d6165cf-d8c2-4340-871c-f623b8d387f2/reports/final_report.txt`
   - 关键结果：cluster summary 中不再出现 audit-v22 点名的 3 个垃圾 representative；报告里出现 14 条 `Representative claim unavailable: representative_generation_failed`；但 claim inventory 仍残留 `The results of the BP-lowering arm are discussed further below`。
   - 覆盖：验证 representative 修复已被 final report 的 cluster summary 消费，并暴露了 residual upstream final-claim-text 风险。
   - 未覆盖：不能据此声称 A22-B3 在最终报告层完全收敛。
6. `python` 读取 `analysis_results_table_specs()`
   - 关键结果：`('phase2', 'robustness_checks', 'id')`。
   - 覆盖：确认 `robustness_checks` 已进入正式 analysis registry。

## 8. 链路回归结论
- group_1（A22-B1/A22-B2）
  - `FinalClaimExtract(final_claims/final_evidences)`：✅ official authoritative run `0d6165cf...` 真实产出 `60 final_claims / 60 final_evidences`。
  - `ClaimRelationBuild/CrossPaperRelationJudgement`：✅ 同轮 authoritative run 真实产出 `220 cross_paper_relations_cross_paper_relation_judgement`。
  - `ClaimRelationBuild/ConfidencePropagation`：✅ authoritative run 真实产出 `60 confidence + 3 robustness_checks`；`evidence_count=1 & confidence=0.99 = 0`；`cross_contradict>0 & confidence=0.99 = 0`。
  - `analysis snapshot registry`：✅ `analysis_results_table_specs()` 已注册 `robustness_checks`，且 authoritative snapshot 中可直接看到 `robustness_checks=3`。
  - `ReportAssemble/ClaimClusterBuilding`：✅ 下游 authoritative 消费仍稳定：`26 clusters / 260 matrix / 1 controversy / report_status=completed`。
  - 收敛判定：✅ **A22-B1 / A22-B2 已在 official authoritative run 收敛。**
- group_2（A22-B3）
  - `ClaimClusterBuilding`：✅ authoritative run 真实生成 `26 clusters`。
  - `RepresentativeClaimWriting`：✅ authoritative run 中 `14` 个 cluster 触发 `representative_generation_failed`，`4` 个 cluster 触发 `representative_claim_rewritten`；3 个 audit-v22 点名垃圾文本均已从 `representative_claim` 字段消失。
  - `FinalReportAssembly`：⚠️ cluster summary 已不再暴露 3 个垃圾 representative，但 `final_report.txt` 的 claim inventory 仍包含 `The results of the BP-lowering arm are discussed further below`，说明 upstream final-claim text 风险仍会在报告其他 section 暴露。
  - 收敛判定：⚠️ **representative layer 已收敛，但 A22-B3 在最终报告全文层未完全收敛。**

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | official rerun 必须产出非空 `robustness_checks` 正式对象，并能在 `analysis-snapshot.json` 中直接看到 | ✅ 通过 | authoritative run `0d6165cf...`：`analysis-snapshot.json` 过滤 `run_id` 后 `robustness_checks=3` | - |
| group_1 | `evidence_count=1` 的 claim 不得再批量饱和到 `global_confidence=0.99`；至少 audit 当前点名的 26 条子集必须消失 | ✅ 通过 | authoritative snapshot：`evidence_count=1 & global_confidence=0.99 = 0` | - |
| group_1 | 带 `cross_contradict>0` 的 claim 不得继续出现 `global_confidence=0.99` 的无解释饱和 | ✅ 通过 | authoritative snapshot：`cross_contradict>0 & global_confidence=0.99 = 0` | - |
| group_1 | cluster aggregate/anchor 不再被 0.99 饱和 confidence 系统性污染 | ✅ 通过 | authoritative run：`max_confidence=0.69`，下游仍稳定生成 `26 clusters / 260 matrix / 1 controversy` | - |
| group_2 | official rerun 的 `cluster_details_representative_claim_writing.representative_claim` 不得再出现 audit-v22 点名的 3 个垃圾 representative | ✅ 通过 | authoritative `cluster_details_representative_claim_writing` 过滤 `run_id` 后，3 个垃圾文本均不再出现于 `representative_claim` | - |
| group_2 | 若某 cluster 仍无法生成高质量 representative，必须存在 `representative_generation_failed` 或等价正式失败记录，而不是 raw garbage | ✅ 通过 | authoritative snapshot：`representative_generation_failed=14`，对应 `final_report.txt` 出现 14 条 failure notice | - |
| group_2 | 最终报告 cluster summary 的 representative 句必须仍可回链到 cluster/member claim/evidence | ✅ 通过 | authoritative snapshot 示例 cluster `8c67c80f-...`：rewrite 后 representative 仍带 `representative_evidence_refs=['5baf097c-24ca-4b2b-b90b-810be56c3b69']`；失败 cluster 则显式暴露失败而不伪装事实 claim | - |

## 10. commit 记录
- `c809ed6` `docs: record A22 execute validation and residual B3 risk`

## 11. 已解决的 blocking issues
- `A22-B1`：已解决；official authoritative run `0d6165cf...` 真实产出 `robustness_checks=3`，且 analysis registry 已注册该正式对象。
- `A22-B2`：已解决；official authoritative run 中 `evidence_count=1 & confidence>=0.99 = 0`，`cross_contradict>0 & confidence>=0.99 = 0`。
- `A22-B3`：⚠️ 已部分解决；representative layer 已修复，但最终报告全文仍因 upstream dirty final claim text 残留 1 处 `The results of the BP-lowering arm are discussed further below`。

## 12. 未解决的问题
- `A22-B3` 仍未完全收敛：official `final_report.txt` 虽已移除 3 个垃圾 representative 的 cluster summary 暴露，但 claim inventory 仍包含 `The results of the BP-lowering arm are discussed further below`。这不是 `RepresentativeClaimWriting` 本层继续复制垃圾 representative，而是 upstream `final_claims_semantic_deduplication.claim_text` 污染仍在 `FinalReportAssembly` 其他 section 暴露。
- 工作树中存在与本轮无关的已修改资产（多份 `paper-assets/*/parse/mineru/result.zip`、`.cache/`、`.codex`）；本轮不会纳入 commit。

## 13. 分歧说明
- 无实现方向分歧：修复顺序与 diagnosis-v22 `fix_order` 一致，仍先修 `ConfidencePropagation + analysis_results`，再修 `RepresentativeClaimWriting`。
