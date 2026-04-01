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

## 模型 / 并发

- embedding：EMB，batch 并行
- 聚类：纯代码
- 边界仲裁：L1 / L2（仅在边界不清时触发）
- 并发：claim batch 级并行

## 上游依赖

- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)
- 向量存储与 pgvector 索引

## 输入对象

- `RawClaims[]`
- `FusedChunks[]`
- `Evidences[]`
- `claim_vectors`（如不存在则本模块先生成）

## 核心任务

1. 为 raw claims 生成 embedding
2. 做论文内聚类，减少同篇重复
3. 做跨论文相似候选边初筛
4. 暴露 coverage gap（哪些 claim 或论文看起来被漏提）
5. 生成 ANN recall 候选，供 `MergeRefinement / ReviewApplication` 使用

## 输出对象

### IntraClusters[]

```text
{ intra_cluster_id, run_id, paper_id,
  member_raw_claim_ids: [],
  centroid_vector_ref,
  cohesion_score }
```

### CrossClusters[]

```text
{ cross_cluster_id, run_id,
  member_raw_claim_ids: [],
  similarity_band,
  candidate_relation }
```

### ClusterRecalls[]

```text
{ recall_id, run_id,
  target_cluster_id,
  candidate_chunk_ids: [],
  candidate_table_ids: [],
  candidate_image_ids: [],
  recall_reason }
```

### CoverageGaps[]

```text
{ gap_id, run_id, paper_id,
  gap_type,
  target_area,
  evidence_hint,
  severity }
```

## 数据流

```text
RawClaims[]
  -> embeddings
  -> intra clustering
  -> cross-paper similarity candidates
  -> ANN recall candidates
  -> CoverageGaps[] + ClusterRecalls[]
```

## 数据库写入

### 主表
- `claim_vectors`
- `intra_clusters`
- `cross_clusters`
- `cluster_recalls`
- `coverage_gaps`

### 建议关键列
- `claim_vectors(id, run_id, raw_claim_id, embedding)`
- `intra_clusters(intra_cluster_id, run_id, paper_id, member_raw_claim_ids)`
- `cross_clusters(cross_cluster_id, run_id, member_raw_claim_ids, similarity_band)`
- `cluster_recalls(recall_id, run_id, target_cluster_id, candidate_chunk_ids, recall_reason)`
- `coverage_gaps(gap_id, run_id, paper_id, gap_type, target_area, severity)`

## 幂等设计

- embedding 唯一键：`(run_id, raw_claim_id)`
- intra cluster 唯一键建议：`(run_id, paper_id, stable_member_signature)`
- cross cluster 唯一键建议：`(run_id, stable_member_signature)`
- recall 唯一键建议：`(run_id, target_cluster_id, recall_reason)`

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

### 向量层
```text
claim_vectors
  id UUID PK
  run_id UUID FK -> runs
  raw_claim_id UUID FK -> raw_claims
  embedding vector(3072)
  UNIQUE (run_id, raw_claim_id)
```

### 聚类层
```text
intra_clusters
  intra_cluster_id UUID PK
  run_id UUID FK
  paper_id UUID FK
  cluster_index INT
  UNIQUE (run_id, paper_id, cluster_index)

intra_cluster_members
  intra_cluster_id UUID FK -> intra_clusters
  raw_claim_id UUID FK -> raw_claims
  similarity_to_centroid REAL
  UNIQUE (intra_cluster_id, raw_claim_id)

cross_clusters
  cross_cluster_id UUID PK
  run_id UUID FK
  cluster_index INT
  cluster_type cluster_type
  UNIQUE (run_id, cluster_index)

cross_cluster_members
  cross_cluster_id UUID FK -> cross_clusters
  raw_claim_id UUID FK -> raw_claims
  similarity_to_centroid REAL
  UNIQUE (cross_cluster_id, raw_claim_id)
```

### 仲裁与召回层
```text
intra_arbitration_log
cross_arbitration_log
coverage_gaps
supplement_extractions
cluster_recalls
```

其中 `cluster_recalls` 的关键列为：
- `cross_cluster_id`
- `recall_type`
- `source_type`
- `source_id`
- `score`
- `content_snapshot`

## 幂等键细化

- `claim_vectors`: `(run_id, raw_claim_id)`
- `intra_clusters`: `(run_id, paper_id, cluster_index)`
- `cross_clusters`: `(run_id, cluster_index)`
- `coverage_gaps`: 可按 `(run_id, chunk_id)` 保持当前唯一分析结果
- `supplement_extractions`: 可按 `(run_id, gap_id, raw_claim_id)` 去重
- `cluster_recalls`: 建议按 `(run_id, cross_cluster_id, source_type, source_id, recall_type)` 去重

## 恢复语义细化

- claim embedding 变化会使 intra/cross cluster、recall、coverage gap 整体失效。
- 若 threshold 或 arbitration 规则变化，应 paper 级或 run 级整体重跑 EmbeddingClusterRecall，而不是局部 patch 某几个 cluster。
