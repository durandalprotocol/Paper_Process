---
id: StructuredPreprocess
label: 结构化预处理
order: 300
parent_id: architecture_root
stage_type: stage
main_semantic: StructuredPreprocess
sub_semantic: Index
outputs:
  - canonical_text_nodes_physical_splitting
  - canonical_table_bundles_physical_splitting
  - canonical_image_bundles_physical_splitting
  - block_index_physical_splitting
  - clean_texts_text_cleaning
  - clean_tables_table_structuring
  - clean_images_image_understanding
  - fused_chunks_chunk_fusion
  - cross_source_flags_cross_source_validation
---

# StructuredPreprocess：结构化预处理

`StructuredPreprocess` 负责把由 `paper_parses_mineru_structured_extraction` 与 `parse_bundles_mineru_structured_extraction` 索引的 parse 大对象资产先融合成 `canonical_text_nodes_physical_splitting`、`canonical_table_bundles_physical_splitting`、`canonical_image_bundles_physical_splitting`、`block_index_physical_splitting`，再转成统一对象层，让下游只面对稳定的正式对象，而不再直接读取原始 parse 文件。

## 本阶段包含的文档

- `StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)
- `StructuredPreprocess + TextCleaning` → [StructuredPreprocess-text-cleaning.md](./StructuredPreprocess-text-cleaning.md)
- `StructuredPreprocess + ImageUnderstanding` → [StructuredPreprocess-image-understanding.md](./StructuredPreprocess-image-understanding.md)
- `StructuredPreprocess + TableStructuring` → [StructuredPreprocess-table-structuring.md](./StructuredPreprocess-table-structuring.md)
- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)

## 阶段职责

- 同时消费 `full.md`、`content_list_v2.json`、`*_content_list.json`、`layout.json`、`*_model.json`、`images/`
- 建立 `canonical_text_nodes_physical_splitting / canonical_table_bundles_physical_splitting / canonical_image_bundles_physical_splitting / block_index_physical_splitting`
- 对 `clean_texts_text_cleaning`、`clean_tables_table_structuring`、`clean_images_image_understanding` 三路分别做清洗与结构化
- 统一合并为 `fused_chunks_chunk_fusion`
- 为跨源冲突打标

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；共享字段主名、`source_refs / provenance_refs` 边界、`active/current` 语义与失败/阻断记录约束统一以 [共享语义契约](../shared-semantics.md) 为准；本阶段重点对象为 `canonical_text_nodes_physical_splitting`、`canonical_table_bundles_physical_splitting`、`canonical_image_bundles_physical_splitting`、`block_index_physical_splitting`、`clean_texts_text_cleaning`、`clean_tables_table_structuring`、`clean_images_image_understanding`、`fused_chunks_chunk_fusion`、`cross_source_flags_cross_source_validation`。

## 正式传递原则

- 数据库是唯一正式转递源。
- `PhysicalSplitting` 是本阶段唯一允许直接读取被数据库索引的 parse 大对象资产的入口；其职责是先把多源 parse 大对象资产融合成 canonical 骨架对象。
- `fused_chunks_chunk_fusion / clean_tables_table_structuring / clean_images_image_understanding / cross_source_flags_cross_source_validation` 是 `FinalClaimExtract` 的正式输入。
- runs 副本仅供调试核对，不承担业务中继。

## 放行条件

- text/table/image 三路结果都已显式进入 DB
- canonical text/table/image 骨架已完成多源对齐，而不是只从 markdown 单路切分
- `fused_chunks_chunk_fusion` 已具备稳定 lineage 与 source 回链
- 关键跨源冲突已显式打标而不是被吞掉

## authority 来源

- `../index.md`
- `../PaperParse/PaperParse-mineru-structured-extraction.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../OCR.txt`
