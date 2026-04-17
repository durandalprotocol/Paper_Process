---
id: StructuredPreprocess_physical_splitting
label: 物理切分
order: 301
parent_id: StructuredPreprocess
stage_type: module
main_semantic: StructuredPreprocess
sub_semantic: PhysicalSplitting
---

# StructuredPreprocess + PhysicalSplitting

## 模块定位

`PhysicalSplitting` 是整个系统的 parse 多源融合入口。它不做语义判断，不调用 LLM，只做**稳定、可回放、可定位**的骨架建立：把 `paper-assets/{paper_id}/parse/mineru/` 中的 `content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/ / full.md` 融合成后续三路并行所需的 canonical 原始对象。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；canonical parse 层继续使用 `source_refs` 表达原始来源集合，下游 `fused_chunks_chunk_fusion / reviewed_evidences_review_application / final_evidences_semantic_deduplication` 层再统一转成 `provenance_refs`。

## 执行者

- 类型：纯代码
- 并发：paper 级并行
- 不建议 page 内过度并发，因为本模块主要是多源对齐、顺序建立与 provenance 绑定

## 上游依赖

- 被数据库索引的正式 parse 大对象资产根目录：`paper-assets/{paper_id}/parse/mineru/`
- bundle 内文件：`content_list_v2.json`、`*_content_list.json`、`layout.json`、`*_model.json`、`full.md`
- bundle 内图像目录：`images/`
- paper 级元信息：`paper_id`, `run_id`, `source_basis`

## 输入对象

```text
InputPaperBundle
  { run_id, paper_id, bundle_root,
    content_list_v2_path, flat_content_list_paths[],
    layout_path, model_paths[],
    full_md_path, images_path,
    source_basis }
```

## 核心任务

1. 通过正式对象定位 `paper-assets/{paper_id}/parse/mineru/`
2. 读取 `content_list_v2.json / *_content_list.json / layout.json / *_model.json / full.md / images/`
3. 统一页号、bbox 与对象顺序，建立稳定 reading order
4. 融合正文、标题、列表、脚注、旁注与 ref_text，形成 `canonical_text_nodes_physical_splitting[]`
5. 融合 table body / caption / footnote / image_source，形成 `canonical_table_bundles_physical_splitting[]`
6. 融合 image body / caption / footnote / image_path，形成 `canonical_image_bundles_physical_splitting[]`
7. 建立统一 `block_index_physical_splitting`，记录 canonical 对象顺序、位置、所属 paper 与多源 provenance

- `PhysicalSplitting` 只读取上游正式 `source_basis` 作为 abstract/full-text 事实来源，不再单独引入 `is_abstract_only` 之类局部字段名。

## 输出对象

### canonical_text_nodes_physical_splitting[]

```text
{ canonical_text_node_id, run_id, paper_id,
  page_index, node_order, node_type,
  raw_text, bbox_norm,
  line_spans: [],
  source_refs: [],
  linked_table_bundle_ids: [],
  linked_image_bundle_ids: [] }
```

### canonical_table_bundles_physical_splitting[]

```text
{ canonical_table_bundle_id, run_id, paper_id,
  page_index, table_order,
  raw_html, caption_text, footnote_text,
  image_path, bbox_norm,
  source_refs: [],
  linkage_status }
```

### canonical_image_bundles_physical_splitting[]

```text
{ canonical_image_bundle_id, run_id, paper_id,
  page_index, image_order,
  image_path, caption_text, footnote_text,
  bbox_norm,
  nearby_text_refs: [],
  source_refs: [],
  linkage_status }
```

### block_index_physical_splitting[]

```text
{ index_id, run_id, paper_id, object_type, object_id,
  physical_order, page_index,
  bbox_norm, source_refs }
```

## 数据流

```text
paper-assets/{paper_id}/parse/mineru/
  -> content_list_v2.json + *_content_list.json + layout.json + *_model.json + full.md + images/
  -> canonical_text_nodes_physical_splitting[]
  -> canonical_table_bundles_physical_splitting[]
  -> canonical_image_bundles_physical_splitting[]
  -> block_index_physical_splitting[]
```

`TextCleaning / ImageUnderstanding / TableStructuring` 都从 `PhysicalSplitting` 读各自需要的 canonical 原始对象，不再回读原始 parse 文件系统。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `canonical_text_nodes_physical_splitting`
- `canonical_table_bundles_physical_splitting`
- `canonical_image_bundles_physical_splitting`
- `block_index_physical_splitting`

### 写入顺序
1. `canonical_text_nodes_physical_splitting`
2. `canonical_table_bundles_physical_splitting`
3. `canonical_image_bundles_physical_splitting`
4. `block_index_physical_splitting`

### 关键列建议
- `canonical_text_nodes_physical_splitting(canonical_text_node_id, run_id, paper_id, page_index, node_order, node_type, raw_text)`
- `canonical_table_bundles_physical_splitting(canonical_table_bundle_id, run_id, paper_id, page_index, table_order, raw_html)`
- `canonical_image_bundles_physical_splitting(canonical_image_bundle_id, run_id, paper_id, page_index, image_order, image_path)`
- `block_index_physical_splitting(run_id, paper_id, object_type, object_id, physical_order)`

## 幂等设计

### 稳定 ID
- `canonical_text_node_id = hash(run_id, paper_id, page_index, node_order, node_type)`
- `canonical_table_bundle_id = hash(run_id, paper_id, page_index, table_order)`
- `canonical_image_bundle_id = hash(run_id, paper_id, page_index, image_order)`

### upsert 策略
- 同一 `run_id + paper_id` 重跑 `PhysicalSplitting` 时，覆盖该 paper 的所有 `canonical_text_nodes_physical_splitting/canonical_table_bundles_physical_splitting/canonical_image_bundles_physical_splitting/block_index_physical_splitting`
- 不允许 append 新一轮对象到旧对象后面

## 失败处理与恢复

- `content_list_v2.json`、`layout.json` 或 `*_model.json` 缺失：paper 直接 blocked，记录 authority 不完整原因
- table caption / footnote 配对失败：保留 table body 与失败标志，不得静默吞掉 table
- image 路径缺失：保留 canonical image stub 与缺失状态，不得默认为“无图”
- `full.md` 不可读：记录 markdown 缺失状态；canonical 融合仍只依赖结构化 authority，不得把 markdown 可读性当成正式成功条件

## 下游消费者

- `StructuredPreprocess + TextCleaning` → [StructuredPreprocess-text-cleaning.md](./StructuredPreprocess-text-cleaning.md)
- `StructuredPreprocess + ImageUnderstanding` → [StructuredPreprocess-image-understanding.md](./StructuredPreprocess-image-understanding.md)
- `StructuredPreprocess + TableStructuring` → [StructuredPreprocess-table-structuring.md](./StructuredPreprocess-table-structuring.md)
- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)（通过 `block_index_physical_splitting` 与 canonical lineage 对齐顺序）

## 质量要求

- 多源融合必须稳定可重放
- 不能在这一层丢失原始 table/image/caption/footnote/ref_text 引用
- 必须保留足够的 page / bbox / source_refs 以供后续回链
- 不允许改成“先读 full.md，再靠 markdown 猜表图位置”；若结构化 authority 不足，应直接阻断

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `canonical_text_nodes_physical_splitting` 以 `(run_id, paper_id, page_index, node_order, node_type)` 保证 canonical 文本节点唯一。
- `canonical_table_bundles_physical_splitting` 以 `(run_id, paper_id, page_index, table_order)` 保证表格 bundle 唯一。
- `canonical_image_bundles_physical_splitting` 以 `(run_id, paper_id, page_index, image_order)` 保证图像 bundle 唯一。
- `block_index_physical_splitting` 以 `(run_id, paper_id, object_type, object_id)` 防止同一引用重复登记。

## 恢复语义细化

- 若 `PhysicalSplitting` 重跑单 paper，应先清理或覆盖该 paper 的 `canonical_text_nodes_physical_splitting/canonical_table_bundles_physical_splitting/canonical_image_bundles_physical_splitting/block_index_physical_splitting`，再允许 `TextCleaning / ImageUnderstanding / TableStructuring` 重跑。
- `PhysicalSplitting` 是 `TextCleaning / ImageUnderstanding / TableStructuring / ChunkFusion / CrossSourceValidation` 的硬上游；其 canonical 对象顺序或 provenance 变动必须使后续对象全部失效。
