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

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；若与局部旧名冲突，以 `chunk_id / content / mention_id / exact_quote / provenance_refs` 等正式主名为准。

## 模型 / 并发

- 实体识别：L1
- claim 提取：按 section 分层，核心 section 用 L2，次级 section 可 L1 或升级 L2
- evidence 抽取：L2
- L1 默认并发：128
- L2 默认并发：64
- 并发：chunk 级并行，paper 内分 section 批次调度

## 上游依赖

- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](../StructuredPreprocess/StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](../StructuredPreprocess/StructuredPreprocess-cross-source-validation.md)

## 输入对象

- `fused_chunks_chunk_fusion[]`（主消费入口）
- `cross_source_flags_cross_source_validation[]`
- `clean_tables_table_structuring[]`（用于 table chunk 的数值与 caption provenance 补证据）
- `clean_images_image_understanding[]`（用于 figure chunk 的 caption / OCR / conclusion provenance 补证据）

## 核心任务

1. 对 `priority>0` 的 chunks 做 raw claim 提取
2. 按 `chunk_type=text/table/figure` 采用不同召回提示与抽取策略
3. 对 raw claim 做 evidence 候选检索与抽取
4. 抽取干预、结局、人群、设计类型等实体
5. 保留足够的 exact quote、source chunk、section type、stats 与 provenance 信息
6. 记录 skipped / failed / rejected 结果，避免静默丢失
7. 本模块只产出候选层，不产出正式 `final_*`

## 输出对象

### raw_claims_wide_recall[]

```text
{ raw_claim_id, run_id, paper_id,
  chunk_id,
  claim_text,
  claim_type,
  direction,
  sig_flag,
  exact_quote,
  section_type,
  provider_tier,
  warning_signals: [],
  quality_flags: [] }
```

### evidence_candidates_wide_recall[]

```text
{ evidence_id, run_id, paper_id,
  raw_claim_id,
  chunk_id,
  content,
  exact_quote,
  source_type,
  source_id,
  stance,
  evidence_type,
  stats: [],
  strength,
  provenance_refs: [],
  warning_signals: [],
  quality_flags: [] }
```

### entity_mentions_wide_recall[]

```text
{ mention_id, run_id, paper_id,
  raw_claim_id,
  surface_form,
  canonical_name,
  entity_type,
  chunk_id,
  warning_signals: [],
  quality_flags: [] }
```

### claim_statistics_wide_recall[]

```text
{ stat_id, run_id, paper_id,
  metric,
  metric_value,
  note }
```

- `WideRecall` 可以发出 `warning_signals`，但这些 signals 只用于把风险传给下游审批层，不构成 final/context 裁决。
- 当前真实 runs 已稳定出现的 `WideRecall` 基线 signals 包括：
  - `cross_source_review_required`
  - `multisource_context_available`
  - `topic_drift_risk:blood_pressure_context`
- 上述 signals 必须随 `raw_claims_wide_recall / evidence_candidates_wide_recall / entity_mentions_wide_recall` 一路传递，不得在进入 `ReviewApplication` 之前静默丢失。

## 数据流

```text
fused_chunks_chunk_fusion[]
  -> claim extraction
  -> raw_claims_wide_recall[]
  -> evidence recall/extract（必要时旁路回到 clean_tables / clean_images provenance）
  -> evidence_candidates_wide_recall[]
  -> entity extract
  -> entity_mentions_wide_recall[]
```

`WideRecall` 结束后，系统拥有宽口径 raw claim 层，但还没有完成去重、归并、规范化和审核。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `raw_claims_wide_recall`
- `evidence_candidates_wide_recall`
- `entity_mentions_wide_recall`
- `claim_statistics_wide_recall`

### 建议关键列
- `raw_claims_wide_recall(raw_claim_id, run_id, paper_id, chunk_id, claim_text, claim_type, direction, sig_flag, exact_quote, provider_tier)`
- `evidence_candidates_wide_recall(evidence_id, run_id, raw_claim_id, chunk_id, content, source_type, source_id, stance, evidence_type, strength, exact_quote, provenance_refs)`
- `entity_mentions_wide_recall(mention_id, run_id, paper_id, raw_claim_id, canonical_name, entity_type, chunk_id)`
- `claim_statistics_wide_recall(stat_id, run_id, paper_id, metric, metric_value, note)`

## 幂等设计

### raw claim
- 唯一键建议：使用稳定逻辑签名，如 `(run_id, paper_id, chunk_id, claim_text)`
- 同一 chunk 重跑覆盖旧 raw claims

### evidence
- 唯一键建议：使用稳定逻辑签名，如 `(run_id, raw_claim_id, content, source_type, source_id)`
- evidence 重跑覆盖旧 evidence 集合

### entity
- 唯一键建议：使用稳定逻辑签名，如 `(run_id, raw_claim_id, canonical_name, entity_type, chunk_id)`
- 先保留 surface 粒度，后续 ClaimNormalization 再做规范化合并

### statistics
- 唯一键建议：使用稳定逻辑签名，如 `(run_id, paper_id, metric, note)`
- 统计观测用于审计与调参，不得反向覆盖 claim/evidence 主对象

## 失败处理与恢复

- claim 提取空结果：必须区分“真的没有 claim”与“调用失败”
- evidence 检索失败：保留 claim，但打 `no_evidence_yet`，不得伪造 evidence
- entity 噪声过高：允许保留，但必须打 `entity_low_precision`
- 命中 `cross_source_review_required / multisource_context_available / topic_drift_risk:*` 时，应写入 `warning_signals` 并继续交给下游审批层处理；不得在本模块直接替代 review / final release 裁决

## 下游消费者

- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract-embedding-cluster-recall.md)
- `FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)

## 质量要求

- 不允许 methods / metadata 垃圾内容大规模进入 raw claims
- evidence 必须能回到 chunk / table / figure provenance
- 若 entity 抽取只剩章节名和论文标题残片，应直接判为失败，不得写入正式结果
- table / figure chunk 不得被当作普通正文 chunk 粗暴处理，必须保留其独立来源语义
- `WideRecall` 命中的风险必须结构化保留为 `warning_signals`；上游发现风险但未显式传给 `ReviewApplication`，视为本模块质量不合格

## authority 来源

- `../index.md`
- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../../20260328-quality_/phase1_human_review_checklist_v1.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `raw_claims_wide_recall` 建议逻辑唯一键：`(run_id, paper_id, chunk_id, claim_text)`；若实现采用归一化签名，也必须保证重跑稳定。
- `claim_statistics_wide_recall` 建议逻辑唯一键：`(run_id, paper_id, metric, note)`；若同一 metric 需要多条分组统计，必须把分组维度显式写入 `note`。
- 二次补提取若形成额外候选或统计，只能新增独立记录，不得覆盖首轮正常提取痕迹。

## 恢复语义细化

- 单 chunk 重跑 WideRecall 时，应先清理该 chunk 关联的 `raw_claims_wide_recall` 与 `claim_statistics_wide_recall`，再重写。
- 若 `CrossSourceValidation` 产出的 `cross_source_flags_cross_source_validation` 变化，相关 chunk 的 `WideRecall` 结果需要重算，以更新并重传对应 `warning_signals`。
