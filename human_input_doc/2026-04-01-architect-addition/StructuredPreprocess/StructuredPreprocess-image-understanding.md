---
id: StructuredPreprocess_image_understanding
label: 图像理解
order: 302
branch: b
execution_slot: 302b
parent_id: StructuredPreprocess
stage_type: module
main_semantic: StructuredPreprocess
sub_semantic: ImageUnderstanding
---

# StructuredPreprocess + ImageUnderstanding

## 模块定位

`ImageUnderstanding` 负责把 `PhysicalSplitting` 中抽出的原始图像对象转成**可检索、可回链、可参与后续 claim/evidence 推理**的图像语义层。它不是简单 OCR，而是图像配对、图注理解、视觉摘要与数据点抽取的组合模块。

## 模型 / 并发

- 模型：OCR + L1
- 并发：全部 `raw_images_physical_splitting` 可 image 级并行
- 依赖：`StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)

## 输入对象

- `raw_images_physical_splitting[]`
- `BlockIndex`
- 相关 `text_blocks_physical_splitting`（用于定位图注上下文）

## 核心任务

1. 图像路径与图注配对
2. OCR 抽取基础文本（如图中文字）
3. 图像类型判断
4. 图像描述生成
5. 关键数据点提取
6. 图像结论摘要
7. 形成可进入统一 chunk 层的图像语义对象

## 输出对象

### clean_images_image_understanding[]

```text
{ raw_image_id, image_id, run_id, paper_id,
  image_path,
  caption,
  figure_type,
  description,
  data_points: [],
  conclusion,
  source_block_id,
  quality_flags: [] }
```

### figure_type 示例
- forest_plot
- flowchart
- ranking_chart
- survival_curve
- bar_chart
- line_chart
- table_like_figure
- general

## 数据流

```text
raw_images_physical_splitting[]
  -> caption pairing
  -> OCR / visual parse
  -> typed image summary
  -> clean_images_image_understanding[]
```

`clean_images_image_understanding[]` 将被 `ChunkFusion` 转为 figure chunks，并被 `CrossSourceValidation` 用于跨源校验。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `clean_images_image_understanding`

### 建议字段
- `image_id`
- `run_id`
- `paper_id`
- `image_path`
- `caption`
- `figure_type`
- `description`
- `data_points JSONB`
- `conclusion`
- `source_block_id`
- `quality_flags JSONB`

## 幂等设计

- 唯一键建议：`(run_id, raw_image_id)` 或 `(run_id, paper_id, image_order)`
- 图像重跑应覆盖旧解析结果
- 不允许对同一图像追加多个 `clean_images_image_understanding` 版本而不清理旧版本

## 失败处理与恢复

- 图像文件缺失：落 stub 记录 + `quality_flags += ["image_missing"]`
- OCR 失败：允许保留 caption-only 结果，但必须标记 `ocr_failed`
- 视觉解析失败：允许保留最低限度 `caption + figure_type=general`，但不得冒充高质量视觉理解

## 下游消费者

- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)
- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)

## 质量要求

- 原文存在的图像不得静默丢失
- 图注与图像配对关系必须可信
- 图像语义结果必须足以参与 evidence 检索，而不是只有一个空 caption

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../OCR.txt`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `clean_images_image_understanding` 以 `(run_id, raw_image_id)` 唯一，保证同一原始图像只有一个当前解析结果。
- `image_vectors` 以 `(run_id, clean_image_id)` 唯一，保证向量与当前 clean image 绑定。

## 恢复语义细化

- 若 OCR、caption pairing 或 figure_type 逻辑变化，应对受影响 paper 全量重跑 `ImageUnderstanding`。
- `ImageUnderstanding` 重跑后，`ChunkFusion`、`CrossSourceValidation`、`WideRecall`、`EmbeddingClusterRecall` 的图像相关路径必须视为失效。


