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

`TableStructuring` 负责把原始表格对象转成**结构化表格 + 可检索文本摘要**。表格不是附属信息，而是后续 evidence 检索的重要来源，因此必须显式建模与落库。

## 模型 / 并发

- 模型：L1
- 并发：全部 `RawTables` 可 table 级并行
- 依赖：`StructuredPreprocess + PhysicalSplitting` → [StructuredPreprocess-physical-splitting.md](./StructuredPreprocess-physical-splitting.md)

## 输入对象

- `RawTables[]`
- 关联 `TextBlocks`（用于表题与上下文）

## 核心任务

1. 解析表头与行列结构
2. 抽取 caption / nearby caption
3. 标准化单元格内容
4. 抽取关键数值与比较关系
5. 生成 `text_summary` 作为后续语义检索入口
6. 标记表格质量问题（跨页残缺、列错位、空单元格异常等）

## 输出对象

### CleanTables[]

```text
{ raw_table_id, table_id, run_id, paper_id,
  caption,
  headers: [],
  rows: [[]],
  source_block_id,
  text_summary,
  quality_flags: [] }
```

## 数据流

```text
RawTables[]
  -> structure parsing
  -> numeric normalization
  -> text_summary generation
  -> CleanTables[]
```

`CleanTables[]` 一方面会被 `ChunkFusion` 转为 table chunks，另一方面会在 FinalClaimExtract evidence 检索中直接参与召回。

## 数据库写入

### 主表
- `clean_tables`

### 建议字段
- `table_id`
- `run_id`
- `paper_id`
- `caption`
- `headers JSONB`
- `rows JSONB`
- `source_block_id`
- `text_summary`
- `quality_flags JSONB`

## 幂等设计

- 唯一键建议：`(run_id, raw_table_id)` 或 `(run_id, paper_id, table_order)`
- 表格重跑覆盖旧解析结果
- `text_summary` 必须与当前结构化表内容保持同步，不允许只更新一半

## 失败处理与恢复

- 表格结构无法完全解析：允许保留 partial rows，但必须打 `table_parse_partial`
- caption 缺失：允许空 caption，但不得影响 table_id 与 source_block_id 关系
- 若表格完全损坏，需保留原始片段与失败状态，不得静默删除

## 下游消费者

- `StructuredPreprocess + ChunkFusion` → [StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess-chunk-fusion.md)
- `StructuredPreprocess + CrossSourceValidation` → [StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess-cross-source-validation.md)
- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)
- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](../FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md)

## 质量要求

- 表格必须转成既可结构化访问又可文本检索的双重形态
- 关键数字不能在 `text_summary` 中被大面积丢失
- 解析失败必须显式可见，不能伪装为“该论文没有表格”

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`

## 数据库细化

### clean_tables
```text
clean_tables
  clean_table_id UUID PK
  run_id UUID FK -> runs
  paper_id UUID FK -> papers
  raw_table_id UUID FK -> raw_tables
  table_type table_type
  caption TEXT
  summary TEXT
  structured_data JSONB
  key_datapoints JSONB
  text_rendering TEXT
  created_at TIMESTAMPTZ
  UNIQUE (run_id, raw_table_id)
```

### table_vectors（下游向量层）
```text
table_vectors
  id UUID PK
  run_id UUID FK
  clean_table_id UUID FK -> clean_tables
  embedding vector(3072)
  UNIQUE (run_id, clean_table_id)
```

## 幂等键细化

- `clean_tables` 以 `(run_id, raw_table_id)` 唯一。
- 表格结构、摘要、关键数据点三者必须同步覆盖，不能只更新其中一部分。
- `table_vectors` 与当前 `clean_table_id` 一一对应。

## 恢复语义细化

- 若表格解析器升级，应对 paper 级 `clean_tables` 全量重算。
- `text_rendering` 或 `summary` 变化必须使 `ChunkFusion` 和 `WideRecall / EmbeddingClusterRecall` 的表格召回路径失效重建。
