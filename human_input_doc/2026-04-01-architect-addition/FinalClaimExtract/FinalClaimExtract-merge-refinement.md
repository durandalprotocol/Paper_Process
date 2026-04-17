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

本模块只拥有 `merged_claims_merge_refinement` 中间层，不负责定义正式 `final_*`、正式 `entity_registry_*`。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；claim 正文统一使用 `claim_text` 语义，实体-claim 关联不再使用局部旧名。

## 模型 / 并发

- 模型：L2
- L2 默认并发：64
- 并发：cluster 级并行
- 依赖：`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)

## 输入对象

- `intra_clusters_embedding_cluster_recall[]`
- `cross_clusters_embedding_cluster_recall[]`（作为参考，不直接做最终跨论文关系）
- `cluster_recalls_embedding_cluster_recall[]`
- `raw_claims_wide_recall[]`
- `evidence_candidates_wide_recall[]`

## 核心任务

1. 对 cluster 内 claims 做去重与归并
2. 保留比较对象、限定条件、统计方向与显著性语义
3. 生成更清晰的 merged claim 文本
4. 关联 cluster recall 结果补足上下文
5. 输出对后续 normalization 可用的中间 claim 层

## 输出对象

### merged_claims_merge_refinement[]

```text
{ merged_claim_id, run_id, paper_id,
  source_raw_claim_ids: [],
  merged_claim_text,
  claim_type,
  direction,
  evidence_level,
  sig_flag,
  evidence_refs: [],
  merge_reason,
  warning_signals: [],
  quality_flags: [] }
```

### merged_claim_sources_merge_refinement[]

```text
{ merged_claim_id,
  source_type,
  source_id,
  source_role,
  note }
```

- `MergeRefinement` 可以为归并后的对象补充 merge 风险 `warning_signals`，但不得在本模块直接决定 final/context 去向。
- 当前真实 runs 已稳定出现的 `MergeRefinement` 基线 signals 包括：
  - `merge_unresolved:no_publishable_anchor`
  - `merge_unresolved:heterogeneous_focus`
  - `non_atomic_claim`

## 数据流

```text
intra_clusters_embedding_cluster_recall + raw_claims_wide_recall + evidence_candidates_wide_recall + cluster_recalls_embedding_cluster_recall
  -> cluster-wise semantic merge
  -> merged_claims_merge_refinement[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `merged_claims_merge_refinement`
- `merged_claim_sources_merge_refinement`

### 建议关键列
- `merged_claims_merge_refinement(merged_claim_id, run_id, paper_id, source_raw_claim_ids, merged_claim_text, claim_type, direction, evidence_level, sig_flag, evidence_refs, merge_reason, warning_signals)`
- `merged_claim_sources_merge_refinement(merged_claim_id, source_type, source_id, source_role, note)`

## 幂等设计

- 唯一键建议：`(run_id, stable_source_raw_claim_signature)`
- 同一 cluster 重跑应覆盖原 merged claim，而不是保留多个冲突版本

## 失败处理与恢复

- 某 cluster 无法 merge：标记 `merge_unresolved` 并停止输出统一 merge 结果，不得把未确认 cluster 写成单条完成 claim
- recall 补充材料不足：该 merge 单元保持未完成状态，不得强行编造统一说法
- 命中 `merge_unresolved:*` 或 `non_atomic_claim` 时，应写入 `warning_signals` 并原样传给 `ClaimNormalization / ReviewApplication`；不得把 unresolved merge 伪装成普通已完成 merged claim

## 下游消费者

- `FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)

## 质量要求

- merge 后文本必须更清晰，不是更模糊
- 不得把相互矛盾或条件不同的 claims 粗暴揉成一句话
- merge 后仍必须保留 source_raw_claim_ids 与 evidence_refs
- merge 风险必须显式保留为 `warning_signals`，不得只留在自由文本 `merge_reason` 中

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `merged_claims_merge_refinement` 建议逻辑唯一键：`(run_id, stable_source_raw_claim_signature)`。
- `merged_claim_sources_merge_refinement` 建议逻辑唯一键：`(merged_claim_id, source_type, source_id, source_role)`。
- 若 merge 规则变化导致 source 集合或 merge reason 改变，应整体重写该 merged claim 及其 source 链，不得只局部补丁某一条来源边。

## 恢复语义细化

- EmbeddingClusterRecall cluster 成员变化后，对应 `merged_claims_merge_refinement` 必须整体重建。
- merged claim 重建时，相关 source 链与下游 normalization 结果也要跟着失效并重写，不能沿用旧 `merged_claim_id` 的子对象。


