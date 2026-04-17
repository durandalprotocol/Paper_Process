---
id: object_lifecycle_table
label: 对象周期表
order: 15
parent_id: architecture_root
stage_type: control
main_semantic: ObjectLifecycleTable
sub_semantic: UnifiedObjectLifecycle
outputs:
  - unified_object_lifecycle_table
---

# 对象周期表

本文档是正式对象命名、对象生命周期与阶段归属的唯一汇总口径；各阶段 `index.md` 与模块 `数据库写入` 章节只保留引用，不再重复定义对象生命周期。共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [shared-semantics.md](./shared-semantics.md) 为准；各对象的 PostgreSQL 表与字段定义统一以《PSQL-Schema-Registry.md》为准。为降低查阅成本，统一注册文档仍只保留这一份，但在文档内部按大阶段分组展示。

## 使用规则

- 本文档只回答三类问题：对象在哪一层、生命周期是什么、下游能否把它当正式结果消费。
- 字段定义、字段边界与禁止混淆项不在本文重写，统一回到 [shared-semantics.md](./shared-semantics.md)。
- 表结构、字段类型、主键与索引不在本文展开，统一回到 [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md)。

## PaperIntake

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `papers_paper_retrieval` | 正式 / 入口主记录 / 可跨 run 复用 | `PaperIntake` -> `ContentAcquisition` / `AssetNormalization` |
| `run_paper_links_paper_retrieval` | 正式 / run 级论文关联与状态对象 | `PaperIntake` -> `ContentAcquisition` / `MineruStructuredExtraction` |
| `paper_contents_content_acquisition` | 正式 / 解析前内容状态对象 | `PaperIntake` -> `PluginPreprocess` / `PaperParse` |

## PluginPreprocess

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `plugin_prepared_assets_asset_normalization` | 正式 / parse 前稳定资产对象 | `PluginPreprocess` -> `PaperParse` |
| `plugin_preprocess_jobs_asset_normalization` | 正式 / 预处理决策与检查日志 | `PluginPreprocess` -> 编排器 / 审计 |
| `parse_input_manifests_asset_normalization` | 正式 / MinerU 输入 manifest | `PluginPreprocess` -> `PaperParse` |

## PaperParse

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `paper_parses_mineru_structured_extraction` | 正式 / parse 元信息与 bundle 索引 | `PaperParse` -> `StructuredPreprocess` |
| `parse_bundles_mineru_structured_extraction` | 正式 / MinerU 多源 parse 大对象资产索引层 | `PaperParse` -> `StructuredPreprocess` |

## StructuredPreprocess

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `canonical_text_nodes_physical_splitting` | 正式 / parse 多源融合后的文本骨架层 | `StructuredPreprocess` -> `TextCleaning` |
| `canonical_table_bundles_physical_splitting` | 正式 / parse 多源融合后的表格 bundle 骨架层 | `StructuredPreprocess` -> `TableStructuring` |
| `canonical_image_bundles_physical_splitting` | 正式 / parse 多源融合后的图像 bundle 骨架层 | `StructuredPreprocess` -> `ImageUnderstanding` |
| `block_index_physical_splitting` | 正式 / canonical 对象顺序与 lineage 索引层 | `StructuredPreprocess` -> `ChunkFusion` |
| `clean_texts_text_cleaning` | 正式 / 文本清洗语义层 | `StructuredPreprocess` -> `ChunkFusion` / `CrossSourceValidation` / `WideRecall` |
| `clean_tables_table_structuring` | 正式 / 表格结构化语义层 | `StructuredPreprocess` -> `ChunkFusion` / `CrossSourceValidation` / `WideRecall` |
| `table_vectors` | 辅助 / 附属于 `clean_tables_table_structuring` | `StructuredPreprocess` -> 向量召回 / 审计 |
| `clean_images_image_understanding` | 正式 / 图像理解语义层 | `StructuredPreprocess` -> `ChunkFusion` / `CrossSourceValidation` / `WideRecall` |
| `image_vectors` | 辅助 / 附属于 `clean_images_image_understanding` | `StructuredPreprocess` -> 向量召回 / 审计 |
| `fused_chunks_chunk_fusion` | 正式 / 统一 chunk 主消费层 | `StructuredPreprocess` -> `FinalClaimExtract` |
| `chunk_vectors` | 辅助 / 附属于 `fused_chunks_chunk_fusion` | `StructuredPreprocess` -> 向量召回 / 聚类 |
| `cross_source_flags_cross_source_validation` | 正式 / 跨源风险层 | `StructuredPreprocess` -> `FinalClaimExtract` / `ClaimRelationBuild` |

## FinalClaimExtract

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `paper_profiles_document_typing` | 正式 / 论文级语义画像层 / 不直接作为 claim 结果消费 | `FinalClaimExtract` -> `ReviewApplication` / `ReportAssemble` |
| `raw_claims_wide_recall` | 中间 / 宽口径 claim 候选层 / 不得直接作为正式 claim 消费；可附带上游 `warning_signals` | `FinalClaimExtract` -> `EmbeddingClusterRecall` / `MergeRefinement` / `ReviewApplication` |
| `evidence_candidates_wide_recall` | 中间 / 宽口径 evidence 候选层 | `FinalClaimExtract` -> `MergeRefinement` / `ReviewApplication` |
| `entity_mentions_wide_recall` | 中间 / 宽口径实体候选层 | `FinalClaimExtract` -> `ClaimNormalization` |
| `claim_statistics_wide_recall` | 中间 / 宽召回统计与质量观测层 | `FinalClaimExtract` -> 审计 / 调参 |
| `claim_vectors_embedding_cluster_recall` | 中间 / claim 向量层 | `FinalClaimExtract` -> `EmbeddingClusterRecall` / `SemanticDeduplication` |
| `intra_clusters_embedding_cluster_recall` | 中间 / 论文内聚类层 | `FinalClaimExtract` -> `MergeRefinement` |
| `intra_cluster_members_embedding_cluster_recall` | 辅助 / 附属于 `intra_clusters_embedding_cluster_recall` | `FinalClaimExtract` -> `MergeRefinement` / 审计 |
| `cross_clusters_embedding_cluster_recall` | 中间 / 跨论文聚类层 | `FinalClaimExtract` -> `MergeRefinement` |
| `cross_cluster_members_embedding_cluster_recall` | 辅助 / 附属于 `cross_clusters_embedding_cluster_recall` | `FinalClaimExtract` -> `MergeRefinement` / 审计 |
| `intra_arbitration_log_embedding_cluster_recall` | 辅助 / 附属于 `intra_clusters_embedding_cluster_recall` | `FinalClaimExtract` -> 审计 |
| `cross_arbitration_log_embedding_cluster_recall` | 辅助 / 附属于 `cross_clusters_embedding_cluster_recall` | `FinalClaimExtract` -> 审计 |
| `cluster_recalls_embedding_cluster_recall` | 中间 / 聚类召回结果层 | `FinalClaimExtract` -> `MergeRefinement` / `ReviewApplication` |
| `coverage_gaps_embedding_cluster_recall` | 中间 / coverage gap 反馈层 | `FinalClaimExtract` -> `ReviewApplication` / `FeedbackOrchestration` |
| `supplement_extractions_embedding_cluster_recall` | 辅助 / 附属于 `coverage_gaps_embedding_cluster_recall` | `FinalClaimExtract` -> `ReviewApplication` / 审计 |
| `merged_claims_merge_refinement` | 中间 / claim 归并层 / 可附带 merge 风险 `warning_signals` | `FinalClaimExtract` -> `ClaimNormalization` / `ReviewApplication` |
| `merged_claim_sources_merge_refinement` | 中间 / merged claim 溯源层 | `FinalClaimExtract` -> 审计 |
| `normalized_claims_claim_normalization` | 中间 / claim 规范化层 / 必须保留并传递上游 `warning_signals` | `FinalClaimExtract` -> `ReviewApplication` |
| `normalization_log_claim_normalization` | 辅助 / 附属于 `normalized_claims_claim_normalization` | `FinalClaimExtract` -> 审计 |
| `atomization_log_claim_normalization` | 辅助 / 附属于 `normalized_claims_claim_normalization` | `FinalClaimExtract` -> 审计 |
| `entity_registry_claim_normalization` | 正式 / 实体注册层 | `FinalClaimExtract` -> `ClaimRelationBuild` / `ReportAssemble` |
| `entity_aliases_claim_normalization` | 辅助 / 附属于 `entity_registry_claim_normalization` | `FinalClaimExtract` -> 规范化 / 审计 |
| `entity_registry_claim_links_claim_normalization` | 中间 / 实体到 claim 关联层 | `FinalClaimExtract` -> `ClaimRelationBuild` / 审计 |
| `review_recalls_review_application` | 中间 / 审核输入召回层 | `FinalClaimExtract` -> `ReviewApplication` |
| `review_results_review_application` | 中间 / 审核判定层 / 只给出 review 裁决，不直接代表 final release | `FinalClaimExtract` -> 审计 |
| `review_quality_flags_review_application` | 辅助 / 附属于 `review_results_review_application` | `FinalClaimExtract` -> 审计 |
| `causal_language_flags_review_application` | 辅助 / 附属于 `review_results_review_application` | `FinalClaimExtract` -> 审计 |
| `population_scope_flags_review_application` | 辅助 / 附属于 `review_results_review_application` | `FinalClaimExtract` -> 审计 |
| `revision_deltas_review_application` | 辅助 / 附属于 `review_results_review_application` | `FinalClaimExtract` -> 审计 |
| `review_notes_review_application` | 中间 / 审核说明与问题记录层 | `FinalClaimExtract` -> `FeedbackOrchestration` / 审计 |
| `reviewed_claims_review_application` | 中间 / 审核放行 claim 层 / 可继续处理但不等同最终正式结果 | `FinalClaimExtract` -> `SemanticDeduplication` |
| `reviewed_evidences_review_application` | 中间 / 审核放行 evidence 层 | `FinalClaimExtract` -> `SemanticDeduplication` |
| `final_release_checks_review_application` | 中间 / reviewed -> final/context 分流 gate trace 层 / 正式消费上游 `warning_signals` 并落为审批检查项 | `FinalClaimExtract` -> `SemanticDeduplication` / 审计 |
| `context_claims_reference_context` | 正式 / 上下文保留 claim 层 / 不进入当前论文 authoritative final set | `FinalClaimExtract` -> `ReportAssemble` / 审计 |
| `context_evidences_reference_context` | 正式 / `context_claims_reference_context` 对应 evidence 层 / 不参与 `final_claims_semantic_deduplication` 建图闭环 | `FinalClaimExtract` -> `ReportAssemble` / 审计 |
| `dedup_candidates_semantic_deduplication` | 中间 / 去重候选层 | `FinalClaimExtract` -> `SemanticDeduplication` |
| `dedup_actions_semantic_deduplication` | 中间 / 去重判定日志层 | `FinalClaimExtract` -> 审计 / lineage 重建 |
| `dedup_groups_semantic_deduplication` | 中间 / 去重分组 lineage 层 | `FinalClaimExtract` -> `final_*` 重建 |
| `dedup_group_members_semantic_deduplication` | 辅助 / 附属于 `dedup_groups_semantic_deduplication` | `FinalClaimExtract` -> 审计 |
| `dedup_decisions_semantic_deduplication` | 辅助 / 附属于 `dedup_groups_semantic_deduplication` | `FinalClaimExtract` -> 审计 |
| `dedup_removals_semantic_deduplication` | 中间 / 去重移除 lineage 层 | `FinalClaimExtract` -> 审计 / `final_*` 重建 |
| `final_claims_semantic_deduplication` | 正式 / authoritative `final_claims_semantic_deduplication` 层 | `FinalClaimExtract` -> `ClaimRelationBuild` / `ReportAssemble` |
| `final_evidences_semantic_deduplication` | 正式 / authoritative `final_evidences_semantic_deduplication` 层 | `FinalClaimExtract` -> `ClaimRelationBuild` / `ReportAssemble` |
| `final_statistics` | 辅助 / 附属于 `final_claims_semantic_deduplication` | `FinalClaimExtract` -> 审计 |

## FinalClaimExtract 对象流转约束

```text
raw_claims/evidence_candidates
  -> merged_claims
  -> normalized_claims
  -> review_results + reviewed_claims/reviewed_evidences
  -> final_release_checks
  -> (a) context_claims/context_evidences
     or
     (b) dedup_candidates -> final_claims/final_evidences
```

- `raw_claims_wide_recall`、`merged_claims_merge_refinement`、`normalized_claims_claim_normalization` 都属于中间层，不得被下游直接当成 authoritative `final_claims_semantic_deduplication` 集合消费。
- `raw_claims_wide_recall`、`merged_claims_merge_refinement`、`normalized_claims_claim_normalization` 可以产生或继续携带 `warning_signals`，但这些对象层本身**没有** final/context 裁决权。
- `ClaimNormalization` 是 split / atomization 的唯一正式发生层；`ReviewApplication` 不得在一条 `normalized_claims_claim_normalization` 上继续拆出多条 `reviewed_claims_review_application`。
- `reviewed_claims_review_application` 表示“已经过 review，可以继续进入 release 判断”的对象层；它本身不承诺一定能进入 `final_claims_semantic_deduplication`。
- `final_release_checks_review_application` 负责记录 `reviewed_claims_review_application` 被送往 `final_claims_semantic_deduplication` 还是 `context_claims_reference_context` 的 gate 轨迹；它是分流 gate 对象，不是新的正式 claim 表，同时必须显式消费来自 `raw_claims / merged_claims / normalized_claims` 的 `warning_signals`。
- `context_claims_reference_context` / `context_evidences_reference_context` 是正式保留层，用于 report、audit、lineage 追踪；它们不得被 `ClaimRelationBuild` 当成当前论文正式结论集输入。
- `SemanticDeduplication` 只应消费 final-eligible `reviewed_claims_review_application` 子集；不得把 `context_claims_reference_context` 重新提升为 authoritative `final_claims_semantic_deduplication`。
- `SemanticDeduplication` 可以保留并追踪上游风险信号，但不得绕过 `final_release_checks_review_application` 重新解释或忽略已经形成的审批结论。

## ClaimRelationBuild

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `graph_nodes_graph_construction` | 正式 / 图节点层 | `ClaimRelationBuild` -> `CrossPaperRelationJudgement` / `ConfidencePropagation` / `ReportAssemble` |
| `graph_edges_graph_construction` | 正式 / 图边层 | `ClaimRelationBuild` -> `CrossPaperRelationJudgement` / `ConfidencePropagation` / `ReportAssemble` |
| `cross_paper_relations_cross_paper_relation_judgement` | 正式 / 跨论文关系层 | `ClaimRelationBuild` -> `ReportAssemble` |
| `confidence_scores_confidence_propagation` | 正式 / 可解释置信度层 | `ClaimRelationBuild` -> `ReportAssemble` |
| `robustness_checks` | 辅助 / 附属于 `confidence_scores_confidence_propagation` | `ClaimRelationBuild` -> 审计 |
| `feedback_tasks_feedback_orchestration` | 正式 / 反馈回流任务层 | `ClaimRelationBuild` -> 编排器 / 审计 / `FinalClaimExtract` |

## ReportAssemble

| 对象 | 对象生命周期 | 相关阶段 |
|---|---|---|
| `claim_clusters_claim_cluster_building` | 正式 / 主题簇骨架层 | `ReportAssemble` -> `RepresentativeClaimWriting` / `ComparisonMatrixBuilding` / `ControversyReportWriting` / `FinalReportAssembly` |
| `cluster_members` | 辅助 / 附属于 `claim_clusters_claim_cluster_building` | `ReportAssemble` -> 审计 / UI |
| `cluster_details_representative_claim_writing` | 正式 / cluster 可读详情层 | `ReportAssemble` -> `ComparisonMatrixBuilding` / `ControversyReportWriting` / `FinalReportAssembly` |
| `cluster_paper_details_representative_claim_writing` | 辅助 / 附属于 `cluster_details_representative_claim_writing` | `ReportAssemble` -> 审计 / 报告装配 |
| `comparison_matrix_comparison_matrix_building` | 正式 / cluster × paper 矩阵层 | `ReportAssemble` -> `FinalReportAssembly` / UI |
| `controversy_reports_controversy_report_writing` | 正式 / 争议专题层 | `ReportAssemble` -> `FinalReportAssembly` / UI |
| `final_reports_final_report_assembly` | 正式 / 唯一最终报告层 | `ReportAssemble` -> 人类审阅者 / UI / 导出层 |
| `report_sections_final_report_assembly` | 辅助 / 附属于 `final_reports_final_report_assembly` | `ReportAssemble` -> 报告装配 / 导出 |

- `ReportAssemble` 既消费 `final_claims_semantic_deduplication / final_evidences_semantic_deduplication`，也消费 `context_claims_reference_context / context_evidences_reference_context`；其中 context 仅用于背景、比较与补充说明，不得回流成 authoritative final 结论。
