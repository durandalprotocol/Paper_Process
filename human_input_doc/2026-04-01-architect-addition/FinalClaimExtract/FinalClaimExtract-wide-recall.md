---
id: FinalClaimExtract_wide_recall
label: 宽口径召回
order: 401
branch: a
execution_slot: 401a
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: WideRecall
---

# FinalClaimExtract + WideRecall

## 模块定位

`WideRecall` 是 FinalClaimExtract 的粗提取入口，目标不是一次得到最终答案，而是**尽量不漏掉高价值 claim / evidence / entity**。它采取宽口径策略，但必须保持可回链与基本结构化质量。

## 模型 / 并发

- 实体识别：L1
- claim 提取：按 section 分层，核心 section 用 L2，次级 section 可 L1 或升级 L2
- evidence 抽取：L2
- 并发：chunk 级并行，paper 内分 section 批次调度

## 上游依赖

- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](../StructuredPreprocess/StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](../StructuredPreprocess/StructuredPreprocess-cross-source-validation.md)

## 输入对象

- `FusedChunks[]`
- `CrossSourceFlags[]`
- `CleanTables[]`
- `CleanImages[]`

## 核心任务

1. 对 priority>0 的 chunks 做 raw claim 提取
2. 对 raw claim 做 evidence 候选检索与抽取
3. 抽取干预、结局、人群、设计类型等实体
4. 保留足够的 exact quote、source chunk、section type、stats 信息
5. 记录 skipped / degraded / rejected 结果，避免静默丢失

## 输出对象

### RawClaims[]

```text
{ raw_claim_id, run_id, paper_id,
  source_chunk_id,
  claim_text,
  claim_type,
  direction,
  sig_flag,
  exact_quote,
  section_type,
  provider_tier,
  quality_flags: [] }
```

### Evidences[]

```text
{ evidence_id, run_id, paper_id,
  raw_claim_id,
  source_chunk_id,
  evidence_text,
  exact_quote,
  stance,
  evidence_type,
  stats: [],
  strength,
  quality_flags: [] }
```

### Entities[]

```text
{ entity_id, run_id, paper_id,
  raw_claim_id,
  surface_form,
  canonical_name,
  entity_type,
  source_chunk_id,
  quality_flags: [] }
```

## 数据流

```text
FusedChunks[]
  -> claim extraction
  -> RawClaims[]
  -> evidence recall/extract
  -> Evidences[]
  -> entity extract
  -> Entities[]
```

`WideRecall` 结束后，系统拥有宽口径 raw claim 层，但还没有完成去重、归并、规范化和审核。

## 数据库写入

### 主表
- `raw_claims`
- `evidences`
- `entities`

### 建议关键列
- `raw_claims(raw_claim_id, run_id, paper_id, source_chunk_id, claim_text, claim_type, direction, sig_flag, exact_quote, provider_tier)`
- `evidences(evidence_id, run_id, raw_claim_id, source_chunk_id, stance, evidence_type, strength, exact_quote)`
- `entities(entity_id, run_id, paper_id, raw_claim_id, canonical_name, entity_type, source_chunk_id)`

## 幂等设计

### raw claim
- 唯一键建议：`(run_id, paper_id, source_chunk_id, claim_order)`
- 同一 chunk 重跑覆盖旧 raw claims

### evidence
- 唯一键建议：`(run_id, raw_claim_id, source_chunk_id, evidence_order)`
- evidence 重跑覆盖旧 evidence 集合

### entity
- 唯一键建议：`(run_id, paper_id, source_chunk_id, entity_order)`
- 先保留 surface 粒度，后续 ClaimNormalization 再做规范化合并

## 失败处理与恢复

- claim 提取空结果：必须区分“真的没有 claim”与“调用失败”
- evidence 检索失败：保留 claim，但打 `no_evidence_yet`，不得伪造 evidence
- entity 噪声过高：允许保留，但必须打 `entity_low_precision`

## 下游消费者

- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)
- `FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)

## 质量要求

- 不允许 methods / metadata 垃圾内容大规模进入 raw claims
- evidence 必须能回到 chunk / table / figure
- entity 不得严重退化成章节名和论文标题残片

## authority 来源

- `../index.md`
- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../../20260328-quality_/phase1_human_review_checklist_v1.md`

## 数据库细化

### raw_claims
```text
raw_claims
  raw_claim_id UUID PK
  run_id UUID FK -> runs
  paper_id UUID FK -> papers
  chunk_id UUID FK -> fused_chunks
  claim_text TEXT
  claim_type claim_type
  direction claim_direction
  exact_quote TEXT
  drugs TEXT[]
  outcomes TEXT[]
  populations TEXT[]
  strength evidence_strength
  significance sig_flag
  data_source data_source_type
  conflict_warnings JSONB
  is_supplement BOOLEAN DEFAULT FALSE
  created_at TIMESTAMPTZ
```

### claim_statistics
```text
claim_statistics
  stat_id UUID PK
  run_id UUID FK
  raw_claim_id UUID FK -> raw_claims
  value TEXT
  unit TEXT
  context TEXT
  source_type data_source_type
  source_id UUID
  location TEXT
  cross_source_status cross_source_status
  created_at TIMESTAMPTZ
```

### WideRecall 实际写入对象
- `raw_claims`
- `claim_statistics`
- 原始 evidence 候选信息最终在 MergeRefinement 的 `evidences` 体系内沉淀，但 WideRecall 阶段至少要保留足够中间上下文以供后续 merge/review。

## 幂等键细化

- `raw_claims` 建议逻辑唯一键：`(run_id, paper_id, chunk_id, claim_text)` 或更稳妥地用 `(run_id, paper_id, chunk_id, claim_order)`。
- `claim_statistics` 建议逻辑唯一键：`(run_id, raw_claim_id, value, context, source_type, source_id)`。
- `is_supplement=TRUE` 的二次提取 claim 不能覆盖一轮正常提取 claim，二者必须可区分。

## 恢复语义细化

- 单 chunk 重跑 WideRecall 时，应先清理该 chunk 关联的 `raw_claims` 与 `claim_statistics`，再重写。
- 若 `CrossSourceValidation` 产出的 cross-source flags 变化，相关 chunk 的 WideRecall 结果需要重算，以更新 `conflict_warnings`。
