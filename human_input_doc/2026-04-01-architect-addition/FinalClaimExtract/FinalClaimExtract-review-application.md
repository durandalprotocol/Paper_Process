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
2. `transformation_actions`：为了得到 `reviewed_claims_review_application` 版本做过哪些 rewrite / backfill / normalize  
3. `release_status`：review 通过后的对象当前处于 final 候选还是 context 保留摘要；正式 gate 仍以 `final_release_checks_review_application` 为准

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
- `supplement_extractions_embedding_cluster_recall[]`
- `cross_source_flags_cross_source_validation[]`
- `fused_chunks_chunk_fusion[]`
- 上游对象附带的 `warning_signals[]`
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

### review_quality_flags_review_application[]

```text
{ review_id,
  category,
  code,
  detail }
```

### causal_language_flags_review_application[]

```text
{ flag_id,
  review_id,
  code,
  detail }
```

### population_scope_flags_review_application[]

```text
{ flag_id,
  review_id,
  code,
  detail }
```

### revision_deltas_review_application[]

```text
{ delta_id,
  review_id,
  before_text,
  after_text,
  reason }
```

### reviewed_claims_review_application[]

```text
{ reviewed_claim_id, run_id, paper_id,
  normalized_claim_id,
  review_id,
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
  exact_quote,
  drugs: [],
  outcomes: [],
  populations: [],
  source_papers: [],
  conflict_notes: [],
  merged_claim_id,
  raw_claim_ids: [],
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
  quality_flags: [],
  is_supplementary }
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
  triggered_signal_codes: [],
  blocking_signal_codes: [],
  checks: [
    {
      name,
      category,
      blocking,
      passed,
      detail
    }
  ] }
```

- `checks` 是 final release gate 的结构化判定明细，不允许继续使用裸 `[]` 表示“由实现自行发挥”。
- `checks[].name` 采用**可扩展但受控**的固定命名：文档给出当前基线枚举；后续允许新增条目，但不得静默改写既有条目的含义。
- `checks[].blocking=true` 表示该项失败会直接阻断 `ready_for_final`；`blocking=false` 表示该项主要用于审计、消费轨迹与复核说明。
- `checks[].detail` 只负责解释，不得替代 `passed`；若 detail 明确写出不满足 final 准入，则对应 blocking check 不得仍写成 `passed=true`。
- `triggered_signal_codes` 用于记录本条 claim 在审批时命中的全部上游 `warning_signals.signal_code`。
- `blocking_signal_codes` 用于记录其中被审批层实际作为 final 阻断依据使用的 signal code；它是 `triggered_signal_codes` 的子集，不允许凭空生成未在上游出现的 code。

#### `final_release_checks_review_application.checks[]` 当前基线枚举

以下为当前实现已经稳定产出的 gate check 名单；后续可以增补，但不得省略或改名重用已有语义。

| check name | category | 默认语义 | 默认 blocking |
|---|---|---|---|
| `l2_review_completed` | review_status | L2 review 已完成并形成可消费裁决 | 是 |
| `has_evidence` | evidence | 已绑定正式 evidence | 是 |
| `provenance_available` | evidence | evidence / claim 具备 provenance 回链 | 是 |
| `exact_quote_available` | evidence | 具备 exact quote 或等价精确引句能力 | 是 |
| `source_scope_current_paper` | ownership | 语义归属为当前论文 | 是 |
| `ownership_current_paper` | ownership | ownership 复核未命中 context / external / uncertain | 是 |
| `claim_role_allowed` | semantic_role | 当前 `claim_role` 落在 paper profile 允许进入 final 的角色集合内 | 是 |
| `paper_primary_evidence_mode_ready_for_final` | evidence_mode | 当前论文证据模式允许 authoritative final 放行 | 是 |
| `claim_evidence_level_not_abstract_only` | evidence_mode | 该 claim 的 evidence level 不落入禁止直接 final 的 abstract-only 阻断态 | 是 |
| `claim_role_is_final_semantic_role` | semantic_role | claim role 属于 final 允许的语义角色层 | 是 |
| `topic_relevance_ready` | relevance | 未命中 topic drift / topic irrelevant 阻断 | 是 |
| `final_scope_not_contextual` | ownership | 未被 final gate 判定为应留在 context 层 | 是 |
| `needs_recall_false` | recall | 当前对象不需要额外 recall 才能安全放行 | 是 |
| `claim_atomic` | atomicity | claim 已满足原子性与可发布性要求 | 是 |
| `split_lineage_present_when_needed` | lineage | 若发生 split / atomization，则 lineage 完整 | 是 |
| `cluster_recalls_consumed` | audit_trace | review 已显式消费 cluster recall 辅助输入 | 否 |
| `coverage_gaps_consumed` | audit_trace | review 已显式消费 coverage gap 辅助输入 | 否 |
| `cross_source_flags_consumed` | audit_trace | review 已显式消费 cross-source flags | 否 |
| `fused_chunks_consumed` | audit_trace | review 已显式消费 fused chunk 主输入 | 否 |
| `clean_tables_or_images_available` | audit_trace | 需要时已具备 table / image 旁路消费能力 | 否 |

- 若后续新增新的 blocking check，必须同时更新本文档与 [PSQL-Schema-Registry.md](../PSQL-Schema-Registry.md)，并在审计中显式说明新增理由。
- `ready_for_final=true` 的最低要求是：所有 `blocking=true` 的 check 都 `passed=true`；任何 `blocking=true` 项失败时，只允许进入 `context_claims_reference_context` 或 blocked 路径，不得写入 authoritative `final_claims_semantic_deduplication`。
- `ReviewApplication` 必须显式消费上游 `warning_signals`，不得把这些风险静默丢失在 review 过程中。

#### 当前 runs 驱动的重点 `signal_code` 基线

以下 signal codes 均来自近期真实 runs，审批层必须重点处理：

| signal_family | 真实 signal codes |
|---|---|
| `ownership_scope` | `ownership_context_blocked` / `not_current_paper_scope` / `not_current_paper_finding` / `not_current_paper_primary_finding` / `ownership_uncertain` / `heuristic_context_scope` / `external_study_summary` / `possible_external_literature_summary` / `review_or_contextual_summary` / `intro_section_background` / `intro_section_background_context` |
| `claim_role_release` | `claim_role_blocked:recommendation` / `claim_role_blocked:cited_background` / `not_a_primary_finding` / `role_mismatch_with_primary_finding` / `interpretive_practice_implication` / `not_direct_outcome_result` |
| `evidence_traceability` | `paper_evidence_mode:abstract_only` / `abstract_only_source` / `claim_abstract_only` / `provenance_needs_recall` / `provenance_mismatch_with_excerpt` / `cross_source_review_required` / `cross_source_flag_present` / `multisource_context_available` |
| `content_integrity` | `boilerplate_contamination` / `fragmentary_quote` / `garbled_quote` / `incomplete_statement` / `weak_claim_integrity` / `needs_full_statement_recall` / `section_type_intro` |
| `merge_integrity` | `merge_unresolved:no_publishable_anchor` / `merge_unresolved:heterogeneous_focus` / `non_atomic_claim` |
| `topic_or_document_context` | `topic_drift_risk:blood_pressure_context` / `guideline_paper` / `guideline_recommendation` / `derived_from_review_of_other_guidelines` / `review_article_context` / `paper_title_suggests_review_or_commentary` |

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
normalized_claims_claim_normalization + paper_profiles_document_typing + evidence_candidates_wide_recall + cluster_recalls_embedding_cluster_recall + coverage_gaps_embedding_cluster_recall + supplement_extractions_embedding_cluster_recall + fused_chunks_chunk_fusion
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
- `final_release_checks_review_application.ready_for_final` 必须由 blocking checks 的通过情况决定，不得把 detail 里的说明文字当作“虽有问题但仍可放行”的补充注释。
- cited background / guideline context / mixed speculative content：允许保留为 `context_claims_reference_context`，但不得进入 authoritative `final_claims_semantic_deduplication` 集合。
- 当前论文的 method / objective / hypothesis / statistical plan 是否能进入 final，取决于 `paper_genre` 对允许角色集合的约束。
- `needs_recall=true` 或证据回链不足时，不得把对象标记为 ready for final。
- 上游 `warning_signals.blocking_candidate=true` 的对象，不得被静默忽略；必须在本模块被明确处理为：转成 `blocking_signal_codes`、降级为 advisory 并写明原因、或通过补证据/改写消解并留痕。
- 近期真实 runs 中已反复出现的 `boilerplate_contamination / fragmentary_quote / not_a_primary_finding / external_study_summary / paper_evidence_mode:abstract_only / topic_drift_risk:blood_pressure_context / merge_unresolved:*` 等 signals，必须在本模块有显式 disposition，不得只留在 `quality_flags`。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `review_recalls_review_application`
- `review_results_review_application`
- `review_quality_flags_review_application`
- `causal_language_flags_review_application`
- `population_scope_flags_review_application`
- `revision_deltas_review_application`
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
