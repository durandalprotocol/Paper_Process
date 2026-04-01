---
id: FinalClaimExtract_merge_refinement
label: 归并精炼
order: 402
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: MergeRefinement
---

# FinalClaimExtract + MergeRefinement

## 模块定位

`MergeRefinement` 负责把 `EmbeddingClusterRecall` 给出的 cluster 候选归并成语义更稳定、更原子、对下游更友好的中间 claim 层。它不是简单 dedup，而是带语义约束的 merge + refine。

## 模型 / 并发

- 模型：L2
- 并发：cluster 级并行
- 依赖：`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)

## 输入对象

- `IntraClusters[]`
- `CrossClusters[]`（作为参考，不直接做最终跨论文关系）
- `ClusterRecalls[]`
- `RawClaims[]`
- `Evidences[]`

## 核心任务

1. 对 cluster 内 claims 做去重与归并
2. 保留比较对象、限定条件、统计方向与显著性语义
3. 生成更清晰的 merged claim 文本
4. 关联 cluster recall 结果补足上下文
5. 输出对后续 normalization 可用的中间 claim 层

## 输出对象

### MergedClaims[]

```text
{ merged_claim_id, run_id,
  source_raw_claim_ids: [],
  merged_claim_text,
  claim_type,
  direction,
  sig_flag,
  evidence_refs: [],
  merge_reason,
  quality_flags: [] }
```

## 数据流

```text
IntraClusters + RawClaims + Evidences + ClusterRecalls
  -> cluster-wise semantic merge
  -> MergedClaims[]
```

## 数据库写入

### 主表
- `merged_claims`

### 建议关键列
- `merged_claims(merged_claim_id, run_id, source_raw_claim_ids, merged_claim_text, claim_type, direction, sig_flag, evidence_refs, merge_reason)`

## 幂等设计

- 唯一键建议：`(run_id, stable_source_raw_claim_signature)`
- 同一 cluster 重跑应覆盖原 merged claim，而不是保留多个冲突版本

## 失败处理与恢复

- 某 cluster 无法 merge：允许回退为单 claim passthrough，但必须标记 `merge_unresolved`
- recall 补充材料不足：允许保守 merge，不得强行编造统一说法

## 下游消费者

- `FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)

## 质量要求

- merge 后文本必须更清晰，不是更模糊
- 不得把相互矛盾或条件不同的 claims 粗暴揉成一句话
- merge 后仍必须保留 source_raw_claim_ids 与 evidence_refs

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

### merged_claims
```text
merged_claims
  merged_claim_id UUID PK
  run_id UUID FK -> runs
  cross_cluster_id UUID FK -> cross_clusters
  claim_text TEXT
  claim_type claim_type
  direction claim_direction
  strength evidence_strength
  significance sig_flag
  exact_quote TEXT
  drugs TEXT[]
  outcomes TEXT[]
  populations TEXT[]
  source_papers UUID[]
  data_sources data_source_type[]
  conflict_notes TEXT[]
  validation_notes TEXT
```

### 溯源与统计
```text
merged_claim_sources
  merged_claim_id UUID FK -> merged_claims
  raw_claim_id UUID FK -> raw_claims
  UNIQUE (merged_claim_id, raw_claim_id)

merged_statistics
  stat_id UUID PK
  run_id UUID FK
  merged_claim_id UUID FK -> merged_claims
  value TEXT
  unit TEXT
  context TEXT
  source_type data_source_type
  source_id UUID
  location TEXT
  cross_source_status cross_source_status
  verified BOOLEAN
  verification_note TEXT
```

### evidence / entities
```text
evidences
  evidence_id UUID PK
  run_id UUID FK
  merged_claim_id UUID FK -> merged_claims
  content TEXT
  source_id UUID
  source_type data_source_type
  stance evidence_stance
  strength REAL
  paper_id UUID

entities
  entity_id UUID PK
  run_id UUID FK
  name TEXT
  type entity_type
  aliases TEXT[]

entity_claims
  entity_id UUID FK -> entities
  merged_claim_id UUID FK -> merged_claims
  UNIQUE (entity_id, merged_claim_id)
```

## 幂等键细化

- `merged_claims` 建议逻辑唯一键：`(run_id, cross_cluster_id)`。
- `merged_claim_sources` 用 `(merged_claim_id, raw_claim_id)` 保证来源边唯一。
- `merged_statistics` 建议按 `(run_id, merged_claim_id, value, context, source_type, source_id)` 去重。
- `entity_claims` 用 `(entity_id, merged_claim_id)` 防止重复关联。

## 恢复语义细化

- EmbeddingClusterRecall cluster 成员变化后，对应 `merged_claims` 必须整体重建。
- merged claim 重建时，相关 `evidences/entities` 也要跟着失效并重写，不能沿用旧 merged_claim_id 的子对象。
