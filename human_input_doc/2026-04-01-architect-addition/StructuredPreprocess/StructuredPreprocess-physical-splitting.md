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

`PhysicalSplitting` 是整个系统的物理入口。它不做语义判断，不调用 LLM，只做**稳定、可回放、可定位**的原始切分，把 `paper-assets/{paper_id}/parse/mineru/` 中的 `full.md + images/` 拆成后续三路并行所需的最低层对象。

## 执行者

- 类型：纯代码
- 并发：paper 级并行
- 不建议 block 级过度并发，因为本模块主要是顺序解析与定位建立

## 上游依赖

- 正式 parse bundle 根目录：`paper-assets/{paper_id}/parse/mineru/`
- bundle 内文件：`full.md`
- bundle 内图像目录：`images/`
- paper 级元信息：`paper_id`, `run_id`, `is_abstract_only`

## 输入对象

```text
InputPaperBundle
  { run_id, paper_id, bundle_root, full_md_path, images_path, is_abstract_only }
```

## 核心任务

1. 通过正式对象定位 `paper-assets/{paper_id}/parse/mineru/`
2. 读取 `full.md` 原文
3. 按物理结构切成 `text_blocks_physical_splitting[]`
4. 抽出原始 HTML/Markdown table 片段，形成 `raw_tables_physical_splitting[]`
5. 抽出 `![](images/...)` 与图像引用位置，形成 `raw_images_physical_splitting[]`
6. 建立统一 `block_index_physical_splitting`，记录原始顺序、位置、所属 paper、原始引用关系

## 输出对象

### text_blocks_physical_splitting[]

```text
{ block_id, run_id, paper_id, block_order, raw_text,
  start_offset, end_offset, raw_heading, raw_section_hint }
```

### raw_tables_physical_splitting[]

```text
{ raw_table_id, run_id, paper_id, table_order,
  raw_html_or_md, nearby_caption_text, source_block_id }
```

### raw_images_physical_splitting[]

```text
{ raw_image_id, run_id, paper_id, image_order,
  image_path, nearby_caption_text, source_block_id }
```

### block_index_physical_splitting[]

```text
{ index_id, run_id, paper_id, object_type, object_id,
  physical_order, source_offset_start, source_offset_end }
```

## 数据流

```text
paper-assets/{paper_id}/parse/mineru/
  -> full.md + images/
  -> text_blocks_physical_splitting[]
  -> raw_tables_physical_splitting[]
  -> raw_images_physical_splitting[]
  -> block_index_physical_splitting[]
```

`TextCleaning / ImageUnderstanding / TableStructuring` 都从 `PhysicalSplitting` 读各自需要的原始对象，不再回读原始文件系统。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `text_blocks_physical_splitting`
- `raw_tables_physical_splitting`
- `raw_images_physical_splitting`
- `block_index_physical_splitting`

### 写入顺序
1. `text_blocks_physical_splitting`
2. `raw_tables_physical_splitting`
3. `raw_images_physical_splitting`
4. `block_index_physical_splitting`

### 关键列建议
- `text_blocks_physical_splitting(block_id, run_id, paper_id, block_order, raw_text)`
- `raw_tables_physical_splitting(raw_table_id, run_id, paper_id, table_order, raw_html_or_md)`
- `raw_images_physical_splitting(raw_image_id, run_id, paper_id, image_order, image_path)`
- `block_index_physical_splitting(run_id, paper_id, object_type, object_id, physical_order)`

## 幂等设计

### 稳定 ID
- `block_id = hash(run_id, paper_id, block_order)`
- `raw_table_id = hash(run_id, paper_id, table_order)`
- `raw_image_id = hash(run_id, paper_id, image_order)`

### upsert 策略
- 同一 `run_id + paper_id` 重跑 `PhysicalSplitting` 时，覆盖该 paper 的所有 `text_blocks_physical_splitting/raw_tables_physical_splitting/raw_images_physical_splitting/block_index_physical_splitting`
- 不允许 append 新一轮对象到旧对象后面

## 失败处理与恢复

- `full.md` 不可读：paper 直接 blocked，记录 run 级失败原因
- table 解析失败：保留原始片段与失败标志，不得静默吞掉 table
- image 路径缺失：保留 raw_image stub 与缺失状态，不得默认为“无图”

## 下游消费者

- `StructuredPreprocess + TextCleaning` → [StructuredPreprocess-text-cleaning.md](./StructuredPreprocess-text-cleaning.md)
- `StructuredPreprocess + ImageUnderstanding` → [StructuredPreprocess-image-understanding.md](./StructuredPreprocess-image-understanding.md)
- `StructuredPreprocess + TableStructuring` → [StructuredPreprocess-table-structuring.md](./StructuredPreprocess-table-structuring.md)
- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)（通过 `block_index_physical_splitting` 对齐物理顺序）

## 质量要求

- 物理切分必须稳定可重放
- 不能在这一层丢失原始 table/image 引用
- 必须保留足够的 source position 以供后续回链

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `text_blocks_physical_splitting` 以 `(run_id, paper_id, block_order)` 保证物理段落唯一。
- `raw_tables_physical_splitting` 以 `(run_id, paper_id, table_order)` 保证表格序号唯一。
- `raw_images_physical_splitting` 以 `(run_id, paper_id, image_order)` 保证图像序号唯一。
- `block_index_physical_splitting` 以 `(run_id, paper_id, object_type, object_id)` 防止同一引用重复登记。

## 恢复语义细化

- 若 `PhysicalSplitting` 重跑单 paper，应先清理或覆盖该 paper 的 `text_blocks_physical_splitting/raw_tables_physical_splitting/raw_images_physical_splitting/block_index_physical_splitting`，再允许 `TextCleaning / ImageUnderstanding / TableStructuring` 重跑。
- `PhysicalSplitting` 是 `TextCleaning / ImageUnderstanding / TableStructuring / ChunkFusion / CrossSourceValidation` 的硬上游；其 block 顺序变动必须使后续对象全部失效。

