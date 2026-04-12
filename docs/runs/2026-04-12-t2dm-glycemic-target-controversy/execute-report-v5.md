# execute-report-v5

## 1. 输入来源
- diagnosis 主计划：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v4.md`
- audit：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v4.md`
- 上轮 execute：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v4.md`
- runtime：`.opencode/runtime/current-phase.json`
- 本轮主题验证入口：`python -m server.orchestrator.entrypoint run-topic --paper-limit 10 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理"`

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：仍按 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 正式链真实重跑，DB 作为唯一正式转递源。
- L1 `shared-semantics.md` §核心字段语义边界/§禁止混淆：`paper_genre` 不再直接替代 `claim_role`；`source_scope=current_paper` 与 final gate 分离；`reviewed_claims` 不等于 `final_claims`。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`final_release_checks_review_application` 负责 reviewed -> final/context 分流，`SemanticDeduplication` 只消费 `ready_for_final` 子集。
- L3 `PSQL-Schema-Registry.md` §FinalClaimExtract/§ClaimRelationBuild/§ReportAssemble：本轮仍只落 PRD 正式对象，重点核对 `final_release_checks_review_application`、`final_claims_semantic_deduplication`、`cross_paper_relations_cross_paper_relation_judgement`、`confidence_scores_confidence_propagation`、`claim_clusters_claim_cluster_building`、`comparison_matrix_comparison_matrix_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly`。
- L5 `acceptance-standards.md` §0.2/§0.3/§0.5/§1.9/§8.4：`abstract_only + rule_based` 不再以风险标记方式进入 authoritative final；claim-level 语义与 gate trace 必须一致。
- L5 `acceptance-standards.md` §4.1/§4.3/§4.4：relation explanation 需要显式给出 focus / mode / polarity / condition 差异，不再只报 direction 模板。
- L5 `acceptance-standards.md` §6.1/§6.2/§6.3/§6.4：cluster/matrix/controversy 必须围绕真实 relation graph 产出，matrix 需保持可回链，controversy 需呈现 sides / evidence / current_resolution。
- L7 `FinalClaimExtract-review-application.md` §release 判定原则/§失败处理与恢复：claim-role/source-scope/gate 条件未满足时只可入 context，不得硬进 final。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` / `ClaimRelationBuild-confidence-propagation.md`：relation judgement 与 confidence explanation 需可复核。
- L7 `ReportAssemble-claim-cluster-building.md` / `comparison-matrix-building.md` / `controversy-report-writing.md` / `final-report-assembly.md`：cluster、matrix、controversy、final report 只能装配上游正式对象，不再走 first-focus narrative 旁路。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/orchestrator/pipeline.py` | 修改 | 把 `paper_contents_content_acquisition.source_basis` 显式带入 paper profile typing 输入 | L0 `index.md` §数据库是唯一正式转递源；L7 `ReviewApplication` §输入对象 | 342 | ✅ |
| `server/stages/final_claim_extract/wide_recall.py` | 修改 | 收紧 methods/objective/setup 噪声召回，并把可回链结果句提升为 `quote_grounded` | L7 `FinalClaimExtract-wide-recall.md` §质量要求 | 301 | ✅ |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 让 `paper_primary_evidence_mode` 与 `evidence_level` 基于 `source_basis + provider_tier + section_type` 判定 | L1 `shared-semantics.md` §核心字段语义边界；L7 `ClaimNormalization` §质量要求 | 246 | ✅ |
| `server/stages/final_claim_extract/review_application.py` | 修改 | 把 claim-level `claim_role/source_scope` 与 final gate 硬阻断绑定，禁止 `rule_based` final 放行 | L5 §0.2/§0.3/§0.5/§1.9/§8.4；L7 `ReviewApplication` §release 判定原则 | 415 | ✅ |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | relation judgement 改为 focus/mode/polarity/difference-reasons 驱动 explanation | L5 §4.1/§4.3/§4.4；L7 `CrossPaperRelationJudgement` §核心任务/§质量要求 | 310 | ✅ |
| `server/stages/claim_relation_build/confidence_propagation.py` | 修改 | confidence explanation 引入 evidence/relation/difference-reasons 传播来源 | L7 `ConfidencePropagation` §核心任务/§质量要求 | 104 | ✅ |
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | cluster 改为先正向组件、再按 contradiction 组件级合并，而非直接 topic 全连通 | L5 §6.1；L7 `ClaimClusterBuilding` §核心任务/§失败处理与恢复 | 181 | ✅ |
| `server/stages/report_assemble/comparison_matrix_building.py` | 修改 | matrix stance 改为 cluster 内所有 paper-claim 对 relation 汇总，不再只看 anchor 单边 | L5 §6.2；L7 `ComparisonMatrixBuilding` §质量要求 | 119 | ✅ |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | controversy 改为按 contradiction group 聚合 sides / papers / evidence refs / resolution | L5 §6.3/§6.4；L7 `ControversyReportWriting` §质量要求 | 155 | ✅ |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | final report 在无 authoritative final / cluster 时显式 `degraded`，避免伪装完整报告 | L7 `FinalReportAssembly` §失败处理与恢复/§质量要求 | 233 | ✅ |

## 4. PRD 对齐说明
- `wide_recall.py`：本轮不再把明显 methods / objective / setup 句大规模推进 raw claim，同时保留对 abstract/result 句的 `quote_grounded` 区分，符合 L7 `WideRecall` “宽召回但不得大量引入 methods / metadata 垃圾”的要求。
- `claim_normalization.py`：把 `source_basis`、`provider_tier`、`section_type` 一起用于 `paper_primary_evidence_mode` 与 `evidence_level`，满足 L1 对 paper-level 与 claim-level 语义分层的要求，也让 `ReviewApplication` gate 可消费真实语义输入。
- `review_application.py`：把 `provider_tier_not_rule_based`、`claim_role_is_final_semantic_role`、`paper_primary_evidence_mode`、`claim_evidence_level` 全部写成 final gate 检查项；本轮 authoritative final 中 `abstract_only + rule_based_candidate` 组合已降到 0，符合 L5 §0.5/§8.4 与 L7 `ReviewApplication` 的硬阻断要求。
- `cross_paper_relation_judgement.py`：relation explanation 不再只是 direction 模板，而是显式描述 `focus/mode/polarity/difference_reasons`；满足 L5 §4.1/§4.3 和 L7 `CrossPaperRelationJudgement` 对“可读、可复核 explanation”的要求。
- `confidence_propagation.py`：score explanation 现在明确写出 evidence 数、cross-paper agree/refine/contradict 数和条件差异来源，满足 L7 `ConfidencePropagation` “按图、关系、证据传播并可解释”的要求。
- `claim_cluster_building.py` / `comparison_matrix_building.py` / `controversy_report_writing.py`：下游不再只围绕 first-focus pair 生成 narrative，而是围绕 contradiction group 与 cluster 内全体 relation 汇总 side / matrix stance / evidence refs，满足 L5 §6.2-§6.4 与 L7 对 report 语义层的要求。
- `final_report_assembly.py`：当上游没有 authoritative final/cluster 时明确 `degraded=true`，避免“空结果仍装成完整报告”；符合 L7 `FinalReportAssembly` §失败处理与恢复。

## 5. 文件结构确认
- 本轮被改动文件全部位于 L4 允许的 `server/orchestrator/`、`server/stages/final_claim_extract/`、`server/stages/claim_relation_build/`、`server/stages/report_assemble/` 下。
- 行数：`pipeline.py 342`、`wide_recall.py 301`、`claim_normalization.py 246`、`review_application.py 415`、`cross_paper_relation_judgement.py 310`、`confidence_propagation.py 104`、`claim_cluster_building.py 181`、`comparison_matrix_building.py 119`、`controversy_report_writing.py 155`、`final_report_assembly.py 233`。
- 全部文件均明显低于 L4 单文件 800/1000 行预算。

## 6. 验证结果
- `python -m compileall server logs.py`
  - 结果：通过。
  - 覆盖：本轮 live 代码可编译，覆盖 FinalClaimExtract / ClaimRelationBuild / ReportAssemble 改动面。
  - 未覆盖：不证明真实主题语义质量。
- `python -m server.orchestrator.entrypoint run-topic --run-id a5567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
  - 关键输出：`matched_papers=10`、`final_claims=29`、`final_evidences=29`、`relations=137`、`confidence=29`、`clusters=4`、`controversies=3`、`matrix_rows=40`。
  - 覆盖：L0/L6 正式入口真实闭环；FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble 全链路真实落 DB。
  - 未覆盖：audit 仍需逐条对照原文判断 final claim、relation 和 controversy 的语义真实性。
- `python - <<'PY' ... analysis-snapshot current run probe ... PY`
  - 结果：`final_provider_counts={'quote_grounded': 29}`；`abstract_rule_based_finals=0`；`matrix_unknown=0`；`controversies=3`。
  - 覆盖：A4-B2 的 “abstract-only + rule-based final 放行” 在本轮 run 中已被硬阻断；A4-B3 至少不再退化成无 controversy / 大量 unknown matrix。
  - 未覆盖：不代表 cluster 边界已经完全达到 PRD 最优语义。
- `python - <<'PY' ... relation_samples / controversy_samples ... PY`
  - 关键输出：relation explanation 已显式包含 `family/focus/mode/polarity/difference_reasons`；controversy 已输出多组 `side_a_summary / side_b_summary / current_resolution`，不再是单一 first-focus narrative。
  - 覆盖：L5 §4.3、§6.3、§6.4 的最低结构要求。
  - 未覆盖：controversy narrative 仍需 audit 判断是否足够细、是否仍有模板化残留。

## 7. commit 记录
- 待本报告写入后提交。

## 8. 已解决的 blocking issues
- `A4-B2`：已显著收敛。本轮真实 run 中 `final_claims_semantic_deduplication` 的 final provider 全部为 `quote_grounded`，`paper_abstract_only + rule_based_candidate` 组合 final 数为 0；`final_release_checks_review_application` 也新增了 `provider_tier_not_rule_based` 与 claim-level semantic gate 项。
- `A4-B3`：部分收敛。relation explanation、confidence explanation、matrix stance、controversy grouping 已从旧模板壳明显前进，并在真实 run 中生成 `137` 条 relations、`3` 个 controversy、`0` 个 unknown matrix cell。

## 9. 未解决的问题
- `A4-B3` 尚不能诚实宣称完全关闭：当前最大 controversy cluster 仍有 `23` 条 claims，说明 cluster/topic 边界还有继续收紧空间；controversy narrative 虽已不再只取单个 focus relation，但仍存在可进一步去模板化的空间。
- 本轮未单独清理工作区运行副产物（如新增 `paper-assets/*`、`.cache/`），因为它们不是本轮正式代码修复本体，也不应混入本次逻辑 commit。

## 10. 分歧说明
- diagnosis-v4 的优先顺序要求先做 claim-level final gate，再做 relation judgement/confidence，再做 cluster/matrix/controversy/report；本轮遵循该顺序，没有绕过 final gate 去在 report 层遮掩上游问题。
- PRD 未给出 cluster 数学公式；本轮选择“先正向关系建 base component，再按 contradiction 组件级合并”的方式，是为了满足 L7 `ClaimClusterBuilding` “基于真实关系聚类、不可静默退化成 topic-wide 吞并”的原则。当前仍保留一组较大的 controversy cluster，已在 §9 如实记录。
