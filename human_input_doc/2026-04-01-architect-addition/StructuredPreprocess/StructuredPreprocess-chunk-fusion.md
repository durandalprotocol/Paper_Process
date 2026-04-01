---
id: StructuredPreprocess_chunk_fusion
label: 统一分块融合
order: 303
parent_id: StructuredPreprocess
stage_type: module
main_semantic: StructuredPreprocess
sub_semantic: ChunkFusion
---

# StructuredPreprocess + ChunkFusion

## 模块定位

`ChunkFusion` 是 StructuredPreprocess 的统一融合器。它把 `TextCleaning / ImageUnderstanding / TableStructuring` 的文本、图像、表格三路结果，结合 `PhysicalSplitting` 的物理顺序索引，合成为后续分析只需要面对的一套统一语义入口：`fused_chunks_chunk_fusion[]`。

## 执行者

- 类型：纯代码
- 并发：paper 级并行，paper 内顺序合并
- 依赖：`StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)，`StructuredPreprocess + TextCleaning` → [StructuredPreprocess-text-cleaning.md](./StructuredPreprocess-text-cleaning.md)，`StructuredPreprocess + ImageUnderstanding` → [StructuredPreprocess-image-understanding.md](./StructuredPreprocess-image-understanding.md)，`StructuredPreprocess + TableStructuring` → [StructuredPreprocess-table-structuring.md](./StructuredPreprocess-table-structuring.md)

## 输入对象

- `clean_texts_text_cleaning[]`
- `clean_images_image_understanding[]`
- `clean_tables_table_structuring[]`
- `block_index_physical_splitting[]`

## 核心任务

1. 按 `block_index_physical_splitting` 恢复物理顺序
2. 过滤 `priority=0` 文本块
3. 把表格摘要转成 table chunks
4. 把图像摘要转成 figure chunks
5. 对文本块做 chunk merge/split
6. 附加 section_type、priority、has_stats、source references 等元数据
7. 形成统一 `fused_chunks_chunk_fusion[]`

## 输出对象

### fused_chunks_chunk_fusion[]

```text
{ chunk_id, run_id, paper_id,
  chunk_order,
  chunk_type,
  section_type,
  priority,
  chunk_text,
  has_stats,
  source_block_ids: [],
  source_table_ids: [],
  source_image_ids: [],
  quality_flags: [] }
```

### chunk_type
- text
- table
- figure
- mixed

## 数据流

```text
clean_texts_text_cleaning + clean_tables_table_structuring + clean_images_image_understanding + block_index_physical_splitting
  -> ordered fusion
  -> split/merge normalization
  -> fused_chunks_chunk_fusion[]
```

`fused_chunks_chunk_fusion[]` 是整个后续分析阶段的统一消费对象。FinalClaimExtract 默认不再直接读 `full.md`。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `fused_chunks_chunk_fusion`

### 建议字段
- `chunk_id`
- `run_id`
- `paper_id`
- `chunk_order`
- `chunk_type`
- `section_type`
- `priority`
- `chunk_text`
- `has_stats`
- `source_block_ids JSONB`
- `source_table_ids JSONB`
- `source_image_ids JSONB`
- `quality_flags JSONB`

## 幂等设计

- 唯一键建议：`(run_id, paper_id, chunk_order)`
- 同一 paper 重跑时整体覆盖该 paper 的 fused chunks
- 不允许在旧 chunk 后继续 append 新 chunk

## 失败处理与恢复

- 若 TextCleaning / ImageUnderstanding / TableStructuring 某一路缺失，`ChunkFusion` 仍可部分融合，但必须把缺失来源落到 `quality_flags`
- 若无法恢复稳定顺序，paper 级 blocked，不应生成不可信 chunk 序列

## 下游消费者

- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)
- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)
- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](../FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md)
- 各类 audit / debug / snapshot 工具

## 质量要求

- `fused_chunks_chunk_fusion[]` 必须是单一主入口
- 不能把图表信息留在旁路而不进入 chunk 层
- chunk 切分既不能过碎，也不能糊成超长块失去检索价值

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `fused_chunks_chunk_fusion` 按 `(run_id, block_id)` 唯一，意味着每个原始 block 在当前 run 中只对应一个 fused chunk 主结果。
- 若未来允许一个 block 裂变多个 chunk，则需把唯一键上调到 `(run_id, paper_id, chunk_order)`，但当前文稿先按 `StorgePRD-v2` 对齐。

## 恢复语义细化

- TextCleaning / ImageUnderstanding / TableStructuring 任一路变化都必须重建受影响 block 的 `fused_chunks_chunk_fusion`。
- `chunk_vectors` 必须跟随 `fused_text` 变化一起失效与重算。


