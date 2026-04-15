---
id: StructuredPreprocess_table_structuring
label: 表格结构化
order: 302
branch: c
execution_slot: 302c
parent_id: StructuredPreprocess
stage_type: module
main_semantic: StructuredPreprocess
sub_semantic: TableStructuring
---

# StructuredPreprocess + TableStructuring

## 模块定位

`TableStructuring` 负责把 canonical 表格 bundle 转成**结构化表格 + 可检索文本摘要**。表格不是附属信息，而是后续 evidence 检索的重要来源，因此必须显式建模与落库。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；表格结构化层的下游回链字段最终应通过 `provenance_refs` 暴露。

## 模型 / 并发

- 模型：L1
- L1 默认并发：128
- 并发：全部 `canonical_table_bundles_physical_splitting` 可 table 级并行
- 依赖：`StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)

## 输入对象

- `canonical_table_bundles_physical_splitting[]`
- 关联 `canonical_text_nodes_physical_splitting`（仅用于表题、footnote 与 nearby ref 校验，不承担主配对职责）

## 核心任务

1. 解析表头与行列结构
2. 消费 canonical caption / footnote / image_source，不再重新猜测配对关系
3. 标准化单元格内容
4. 抽取关键数值与比较关系
5. 生成 `text_summary` 作为后续语义检索入口
6. 标记表格质量问题（跨页残缺、列错位、空单元格异常等）

## 输出对象

### clean_tables_table_structuring[]

```text
{ canonical_table_bundle_id, table_id, run_id, paper_id,
  caption,
  headers: [],
  rows: [[]],
  text_summary,
  quality_flags: [] }
```

## 数据流

```text
canonical_table_bundles_physical_splitting[]
  -> structure parsing
  -> numeric normalization
  -> text_summary generation
  -> clean_tables_table_structuring[]
```

`clean_tables_table_structuring[]` 一方面会被 `ChunkFusion` 转为 table chunks，另一方面会在 FinalClaimExtract evidence 检索中直接参与召回。

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `clean_tables_table_structuring`

### 建议字段
- `table_id`
- `run_id`
- `paper_id`
- `canonical_table_bundle_id`
- `caption`
- `headers JSONB`
- `rows JSONB`
- `text_summary`
- `quality_flags JSONB`

## 幂等设计

- 唯一键建议：`(run_id, canonical_table_bundle_id)` 或 `(run_id, paper_id, page_index, table_order)`
- 表格重跑覆盖旧解析结果
- `text_summary` 必须与当前结构化表内容保持同步，不允许只更新一半

## 失败处理与恢复

- 表格结构无法完全解析：允许保留 partial rows，但必须打 `table_parse_partial`
- caption / footnote 缺失：允许空字段，但不得影响 table_id 与 canonical lineage 关系
- 若表格完全损坏，需保留原始 bundle 与失败状态，不得静默删除

## 下游消费者

- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)
- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)
- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](../FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md)

## 质量要求

- 表格必须转成既可结构化访问又可文本检索的双重形态
- 关键数字不能在 `text_summary` 中被大面积丢失
- 解析失败必须显式可见，不能伪装为“该论文没有表格”
- 不得在本层重新发明 caption / footnote 配对逻辑；canonical bundle 必须被视为唯一原始真源

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `clean_tables_table_structuring` 以 `(run_id, canonical_table_bundle_id)` 唯一。
- 表格结构、摘要、关键数据点三者必须同步覆盖，不能只更新其中一部分。
- `table_vectors` 与当前 `clean_table_id` 一一对应。

## 恢复语义细化

- 若表格解析器升级，应对 paper 级 `clean_tables_table_structuring` 全量重算。
- `text_rendering` 或 `summary` 变化必须使 `fused_chunks_chunk_fusion`、`raw_claims_wide_recall` 与 `cluster_recalls_embedding_cluster_recall` 的表格召回路径失效重建。
