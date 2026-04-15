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

`ReviewApplication` 是 FinalClaimExtract 中 review 裁决与 release 分流的交界模块。它负责把 `ClaimNormalization` 的规范化 claim 层、`WideRecall` 的 evidence 候选层和 `EmbeddingClusterRecall` 的 recall 候选一起审阅，产出：

- review 裁决记录：`review_results_review_application / review_notes_review_application`
- 可继续处理的对象：`reviewed_claims_review_application / reviewed_evidences_review_application`
- `reviewed_claims_review_application` -> `final_claims_semantic_deduplication / context_claims_reference_context` 的 gate trace：`final_release_checks_review_application`
- 平行保留的上下文对象：`context_claims_reference_context / context_evidences_reference_context`

本模块必须通过 chunk / table / image provenance 严格回链，而不是只信摘要文本。

`ReviewApplication` 必须把三类事情分开写清：

1. `verdict`：这条 normalized claim 在 review 视角下是 pass / revise / reject  
2. `transformation_actions`：为了得到 `reviewed_claims_review_application` 版本做过哪些 rewrite / split / backfill / normalize  
3. `release_status`：review 通过后的对象最终是进入 final release 候选，还是分流到 context 保留层

背景引文、guideline context 或 speculative claim 可以被保留，但不得越过 final release gate 直接进入 `final_claims_semantic_deduplication`。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；审核结论统一使用 `review_id / verdict / note_id / claim_text / original_evidence_id` 等正式主名。

## 模型 / 并发

- 模型：L2
- L2 默认并发：64
- 并发：normalized claim 级并行，必要时 recall candidate 级并行
- 依赖：`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)，`FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)，`FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)

## 输入对象

- `normalized_claims_claim_normalization[]`
- `paper_profiles_document_typing[]`
- `evidence_candidates_wide_recall[]`
- `cluster_recalls_embedding_cluster_recall[]`
- `coverage_gaps_embedding_cluster_recall[]`
- `cross_source_flags_cross_source_validation[]`
- `fused_chunks_chunk_fusion[]`
- `clean_tables_table_structuring[]`
- `clean_images_image_understanding[]`

## 模块边界

本模块负责：

- 对 normalized claim 做证据充分性与回链性审查
- 决定 `verdict`
- 决定并记录 `transformation_actions`
- 依据 `paper_profiles_document_typing + claim_role + source_scope + evidence` 生成 `final_release_checks_review_application`
- 把不进入 `final_claims_semantic_deduplication` 的可保留对象分流到 `context_claims_reference_context / context_evidences_reference_context`

本模块不负责：

- final 集合内部去重
- graph 建图
- 重新定义 `paper_genre / claim_role / source_scope` 的共享语义本体
- 把 `context_claims_reference_context` 再抬升为 `final_claims_semantic_deduplication`

## 核心任务

1. 审核 claim 是否真实、完整、可回链
2. 判断是否需要利用 recall 补足证据
3. 通过 chunk provenance 回看正文来源，并在需要时旁路回看 `clean_tables_table_structuring / clean_images_image_understanding` 细节
4. 决定 `pass / revise / reject`
5. 记录 review 过程中发生的 `transformation_actions`
6. 形成 `review_notes_review_application[]`
7. 将通过 review 的 claim 写入 `reviewed_claims_review_application[]`
8. 将与之绑定的 evidence 过滤/修正后写入 `reviewed_evidences_review_application[]`
9. 对 `reviewed_claims_review_application` 生成 `final_release_checks_review_application[]`
10. 将不进入 final 但需要保留的对象写入 `context_claims_reference_context[] / context_evidences_reference_context[]`

## 输出对象

### review_recalls_review_application[]

```text
{ review_recall_id, run_id,
  normalized_claim_id,
  source_type,
  source_id,
  score,
  content_snapshot }
```

### review_results_review_application[]

```text
{ review_id, run_id,
  normalized_claim_id,
  verdict,
  transformation_actions: [],
  reject_reason,
  reviewer_model,
  needs_recall,
  release_status,
  quality_flags: [] }
```

### review_notes_review_application[]

```text
{ note_id, run_id,
  review_id,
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
  review_id,
  claim_text,
  claim_type,
  direction,
  strength,
  sig_flag,
  evidence_level,
  study_design,
  exact_quote,
  drugs: [],
  outcomes: [],
  populations: [],
  source_papers: [],
  conflict_notes: [],
  entity_refs: [],
  quality_flags: [] }
```

### reviewed_evidences_review_application[]

```text
{ reviewed_evidence_id, run_id,
  reviewed_claim_id,
  original_evidence_id,
  content,
  source_type,
  source_id,
  chunk_id,
  location,
  stance,
  evidence_type,
  strength,
  exact_quote,
  provenance_refs: [],
  paper_id,
  quality_flags: [] }
```

### final_release_checks_review_application[]

```text
{ final_release_check_id, run_id,
  review_id,
  reviewed_claim_id,
  paper_genre,
  claim_role,
  source_scope,
  ready_for_final,
  checks: [] }
```

### context_claims_reference_context[]

```text
{ context_claim_id, run_id, paper_id,
  claim_text,
  claim_type,
  claim_role,
  source_scope,
  claim_family_id,
  granularity_level,
  exact_quote,
  source_papers: [],
  linked_final_candidate_id,
  quality_flags: [] }
```

### context_evidences_reference_context[]

```text
{ context_evidence_id, run_id,
  context_claim_id,
  content,
  source_type,
  source_id,
  chunk_id,
  location,
  exact_quote,
  provenance_refs: [],
  stance,
  paper_id,
  quality_flags: [] }
```

## 数据流

```text
normalized_claims_claim_normalization + paper_profiles_document_typing + evidence_candidates_wide_recall + cluster_recalls_embedding_cluster_recall + coverage_gaps_embedding_cluster_recall + fused_chunks_chunk_fusion
  -> L2 review（必要时旁路回到 `clean_tables_table_structuring / clean_images_image_understanding / cross_source_flags_cross_source_validation`）
  -> review_results_review_application + review_notes_review_application
  -> reviewed_claims_review_application + reviewed_evidences_review_application
  -> final_release_checks_review_application
  -> (a) final-eligible `reviewed_claims_review_application` subset
     or
     (b) context_claims_reference_context + context_evidences_reference_context
```

## release 判定原则

- `verdict=reject`：不得产生 `reviewed_claims_review_application`，更不得进入 `final_claims_semantic_deduplication / context_claims_reference_context`。
- `verdict=pass/revise`：可以产生 `reviewed_claims_review_application`，但仍需经过 `final_release_checks_review_application`。
- cited background / guideline context / mixed speculative content：允许保留为 `context_claims_reference_context`，但不得进入 authoritative `final_claims_semantic_deduplication` 集合。
- 当前论文的 method / objective / hypothesis / statistical plan 是否能进入 final，取决于 `paper_genre` 对允许角色集合的约束。
- `needs_recall=true` 或证据回链不足时，不得把对象标记为 ready for final。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `review_recalls_review_application`
- `review_results_review_application`
- `review_notes_review_application`
- `reviewed_claims_review_application`
- `reviewed_evidences_review_application`
- `final_release_checks_review_application`
- `context_claims_reference_context`
- `context_evidences_reference_context`

## 幂等设计

- `review_results_review_application` 唯一键：`(run_id, normalized_claim_id)`
- `reviewed_claims_review_application` 唯一键：`(run_id, normalized_claim_id)` 或稳定 `reviewed_claim_id`
- `reviewed_evidences_review_application` 唯一键：`(run_id, reviewed_claim_id, original_evidence_id)`
- `final_release_checks_review_application` 唯一键：`(run_id, reviewed_claim_id)`
- 重跑 review 时整体覆盖 review / reviewed / final-release-check / context 分流结果

## 失败处理与恢复

- review 失败：不得把 `normalized_claims_claim_normalization` 直接当 `reviewed_claims_review_application` 或 `final_claims_semantic_deduplication` 放行
- recall 不足：保留 `needs_recall=true`，进入 blocked 或回流路径
- evidence 质量不足：允许 reject claim 或保留在 context，但不能硬放行到 final
- final gate 不通过：允许写入 `context_claims_reference_context`，但不得绕过 `SemanticDeduplication` 直接写 `final_claims_semantic_deduplication`

## 下游消费者

- `FinalClaimExtract + SemanticDeduplication` → [FinalClaimExtract-semantic-deduplication.md](./FinalClaimExtract-semantic-deduplication.md)
- 审计与人工复核流程

## 质量要求

- `reviewed_claims_review_application` 必须是可放行到 dedup 的产物，不是“也许差不多对”的中间结果
- pass/revise 不等于 final release；review 通过的对象仍需经过 final gate
- review 必须给出足够证据和理由，而不是只给 pass/reject 标签
- `reviewed_evidences_review_application` 必须真实支撑 `reviewed_claims_review_application`
- `context_claims_reference_context` 必须是“可保留的上下文对象”，不是 reject 残渣
- 所有放行对象都必须能回到 `chunk_id`，并在需要时继续回到 `clean_tables_table_structuring / clean_images_image_understanding` provenance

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
- `reviewed_evidences_review_application`: 建议逻辑唯一键为 `(run_id, reviewed_claim_id, original_evidence_id)`；若原始 evidence 无法稳定复用，则至少保证 `(run_id, reviewed_claim_id, source_type, source_id, content)` 不重复。
- `review_notes_review_application`: `(run_id, review_id)` 或 `note_id` 主键即可，但同一次 review 不应无限追加重复摘要。

## 恢复语义细化

- review 规则、quality flags 或 recall 内容变化，必须使 `review_results_review_application/reviewed_claims_review_application/reviewed_evidences_review_application/review_notes_review_application` 整组重建。
- 已 reject 的 normalized claim 不得残留旧 reviewed_claim 影子版本。
