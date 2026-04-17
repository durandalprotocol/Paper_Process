---
id: FinalClaimExtract
label: 最终论点提取
order: 400
parent_id: architecture_root
stage_type: stage
main_semantic: FinalClaimExtract
sub_semantic: Index
outputs:
  - paper_profiles_document_typing
  - entity_registry_claim_normalization
  - context_claims_reference_context
  - context_evidences_reference_context
  - final_claims_semantic_deduplication
  - final_evidences_semantic_deduplication
---

# FinalClaimExtract：最终论点提取

`FinalClaimExtract` 负责把 `fused_chunks_chunk_fusion` 输入层转成可审核、可去重、可建图的最终论点层。它主消费 `fused_chunks_chunk_fusion`，旁路消费 `clean_tables_table_structuring / clean_images_image_understanding / cross_source_flags_cross_source_validation`，用于补证据、纠偏和严格回链。

## 本阶段包含的文档

- `FinalClaimExtract + DocumentTyping` → [FinalClaimExtract-document-typing.md](./FinalClaimExtract-document-typing.md)
- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)
- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)
- `FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)
- `FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)
- `FinalClaimExtract + SemanticDeduplication` → [FinalClaimExtract-semantic-deduplication.md](./FinalClaimExtract-semantic-deduplication.md)

## 阶段职责

- 先建立 `paper_profiles_document_typing`，给 final release gate 提供论文级语义约束
- 宽口径召回高价值 claim/evidence/entity
- 主消费 `fused_chunks_chunk_fusion`，旁路消费 `clean_tables_table_structuring / clean_images_image_understanding` provenance
- 用向量聚类与 coverage gap 回补漏召回
- 归并并精炼多路召回结果
- 规范化 claim 与 entity
- 通过审核形成 `reviewed_claims_review_application / reviewed_evidences_review_application`
- 做最后一轮语义去重并保留 lineage

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [共享语义契约](../shared-semantics.md) 为准；本阶段重点对象为 `paper_profiles_document_typing`、`entity_registry_claim_normalization`、`context_claims_reference_context`、`context_evidences_reference_context`、`final_claims_semantic_deduplication`、`final_evidences_semantic_deduplication`，其余中间对象也统一以《对象周期表》为准。

## 正式传递原则

- 数据库是唯一正式转递源。
- `WideRecall` 的正式主输入是 `fused_chunks_chunk_fusion`；`clean_tables_table_structuring / clean_images_image_understanding / cross_source_flags_cross_source_validation` 只作为补证据、补召回与复核上下文。
- `final_claims_semantic_deduplication / final_evidences_semantic_deduplication / entity_registry_claim_normalization / entity_registry_claim_links_claim_normalization` 共同构成 `ClaimRelationBuild` 的正式输入层。
- review、dedup、final 输出层中的共享字段主名必须与 [共享语义契约](../shared-semantics.md) 一致，不得在模块文档中并列使用同义字段名。
- extraction / review / cluster 调试副本仅用于核对，不承担业务中继。

## 放行条件

- 所有 active `final_claims_semantic_deduplication` 记录都可回链到 `final_evidences_semantic_deduplication`、chunk lineage 与 canonical text/table/image provenance，且 `final_evidences_semantic_deduplication` 必须保留足够的 `exact_quote / location / provenance_refs`
- review 已完成且无关键 blocked 项
- dedup 后的 active 集合与 dedup log 一致

## authority 来源

- `../index.md`
- `../StructuredPreprocess/index.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../20260328-quality_/phase1_human_review_checklist_v1.md`
- `../../LLM_rules.txt`
