---
id: StructuredPreprocess_text_cleaning
label: 文本清洗
order: 302
branch: a
execution_slot: 302a
parent_id: StructuredPreprocess
stage_type: module
main_semantic: StructuredPreprocess
sub_semantic: TextCleaning
---

# StructuredPreprocess + TextCleaning

## 模块定位

`TextCleaning` 负责把 `PhysicalSplitting` 输出的原始文本块转成**可读、可分类、可用于后续 claim 提取**的清洁文本层。这一层不仅做清洗，还负责 section 语义判断和分析价值判断。

## 模型 / 并发

- 模型：L1
- 并发：全部 `text_blocks_physical_splitting` 可 block 级并行
- 依赖：`StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)

## 输入对象

### 来自 PhysicalSplitting
- `text_blocks_physical_splitting[]`
- `BlockIndex`

## L1 任务

- 文本清洗（LaTeX -> 可读文本）
- OCR 拼写纠错
- 断词修复
- 章节类型识别
- 分析价值判断
- 内容本质分类
- 标记 `table_slots` 和 `figure_slots`

## 输出对象

### clean_texts_text_cleaning[]

```text
{ block_id, run_id, paper_id,
  cleaned_text,
  section_type,
  priority,
  analytical_value,
  content_nature,
  table_slots: [{ position, table_ref }],
  figure_slots: [{ position, figure_ref }],
  quality_flags: [] }
```

### 字段说明
- `section_type`: ABSTRACT / INTRO / METHODS / RESULTS / DISCUSSION / CONCLUSION / REFERENCES / METADATA / OTHER
- `priority`: 0=跳过, 1=主分析, 2=次分析
- `analytical_value`: high / medium / low / none
- `content_nature`: narrative / statistical / metadata / methods / caption_reference / mixed

## 数据流

```text
text_blocks_physical_splitting[]
  -> L1 text cleaning + section typing + analytical classification
  -> clean_texts_text_cleaning[]
```

`clean_texts_text_cleaning[]` 是 StructuredPreprocess 文本主通道的正式输出，也是 `ChunkFusion` 合并与 `WideRecall` 提取的重要基础。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `clean_texts_text_cleaning`

### 建议字段
- `clean_texts_text_cleaning(block_id PK/FK to text_blocks_physical_splitting)`
- `run_id`
- `paper_id`
- `cleaned_text`
- `section_type`
- `priority`
- `analytical_value`
- `content_nature`
- `table_slots JSONB`
- `figure_slots JSONB`
- `quality_flags JSONB`

### 写入顺序
- 以 `block_id` 为粒度，对每个 block upsert `clean_texts_text_cleaning`

## 幂等设计

- 唯一键建议：`(run_id, block_id)`
- 同一 `run_id + block_id` 重跑时覆盖 `cleaned_text` 及全部分类字段
- 不允许为同一 block 生成多份并行版本而无版本控制

## 失败处理与恢复

- 单 block L1 失败：允许 block 级重试
- 多次失败后可标记 `quality_flags += ["cleaning_failed"]`，但不得装作正常 clean text
- 若 section_type 无法判定，应显式落 `OTHER`，而不是伪装成 RESULTS

## 下游消费者

- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)
- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)

## 质量要求

- LaTeX 与断词问题必须在本层被解决到不污染 claim 抽取
- methods / references / metadata 的识别必须足够稳定
- `table_slots` / `figure_slots` 必须帮助后续文本块与表图对象对齐

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `clean_texts_text_cleaning` 以 `(run_id, block_id)` 作为唯一键，确保同一原始 block 只存在一个当前 clean 结果。
- `table_slots` / `figure_slots` 更新必须与 `cleaned_text` 同步覆盖，避免文本和 slots 版本错位。

## 恢复语义细化

- 单个 block 清洗失败允许 block 级重试。
- 若 section_type 或 analytical_value 规则整体变化，应对同一 paper 全量重跑 `TextCleaning`，不要只局部修补少数 block。
- `TextCleaning` 结果变化后，`ChunkFusion` 的 `fused_chunks` 必须重建。


