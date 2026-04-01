---
id: FinalClaimExtract_review_application
label: 审核放行
order: 404
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: ReviewApplication
---

# FinalClaimExtract + ReviewApplication

## 模块定位

`ReviewApplication` 是 FinalClaimExtract 的放行门。它负责把 `ClaimNormalization` 的规范化 claim 层、`WideRecall` 的 evidence 候选层和 `EmbeddingClusterRecall` 的 recall 候选一起审阅，产出**可进入 dedup 阶段的 reviewed claims / reviewed evidences**。

## 模型 / 并发

- 模型：L2
- 并发：normalized claim 级并行，必要时 recall candidate 级并行
- 依赖：`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)，`FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)，`FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)

## 输入对象

- `normalized_claims_claim_normalization[]`
- `evidence_candidates_wide_recall[]`
- `cluster_recalls_embedding_cluster_recall[]`
- `coverage_gaps_embedding_cluster_recall[]`
- `cross_source_flags_cross_source_validation[]`

## 核心任务

1. 审核 claim 是否真实、完整、可回链
2. 判断是否需要利用 recall 补足证据
3. 决定 pass / revise / reject
4. 形成 `review_notes_review_application[]`
5. 将通过的 claim 写入 `reviewed_claims_review_application[]`
6. 将与之绑定的 evidence 过滤/修正后写入 `reviewed_evidences_review_application[]`

## 输出对象

### review_recalls_review_application[]

```text
{ review_recall_id, run_id,
  normalized_claim_id,
  recall_source,
  recalled_object_ids: [],
  recall_reason }
```

### review_results_review_application[]

```text
{ review_result_id, run_id,
  normalized_claim_id,
  decision,
  reviewer_confidence,
  needs_recall,
  quality_flags: [] }
```

### review_notes_review_application[]

```text
{ review_note_id, run_id,
  normalized_claim_id,
  note_type,
  note_text,
  evidence_refs: [],
  suggested_fix }
```

### reviewed_claims_review_application[]

```text
{ reviewed_claim_id, run_id, paper_id,
  normalized_claim_id,
  reviewed_claim_text,
  claim_type,
  direction,
  sig_flag,
  evidence_level,
  study_design,
  entity_refs: [],
  quality_flags: [] }
```

### reviewed_evidences_review_application[]

```text
{ reviewed_evidence_id, run_id,
  reviewed_claim_id,
  source_evidence_id,
  stance,
  evidence_type,
  strength,
  exact_quote,
  quality_flags: [] }
```

## 数据流

```text
normalized_claims_claim_normalization + evidence_candidates_wide_recall + cluster_recalls_embedding_cluster_recall + coverage_gaps_embedding_cluster_recall
  -> L2 review
  -> review_results_review_application + review_notes_review_application
  -> reviewed_claims_review_application + reviewed_evidences_review_application
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `review_recalls_review_application`
- `review_results_review_application`
- `review_notes_review_application`
- `reviewed_claims_review_application`
- `reviewed_evidences_review_application`

### 建议关键列
- `review_results_review_application(review_result_id, run_id, normalized_claim_id, decision, needs_recall)`
- `review_notes_review_application(review_note_id, run_id, normalized_claim_id, note_type, note_text, evidence_refs)`
- `reviewed_claims_review_application(reviewed_claim_id, run_id, paper_id, normalized_claim_id, reviewed_claim_text, claim_type, direction, sig_flag, evidence_level, study_design)`
- `reviewed_evidences_review_application(reviewed_evidence_id, run_id, reviewed_claim_id, source_evidence_id, stance, evidence_type, strength, exact_quote)`

## 幂等设计

- `review_results_review_application` 唯一键：`(run_id, normalized_claim_id)`
- `reviewed_claims_review_application` 唯一键：`(run_id, normalized_claim_id)` 或稳定 `reviewed_claim_id`
- `reviewed_evidences_review_application` 唯一键：`(run_id, reviewed_claim_id, source_evidence_id)`
- 重跑 review 时整体覆盖 review / final apply 结果

## 失败处理与恢复

- review 失败：不得把 normalized claim 直接当 final claim 放行
- recall 不足：保留 `needs_recall=true`，进入 blocked 或回流路径
- evidence 质量不足：允许 reject claim 或降置信，但不能硬放行

## 下游消费者

- `FinalClaimExtract + SemanticDeduplication` → [FinalClaimExtract-semantic-deduplication.md](./FinalClaimExtract-semantic-deduplication.md)
- 审计与人工复核流程

## 质量要求

- reviewed claims 必须是可放行到 dedup 的产物，不是“也许差不多对”的中间结果
- review 必须给出足够证据和理由，而不是只给 pass/reject 标签
- reviewed evidence 必须真实支撑 reviewed claim

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../../20260328-quality_/phase1_human_review_checklist_v1.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `review_results_review_application`: `(run_id, normalized_claim_id)`。
- `reviewed_claims_review_application`: `(run_id, normalized_claim_id)`，确保每个 normalized claim 在当前 run 只有一个审核后版本。
- `reviewed_evidences_review_application`: 建议逻辑唯一键为 `(run_id, reviewed_claim_id, source_type, source_id, content)`。
- `review_notes_review_application`: `(run_id, review_id)` 或 `note_id` 主键即可，但同一次 review 不应无限追加重复摘要。

## 恢复语义细化

- review 规则、quality flags 或 recall 内容变化，必须使 `review_results_review_application/reviewed_claims_review_application/reviewed_evidences_review_application/review_notes_review_application` 整组重建。
- 已 reject 的 normalized claim 不得残留旧 reviewed_claim 影子版本。


