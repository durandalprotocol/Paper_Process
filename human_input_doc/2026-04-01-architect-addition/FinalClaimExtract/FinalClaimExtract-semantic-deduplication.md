---
id: FinalClaimExtract_semantic_deduplication
label: 语义去重
order: 405
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: SemanticDeduplication
---

# FinalClaimExtract + SemanticDeduplication

## 模块定位

`SemanticDeduplication` 负责对已经通过 `ReviewApplication` 放行的 final claims 做最后一轮语义去重，输出供 ClaimRelationBuild 建图使用的紧凑 claim 层，同时保留完整 dedup lineage。

## 模型 / 并发

- 模型：L2
- 并发：candidate pair 级并行
- 依赖：`FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)

## 输入对象

- `FinalClaims[]`
- `FinalEvidences[]`
- `claim_vectors`（若需要可复用 `EmbeddingClusterRecall` 的向量并重算 final claim 向量）

## 核心任务

1. 识别 final claims 中仍然存在的语义重复项
2. 决定 keep / merge / keep_both
3. 形成 dedup log，保留去重前后 lineage
4. 输出最终供 ClaimRelationBuild 使用的 `FinalClaims[]` 语义去重视图

## 输出对象

### DedupCandidates[]

```text
{ candidate_id, run_id,
  final_claim_a,
  final_claim_b,
  similarity,
  candidate_reason }
```

### DedupActions[]

```text
{ dedup_action_id, run_id,
  candidate_id,
  action,
  kept_final_claim_id,
  removed_final_claim_id,
  reasoning }
```

## 数据流

```text
FinalClaims[]
  -> candidate generation
  -> L2 semantic judgment
  -> DedupActions[]
  -> deduped final-claim view for ClaimRelationBuild
```

## 数据库写入

### 主表
- `dedup_candidates`
- `dedup_actions`
- `final_claims`（通过状态字段或有效标记体现 dedup 后 active set）

### 建议关键列
- `dedup_candidates(candidate_id, run_id, final_claim_a, final_claim_b, similarity, candidate_reason)`
- `dedup_actions(dedup_action_id, run_id, candidate_id, action, kept_final_claim_id, removed_final_claim_id, reasoning)`

## 幂等设计

- candidate 唯一键建议：`(run_id, min(final_claim_a, final_claim_b), max(final_claim_a, final_claim_b))`
- action 唯一键建议：`(run_id, candidate_id)`
- 重跑 dedup 时覆盖 action 结果，并重建 active final claim 集合

## 失败处理与恢复

- dedup 判断失败：允许保守保留两条 claim，但必须打 `dedup_unresolved`
- 不允许在不确定时直接删除一条 final claim

## 下游消费者

- `ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](../ClaimRelationBuild/ClaimRelationBuild-graph-construction.md)
- `ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](../ReportAssemble/ReportAssemble-claim-cluster-building.md)

## 质量要求

- 去重要减少重复，但不能损失语义边界
- 所有去重动作必须可回溯
- ClaimRelationBuild 看到的 active final claim 集合必须与 dedup log 一致

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

### dedup 层
```text
dedup_candidates
  id UUID PK
  run_id UUID FK -> runs
  claim_a_id UUID FK -> reviewed_claims
  claim_b_id UUID FK -> reviewed_claims
  similarity REAL
  CHECK (claim_a_id < claim_b_id)

dedup_groups
  group_id UUID PK
  run_id UUID FK -> runs
  group_index INT
  UNIQUE (run_id, group_index)

dedup_group_members
  group_id UUID FK -> dedup_groups
  reviewed_claim_id UUID FK -> reviewed_claims
  UNIQUE (group_id, reviewed_claim_id)

dedup_decisions
  group_id UUID FK -> dedup_groups
  claim_a_id UUID
  claim_b_id UUID
  relation dedup_relation
  reason TEXT

dedup_removals
  group_id UUID FK -> dedup_groups
  removed_claim_id UUID FK -> reviewed_claims
  absorbed_by UUID FK -> reviewed_claims
  removal_reason TEXT
```

### final 层
```text
final_claims
  final_claim_id UUID PK
  run_id UUID FK -> runs
  reviewed_claim_id UUID NOT NULL
  claim_text TEXT
  claim_type claim_type
  direction claim_direction
  strength evidence_strength
  sig_flag sig_flag
  evidence_level evidence_level
  study_design study_design
  exact_quote TEXT
  drugs TEXT[]
  outcomes TEXT[]
  populations TEXT[]
  source_papers UUID[]
  conflict_notes TEXT[]
  dedup_group_id UUID FK -> dedup_groups
  absorbed_claim_ids UUID[]
  normalized_claim_id UUID
  merged_claim_id UUID
  raw_claim_ids UUID[]
  UNIQUE (run_id, reviewed_claim_id)

final_statistics
final_evidences
```

## 幂等键细化

- `dedup_candidates` 按 `(run_id, claim_a_id, claim_b_id)` 唯一，且维持 `claim_a_id < claim_b_id`。
- `dedup_groups` 按 `(run_id, group_index)` 唯一。
- `final_claims` 按 `(run_id, reviewed_claim_id)` 唯一。
- `final_evidences` 建议按 `(run_id, final_claim_id, original_evidence_id)` 去重。

## 恢复语义细化

- 只要 dedup 决策变化，就必须重建 `dedup_removals/final_claims/final_statistics/final_evidences`。
- ClaimRelationBuild 必须只读取 dedup 后 active 的 final claim 集合，不能混读 reviewed_claims。
