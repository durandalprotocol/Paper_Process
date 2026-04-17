---
id: FinalClaimExtract_embedding_cluster_recall
label: 向量聚类召回
order: 401
branch: b
execution_slot: 401b
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: EmbeddingClusterRecall
---

# FinalClaimExtract + EmbeddingClusterRecall

## 模块定位

`EmbeddingClusterRecall` 的职责是把 `WideRecall` 的原始 claim 层从“平铺列表”提升为“可聚类、可召回、可发现 coverage gap 的候选结构层”。这是后续 merge、review 与跨论文关系的桥梁。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；cluster / recall 输出对象以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为正式字段口径，不再并列维护另一套候选字段名。

## 模型 / 并发

- embedding：EMB，batch 并行
- 聚类：纯代码
- 边界仲裁：L1 / L2（仅在边界不清时触发）
- L1 默认并发：128
- L2 默认并发：64
- 并发：claim batch 级并行

## 上游依赖

- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)
- 向量存储与 pgvector 索引

## 输入对象

- `raw_claims_wide_recall[]`
- `fused_chunks_chunk_fusion[]`
- `evidence_candidates_wide_recall[]`
- `claim_vectors_embedding_cluster_recall`（如不存在则本模块先生成）

## 核心任务

1. 为 raw claims 生成 embedding
2. 做论文内聚类，减少同篇重复
3. 做跨论文相似候选边初筛
4. 暴露 coverage gap（哪些 claim 或论文看起来被漏提）
5. 生成 ANN recall 候选，供 `MergeRefinement / ReviewApplication` 使用

## 输出对象

### claim_vectors_embedding_cluster_recall[]

```text
{ id, run_id,
  raw_claim_id,
  embedding,
  embedding_model,
  vector_version }
```

### intra_clusters_embedding_cluster_recall[]

```text
{ intra_cluster_id, run_id, paper_id,
  cluster_index }
```

### intra_cluster_members_embedding_cluster_recall[]

```text
{ intra_cluster_id,
  raw_claim_id,
  similarity_to_centroid }
```

### cross_clusters_embedding_cluster_recall[]

```text
{ cross_cluster_id, run_id,
  cluster_index,
  cluster_type }
```

### cross_cluster_members_embedding_cluster_recall[]

```text
{ cross_cluster_id,
  raw_claim_id,
  similarity_to_centroid }
```

### intra_arbitration_log_embedding_cluster_recall[]

```text
{ log_id, run_id,
  cluster_id,
  raw_claim_id,
  decision,
  reason }
```

### cross_arbitration_log_embedding_cluster_recall[]

```text
{ log_id, run_id,
  cluster_id,
  raw_claim_id,
  decision,
  reason }
```

### cluster_recalls_embedding_cluster_recall[]

```text
{ recall_id, run_id,
  cross_cluster_id,
  source_type,
  source_id,
  recall_type,
  score,
  content_snapshot }
```

### coverage_gaps_embedding_cluster_recall[]

```text
{ gap_id, run_id, paper_id,
  gap_type,
  target_area,
  evidence_hint,
  severity }
```

### supplement_extractions_embedding_cluster_recall[]

```text
{ supplement_id, run_id,
  gap_id,
  raw_claim_id,
  note }
```

## 数据流

```text
raw_claims_wide_recall[]
  -> embeddings
  -> intra clustering
  -> cross-paper similarity candidates
  -> ANN recall candidates
  -> coverage_gaps_embedding_cluster_recall[] + cluster_recalls_embedding_cluster_recall[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `claim_vectors_embedding_cluster_recall`
- `intra_clusters_embedding_cluster_recall`
- `intra_cluster_members_embedding_cluster_recall`
- `cross_clusters_embedding_cluster_recall`
- `cross_cluster_members_embedding_cluster_recall`
- `intra_arbitration_log_embedding_cluster_recall`
- `cross_arbitration_log_embedding_cluster_recall`
- `cluster_recalls_embedding_cluster_recall`
- `coverage_gaps_embedding_cluster_recall`
- `supplement_extractions_embedding_cluster_recall`

### 建议关键列
- `claim_vectors_embedding_cluster_recall(id, run_id, raw_claim_id, embedding, embedding_model, vector_version)`
- `intra_clusters_embedding_cluster_recall(intra_cluster_id, run_id, paper_id, cluster_index)`
- `intra_cluster_members_embedding_cluster_recall(intra_cluster_id, raw_claim_id, similarity_to_centroid)`
- `cross_clusters_embedding_cluster_recall(cross_cluster_id, run_id, cluster_index, cluster_type)`
- `cross_cluster_members_embedding_cluster_recall(cross_cluster_id, raw_claim_id, similarity_to_centroid)`
- `intra_arbitration_log_embedding_cluster_recall(log_id, run_id, cluster_id, raw_claim_id, decision, reason)`
- `cross_arbitration_log_embedding_cluster_recall(log_id, run_id, cluster_id, raw_claim_id, decision, reason)`
- `cluster_recalls_embedding_cluster_recall(recall_id, run_id, cross_cluster_id, source_type, source_id, recall_type, score, content_snapshot)`
- `coverage_gaps_embedding_cluster_recall(gap_id, run_id, paper_id, gap_type, target_area, evidence_hint, severity)`
- `supplement_extractions_embedding_cluster_recall(supplement_id, run_id, gap_id, raw_claim_id, note)`

## 幂等设计

- embedding 唯一键：`(run_id, raw_claim_id)`
- intra cluster 唯一键建议：`(run_id, paper_id, cluster_index)`
- cross cluster 唯一键建议：`(run_id, cluster_index)`
- recall 唯一键建议：`(run_id, cross_cluster_id, source_type, source_id, recall_type)`

## 失败处理与恢复

- embedding 失败：允许 claim 级重试，不得跳过整个 cluster 流程
- 聚类失败：不得直接把 raw claims 交给 MergeRefinement 冒充已聚类
- recall 失败：必须显式记录 `recall_incomplete`

## 下游消费者

- `FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)
- `ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](../ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md)（通过先验相似候选）

## 质量要求

- 聚类既不能过碎，也不能把无关 claim 粘在一起
- recall 必须服务于 coverage，而不是只拿最像的几个候选凑数
- coverage gap 必须能真实反映结构性漏提风险

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../LLM_rules.txt`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `claim_vectors_embedding_cluster_recall`: `(run_id, raw_claim_id)`；若 embedding 模型或向量版本变化，应整体失效重算。
- `intra_clusters_embedding_cluster_recall`: `(run_id, paper_id, cluster_index)`。
- `intra_cluster_members_embedding_cluster_recall`: `(intra_cluster_id, raw_claim_id)`。
- `cross_clusters_embedding_cluster_recall`: `(run_id, cluster_index)`。
- `cross_cluster_members_embedding_cluster_recall`: `(cross_cluster_id, raw_claim_id)`。
- `coverage_gaps_embedding_cluster_recall`: 建议按 `(run_id, paper_id, gap_type, target_area)` 去重，不再依赖未正式注册的 `chunk_id`。
- `supplement_extractions_embedding_cluster_recall`: `(run_id, gap_id, raw_claim_id)`。
- `cluster_recalls_embedding_cluster_recall`: 建议按 `(run_id, cross_cluster_id, source_type, source_id, recall_type)` 去重。

## 恢复语义细化

- claim embedding 变化会使 intra/cross cluster、recall、coverage gap 整体失效。
- 若 threshold 或 arbitration 规则变化，应 paper 级或 run 级整体重跑 EmbeddingClusterRecall，而不是局部 patch 某几个 cluster。

