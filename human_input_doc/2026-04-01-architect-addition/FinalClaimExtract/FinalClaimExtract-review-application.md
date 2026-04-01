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

`ReviewApplication` 是 FinalClaimExtract 的放行门。它负责把 `ClaimNormalization` 的规范化 claim 层、`WideRecall` 的 evidence 层和 `EmbeddingClusterRecall` 的 recall 候选一起审阅，产出**可进入图阶段的 final claims / final evidences**。

## 模型 / 并发

- 模型：L2
- 并发：normalized claim 级并行，必要时 recall candidate 级并行
- 依赖：`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)，`FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)，`FinalClaimExtract + ClaimNormalization` → [FinalClaimExtract-claim-normalization.md](./FinalClaimExtract-claim-normalization.md)

## 输入对象

- `NormalizedClaims[]`
- `Evidences[]`
- `ClusterRecalls[]`
- `CoverageGaps[]`
- `CrossSourceFlags[]`

## 核心任务

1. 审核 claim 是否真实、完整、可回链
2. 判断是否需要利用 recall 补足证据
3. 决定 pass / revise / reject
4. 形成 `ReviewNotes[]`
5. 将通过的 claim 写入 `FinalClaims[]`
6. 将与之绑定的 evidence 过滤/修正后写入 `FinalEvidences[]`

## 输出对象

### ReviewResults[]

```text
{ review_result_id, run_id,
  normalized_claim_id,
  decision,
  reviewer_confidence,
  needs_recall,
  quality_flags: [] }
```

### ReviewNotes[]

```text
{ review_note_id, run_id,
  normalized_claim_id,
  note_type,
  note_text,
  evidence_refs: [],
  suggested_fix }
```

### FinalClaims[]

```text
{ final_claim_id, run_id, paper_id,
  normalized_claim_id,
  final_claim_text,
  claim_type,
  direction,
  sig_flag,
  evidence_level,
  study_design,
  entity_refs: [],
  quality_flags: [] }
```

### FinalEvidences[]

```text
{ final_evidence_id, run_id,
  final_claim_id,
  source_evidence_id,
  stance,
  evidence_type,
  strength,
  exact_quote,
  quality_flags: [] }
```

## 数据流

```text
NormalizedClaims + Evidences + ClusterRecalls + CoverageGaps
  -> L2 review
  -> ReviewResults + ReviewNotes
  -> FinalClaims + FinalEvidences
```

## 数据库写入

### 主表
- `review_recalls`
- `review_results`
- `review_notes`
- `final_claims`
- `final_evidences`

### 建议关键列
- `review_results(review_result_id, run_id, normalized_claim_id, decision, needs_recall)`
- `review_notes(review_note_id, run_id, normalized_claim_id, note_type, note_text, evidence_refs)`
- `final_claims(final_claim_id, run_id, paper_id, normalized_claim_id, final_claim_text, claim_type, direction, sig_flag, evidence_level, study_design)`
- `final_evidences(final_evidence_id, run_id, final_claim_id, source_evidence_id, stance, evidence_type, strength, exact_quote)`

## 幂等设计

- `review_results` 唯一键：`(run_id, normalized_claim_id)`
- `final_claims` 唯一键：`(run_id, normalized_claim_id)` 或稳定 `final_claim_id`
- `final_evidences` 唯一键：`(run_id, final_claim_id, source_evidence_id)`
- 重跑 review 时整体覆盖 review / final apply 结果

## 失败处理与恢复

- review 失败：不得把 normalized claim 直接当 final claim 放行
- recall 不足：保留 `needs_recall=true`，进入 blocked 或回流路径
- evidence 质量不足：允许 reject claim 或降置信，但不能硬放行

## 下游消费者

- `FinalClaimExtract + SemanticDeduplication` → [FinalClaimExtract-semantic-deduplication.md](./FinalClaimExtract-semantic-deduplication.md)
- `ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](../ClaimRelationBuild/ClaimRelationBuild-graph-construction.md)
- 审计与人工复核流程

## 质量要求

- final claims 必须是可放行产物，不是“也许差不多对”的中间结果
- review 必须给出足够证据和理由，而不是只给 pass/reject 标签
- final evidence 必须真实支撑 final claim

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../../20260328-quality_/phase1_human_review_checklist_v1.md`

## 数据库细化

### 审核输入召回
```text
review_recalls
  id UUID PK
  run_id UUID FK -> runs
  normalized_claim_id UUID FK -> normalized_claims
  source_type data_source_type
  source_id UUID
  score REAL
  content_snapshot TEXT
```

### 审核结果与质量标记
```text
review_results
  review_id UUID PK
  run_id UUID FK
  normalized_claim_id UUID FK -> normalized_claims
  verdict review_verdict
  reject_reason TEXT
  reviewer_model TEXT
  UNIQUE (run_id, normalized_claim_id)

review_quality_flags
  review_id UUID FK -> review_results
  category quality_flag_category
  code quality_flag_code
  detail TEXT

causal_language_flags
population_scope_flags
revision_deltas
```

### 审核后正式对象
```text
reviewed_claims
  reviewed_claim_id UUID PK
  run_id UUID FK
  normalized_claim_id UUID FK -> normalized_claims
  review_id UUID FK -> review_results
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
  UNIQUE (run_id, normalized_claim_id)

reviewed_evidences
  reviewed_evidence_id UUID PK
  run_id UUID FK
  reviewed_claim_id UUID FK -> reviewed_claims
  content TEXT
  source_id UUID
  source_type data_source_type
  stance evidence_stance
  strength REAL
  paper_id UUID
  is_supplementary BOOLEAN

review_notes
  note_id UUID PK
  run_id UUID FK
  review_id UUID FK -> review_results
  claim_id UUID
  verdict review_verdict
  summary TEXT
```

## 幂等键细化

- `review_results`: `(run_id, normalized_claim_id)`。
- `reviewed_claims`: `(run_id, normalized_claim_id)`，确保每个 normalized claim 在当前 run 只有一个审核后版本。
- `reviewed_evidences`: 建议逻辑唯一键为 `(run_id, reviewed_claim_id, source_type, source_id, content)`。
- `review_notes`: `(run_id, review_id)` 或 `note_id` 主键即可，但同一次 review 不应无限追加重复摘要。

## 恢复语义细化

- review 规则、quality flags 或 recall 内容变化，必须使 `review_results/reviewed_claims/reviewed_evidences/review_notes` 整组重建。
- 已 reject 的 normalized claim 不得残留旧 reviewed_claim 影子版本。
