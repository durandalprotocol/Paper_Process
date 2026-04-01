---
id: StructuredPreprocess
label: 结构化预处理
order: 300
parent_id: architecture_root
stage_type: stage
main_semantic: StructuredPreprocess
sub_semantic: Index
outputs:
  - text_blocks_physical_splitting
  - raw_tables_physical_splitting
  - raw_images_physical_splitting
  - block_index_physical_splitting
  - clean_texts_text_cleaning
  - clean_tables_table_structuring
  - clean_images_image_understanding
  - fused_chunks_chunk_fusion
  - cross_source_flags_cross_source_validation
---

# StructuredPreprocess：结构化预处理

`StructuredPreprocess` 负责把 `PaperParse` 的 parse authority 转成统一对象层，让下游只面对稳定的 text/table/image/chunk 数据结构，而不再直接读取原始 parse 文件。

## 本阶段包含的文档

- `StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)
- `StructuredPreprocess + TextCleaning` → [StructuredPreprocess-text-cleaning.md](./StructuredPreprocess-text-cleaning.md)
- `StructuredPreprocess + ImageUnderstanding` → [StructuredPreprocess-image-understanding.md](./StructuredPreprocess-image-understanding.md)
- `StructuredPreprocess + TableStructuring` → [StructuredPreprocess-table-structuring.md](./StructuredPreprocess-table-structuring.md)
- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)

## 阶段职责

- 同时消费 `full.md`、`content_list_v2.json`、`layout.json`、`*_model.json`、`images/`
- 建立 block / raw table / raw image / block index
- 对文本、表格、图像三路做清洗与结构化
- 统一合并为 `fused_chunks`
- 为跨源冲突打标

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；本阶段重点对象为 `text_blocks_physical_splitting`、`raw_tables_physical_splitting`、`raw_images_physical_splitting`、`block_index_physical_splitting`、`clean_texts_text_cleaning`、`clean_tables_table_structuring`、`clean_images_image_understanding`、`fused_chunks_chunk_fusion`、`cross_source_flags_cross_source_validation`。

## 正式传递原则

- 数据库是唯一正式转递源。
- `fused_chunks_chunk_fusion / clean_tables_table_structuring / clean_images_image_understanding / cross_source_flags_cross_source_validation` 是 `FinalClaimExtract` 的正式输入。
- runs 副本仅供调试核对，不承担业务中继。

## 放行条件

- text/table/image 三路结果都已显式进入 DB
- `fused_chunks_chunk_fusion` 已具备稳定 lineage 与 source 回链
- 关键跨源冲突已显式打标而不是被吞掉

## authority 来源

- `../index.md`
- `../PaperParse/PaperParse-mineru-structured-extraction.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../OCR.txt`
