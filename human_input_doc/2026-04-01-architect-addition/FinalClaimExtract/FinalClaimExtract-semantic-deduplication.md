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

`SemanticDeduplication` 负责对已经通过 `ReviewApplication` 放行、且在 `final_release_checks_review_application` 中被标记为 ready for final 的 `reviewed_claims_review_application` 做最后一轮语义去重，输出供 ClaimRelationBuild 建图使用的唯一正式 `final_claims_semantic_deduplication / final_evidences_semantic_deduplication`，同时保留完整 dedup lineage。`context_claims_reference_context` 作为平行上下文层保留，不参与当前论文正式 `final_claims_semantic_deduplication` 集合的去重闭环。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；candidate 对使用 `claim_a_id / claim_b_id`，最终 claim / evidence 使用正式的 `claim_text / content / chunk_id / location / provenance_refs` 口径。

## 模型 / 并发

- 模型：L2
- L2 默认并发：64
- 并发：candidate pair 级并行
- 依赖：`FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)

## 输入对象

- `reviewed_claims_review_application[]`
- `reviewed_evidences_review_application[]`
- `final_release_checks_review_application[]`
- `claim_vectors_embedding_cluster_recall`（若需要可复用 `EmbeddingClusterRecall` 的向量并重算 `final_claims_semantic_deduplication` 向量）

## 模块边界

本模块负责：

- 仅在 final-eligible `reviewed_claims_review_application` 子集内部做 candidate generation 与语义去重
- 生成 dedup log、dedup lineage 与 authoritative `final_claims_semantic_deduplication / final_evidences_semantic_deduplication` 集合

本模块不负责：

- 决定 `verdict`
- 决定 `release_status`
- 把 `context_claims_reference_context` 重新提升为 `final_claims_semantic_deduplication`
- 重写 `paper_genre / claim_role / source_scope` 的共享定义

## 核心任务

1. 基于 `final_release_checks_review_application` 过滤出 final-eligible `reviewed_claims_review_application` 子集
2. 识别该 final 子集中仍然存在的语义重复项
3. 决定 keep / merge / keep_both
4. 形成 dedup log，保留去重前后 lineage
5. 输出最终供 ClaimRelationBuild 使用的 `final_claims_semantic_deduplication[]` 语义去重视图

## 输出对象

### dedup_candidates_semantic_deduplication[]

```text
{ candidate_id, run_id,
  claim_a_id,
  claim_b_id,
  similarity,
  candidate_reason }
```

### dedup_actions_semantic_deduplication[]

```text
{ dedup_action_id, run_id,
  candidate_id,
  action,
  kept_final_claim_id,
  removed_final_claim_id,
  warning_signal_snapshot: [],
  reasoning }
```

### dedup_groups_semantic_deduplication[]

```text
{ group_id, run_id,
  group_index }
```

### dedup_group_members_semantic_deduplication[]

```text
{ group_id,
  reviewed_claim_id }
```

### dedup_decisions_semantic_deduplication[]

```text
{ group_id,
  claim_a_id,
  claim_b_id,
  relation,
  reason }
```

### dedup_removals_semantic_deduplication[]

```text
{ group_id,
  removed_claim_id,
  absorbed_by,
  removal_reason }
```

### final_claims_semantic_deduplication[]

```text
{ final_claim_id, run_id,
  reviewed_claim_id,
  claim_text,
  claim_type,
  claim_role,
  source_scope,
  claim_family_id,
  granularity_level,
  direction,
  strength,
  sig_flag,
  evidence_level,
  study_design,
  paper_genre,
  exact_quote,
  drugs: [],
  outcomes: [],
  populations: [],
  source_papers: [],
  conflict_notes: [],
  dedup_group_id,
  absorbed_claim_ids: [],
  normalized_claim_id,
  merged_claim_id,
  raw_claim_ids: [],
  warning_signal_snapshot: [],
  quality_flags: [] }
```

### final_evidences_semantic_deduplication[]

```text
{ final_evidence_id, run_id,
  final_claim_id,
  original_evidence_id,
  content,
  source_type,
  source_id,
  chunk_id,
  location,
  exact_quote,
  provenance_refs: [],
  stance,
  strength,
  paper_id,
  quality_flags: [] }
```

### final_statistics[]

```text
{ stat_id, run_id,
  metric,
  metric_value,
  note }
```

## 数据流

```text
reviewed_claims_review_application[] + final_release_checks_review_application[]
  -> filter ready_for_final reviewed subset
  -> candidate generation
  -> L2 semantic judgment
  -> dedup_actions_semantic_deduplication[]
  -> final_claims_semantic_deduplication / final_evidences_semantic_deduplication
```

## 输入与输出边界

- `SemanticDeduplication` 只消费通过 final release gate 的 `reviewed_claims_review_application`；不得混入 `context_claims_reference_context`。
- dedup 依赖 `reviewed_claims_review_application` 中保留的 `claim_role / source_scope / claim_family_id / granularity_level / merged_claim_id / raw_claim_ids`，不得在本层重新从更早中间层补拼这些正式字段。
- dedup 的职责是 final 集合内部唯一化，而不是重新决定 review 是否通过。
- dedup 未完成时必须留下显式 dedup log；相关 claim family 不得写入成功完成的 `final_claims_semantic_deduplication`。
- `ClaimRelationBuild`、`ReportAssemble` 的 authoritative `final_claims_semantic_deduplication` 默认只读取 `final_claims_semantic_deduplication`，不得回退读取 broader `reviewed_claims_review_application` set。
- `SemanticDeduplication` 必须保留来自 `final_release_checks_review_application` 的上游风险快照（如 `triggered_signal_codes / blocking_signal_codes`），用于 lineage 与审计；但它不得新增 authoritativeness 裁决，也不得洗掉上游阻断信号。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `dedup_candidates_semantic_deduplication`
- `dedup_actions_semantic_deduplication`
- `dedup_groups_semantic_deduplication`
- `dedup_group_members_semantic_deduplication`
- `dedup_decisions_semantic_deduplication`
- `dedup_removals_semantic_deduplication`
- `final_claims_semantic_deduplication`
- `final_evidences_semantic_deduplication`
- `final_statistics`

## 幂等设计

- candidate 唯一键建议：`(run_id, min(claim_a_id, claim_b_id), max(claim_a_id, claim_b_id))`
- action 唯一键建议：`(run_id, candidate_id)`
- 重跑 dedup 时覆盖 action 结果，并重建 active `final_claims_semantic_deduplication` 集合

## 失败处理与恢复

- dedup 判断失败：显式标记 `dedup_unresolved`，并阻断该 family 进入 final set
- 不允许在不确定时直接删除一条 `final_claims_semantic_deduplication` 记录
- 不允许从 `context_claims_reference_context` 中补拉对象进入 final set 作为临时补位
- 若 dedup 层观察到上游已判定为阻断的 signal 快照，必须原样保留在 `warning_signal_snapshot` / lineage 中，不得在本层静默清除

## 下游消费者

- `ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](../ClaimRelationBuild/ClaimRelationBuild-graph-construction.md)
- `ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](../ReportAssemble/ReportAssemble-claim-cluster-building.md)

## 质量要求

- 去重要减少重复，但不能损失语义边界
- 所有去重动作必须可回溯
- `ClaimRelationBuild` 看到的 active `final_claims_semantic_deduplication` 集合必须与 dedup log 一致
- dedup 后的 authoritative final set 必须仍然保留 `claim_role / source_scope / paper_genre / claim_family_id / granularity_level` 等分类字段
- dedup 后的 final 对象必须仍能回看上游 warning 快照，便于审计解释“为什么这条 claim 虽然带风险仍被保留”或“为什么被阻断未入 final”

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `dedup_candidates_semantic_deduplication` 按 `(run_id, claim_a_id, claim_b_id)` 唯一，且维持 `claim_a_id < claim_b_id`。
- `dedup_groups_semantic_deduplication` 按 `(run_id, group_index)` 唯一。
- `final_claims_semantic_deduplication` 按 `(run_id, reviewed_claim_id)` 唯一。
- `final_evidences_semantic_deduplication` 建议按 `(run_id, final_claim_id, original_evidence_id)` 去重。

## 恢复语义细化

- 只要 dedup 决策变化，就必须重建 `dedup_removals_semantic_deduplication/final_claims_semantic_deduplication/final_statistics/final_evidences_semantic_deduplication`。
- `ClaimRelationBuild` 必须只读取 dedup 后 active 的 `final_claims_semantic_deduplication` 集合，不能混读 `reviewed_claims_review_application`。

