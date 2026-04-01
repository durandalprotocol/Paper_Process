---
id: FinalClaimExtract
label: 最终论点提取
order: 400
parent_id: architecture_root
stage_type: stage
main_semantic: FinalClaimExtract
sub_semantic: Index
outputs:
  - entity_registry_claim_normalization
  - final_claims_semantic_deduplication
  - final_evidences_semantic_deduplication
---

# FinalClaimExtract：最终论点提取

`FinalClaimExtract` 负责把统一 chunk 输入层转成可审核、可去重、可建图的最终论点层。它采用并行召回、归并精炼、规范化、审核放行、语义去重的组合链路。

## 本阶段包含的文档

- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)
- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)
- `FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)
- `FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)
- `FinalClaimExtract + SemanticDeduplication` → [FinalClaimExtract-semantic-deduplication.md](./FinalClaimExtract-semantic-deduplication.md)

## 阶段职责

- 宽口径召回高价值 claim/evidence/entity
- 用向量聚类与 coverage gap 回补漏召回
- 归并并精炼多路召回结果
- 规范化 claim 与 entity
- 通过审核形成 reviewed 层
- 做最后一轮语义去重并保留 lineage

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；本阶段重点对象为 `entity_registry_claim_normalization`、`final_claims_semantic_deduplication`、`final_evidences_semantic_deduplication`，其余中间对象也统一以《对象周期表》为准。

## 正式传递原则

- 数据库是唯一正式转递源。
- `final_claims_semantic_deduplication / final_evidences_semantic_deduplication / entity_registry_claim_normalization` 是 `ClaimRelationBuild` 的唯一正式输入层。
- extraction / review / cluster 调试副本仅用于核对，不承担业务中继。

## 放行条件

- 所有 active final claim 都可回链到 evidence 与 source lineage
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
