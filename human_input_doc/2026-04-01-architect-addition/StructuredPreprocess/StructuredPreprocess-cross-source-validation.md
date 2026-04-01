---
id: StructuredPreprocess_cross_source_validation
label: 跨源校验
order: 304
parent_id: StructuredPreprocess
stage_type: module
main_semantic: StructuredPreprocess
sub_semantic: CrossSourceValidation
---

# StructuredPreprocess + CrossSourceValidation

## 模块定位

`CrossSourceValidation` 负责做文本、表格、图像三路结果之间的跨源一致性检查。它不是为了阻断一切不一致，而是为了把**潜在冲突显式化**，让后续 FinalClaimExtract/2 知道哪里存在源间不对齐风险。

## 模型 / 并发

- 模型：L1
- 并发：paper 级并行，paper 内 candidate pair 并行
- 依赖：`StructuredPreprocess + TextCleaning` → [StructuredPreprocess-text-cleaning.md](./StructuredPreprocess-text-cleaning.md)，`StructuredPreprocess + ImageUnderstanding` → [StructuredPreprocess-image-understanding.md](./StructuredPreprocess-image-understanding.md)，`StructuredPreprocess + TableStructuring` → [StructuredPreprocess-table-structuring.md](./StructuredPreprocess-table-structuring.md)，`StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)

## 输入对象

- `CleanTexts[]`
- `CleanTables[]`
- `CleanImages[]`
- `FusedChunks[]`

## 核心任务

1. 找出文本中引用表格/图像但内容不一致的区域
2. 检测表格数字与正文数字是否明显冲突
3. 检测图片结论与正文论述是否矛盾
4. 输出 `CrossSourceFlags[]`，供后续提取与审核阶段使用

## 输出对象

### CrossSourceFlags[]

```text
{ flag_id, run_id, paper_id,
  flag_type,
  severity,
  text_block_ref,
  table_ref,
  image_ref,
  explanation,
  suggested_action }
```

### flag_type 示例
- text_table_mismatch
- text_figure_mismatch
- duplicated_conflicting_stat
- unresolved_cross_source_reference

## 数据流

```text
CleanTexts + CleanTables + CleanImages + FusedChunks
  -> cross-source comparison
  -> CrossSourceFlags[]
```

这些 flags 不直接改写 chunk，而是在后续 extraction / review 阶段提供风险上下文。

## 数据库写入

### 主表
- 建议新增 `cross_source_flags`
- 若暂不新增，可挂在 `clean_texts` / `fused_chunks` 的 JSONB 风险字段中，但不推荐长期如此

### 建议字段
- `flag_id`
- `run_id`
- `paper_id`
- `flag_type`
- `severity`
- `text_block_ref`
- `table_ref`
- `image_ref`
- `explanation`
- `suggested_action`

## 幂等设计

- 唯一键建议：`(run_id, paper_id, flag_type, text_block_ref, table_ref, image_ref)`
- 相同候选对重跑时覆盖旧 flag 描述与严重度

## 失败处理与恢复

- 若某一路源不存在（例如无图），应跳过相应比较而不是报假冲突
- 若 L1 无法判断，应落 `severity=unknown` 与 explanation，而不是静默忽略 candidate

## 下游消费者

- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)（用于增强 extraction 上下文）
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](../FinalClaimExtract/FinalClaimExtract-review-application.md)（用于人工/LLM 复核时提示冲突来源）
- `ClaimRelationBuild + FeedbackOrchestration` → [ClaimRelationBuild-feedback-orchestration.md](../ClaimRelationBuild/ClaimRelationBuild-feedback-orchestration.md)（用于识别系统性问题）

## 质量要求

- 本模块的价值在于显式暴露风险，而不是制造大量误报噪声
- 严重 flag 不得丢失
- 轻微不一致可保留 warning 级别，但必须有回链对象

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

### cross_source_flags
```text
cross_source_flags
  flag_id UUID PK
  run_id UUID FK -> runs
  paper_id UUID FK -> papers
  chunk_id UUID FK -> fused_chunks
  data_point TEXT
  text_value TEXT
  table_value TEXT
  figure_value TEXT
  status cross_source_status
  note TEXT
  created_at TIMESTAMPTZ
```

### 索引
- `idx_csf_chunk (run_id, chunk_id)`
- `idx_csf_status (run_id, status)`

## 幂等键细化

- 可用逻辑唯一键：`(run_id, chunk_id, data_point)`；若同一 data_point 存在多个冲突维度，可扩到 `(run_id, chunk_id, data_point, status)`。
- 同一 chunk 的同一冲突不应因重复比对而落多条重复 flag。

## 恢复语义细化

- 跨源校验规则变化时应重跑受影响 paper 的全部 `cross_source_flags`。
- `WideRecall` 和 `ReviewApplication` 应总是读取当前 active flags，而不是旧 snapshot。
