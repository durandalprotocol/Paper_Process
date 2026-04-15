---
id: PluginPreprocess_asset_normalization
label: 解析前资产标准化
order: 151
parent_id: PluginPreprocess
stage_type: module
main_semantic: PluginPreprocess
sub_semantic: AssetNormalization
inputs:
  - papers_paper_retrieval
  - paper_contents_content_acquisition
  - paper_parses_mineru_structured_extraction
outputs:
  - plugin_prepared_assets_asset_normalization
  - plugin_preprocess_jobs_asset_normalization
  - parse_input_manifests_asset_normalization
---

# PluginPreprocess + AssetNormalization

## 模块定位

`AssetNormalization` 负责把解析前的输入面标准化。它不是正式 parser，但它决定 parser 吃到的是不是一套稳定、可复用、可重放的输入资产。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；`issue_flags` 只表示预处理阶段局部风险，不得替代后续正式结果层的失败或阻断状态。

引用关系统一写成语义名 + md 链接：
- 上游模块：`PaperIntake + ContentAcquisition` → [../PaperIntake/PaperIntake-content-acquisition.md](../PaperIntake/PaperIntake-content-acquisition.md)
- 下游模块：`PaperParse + MineruStructuredExtraction` → [../PaperParse/PaperParse-mineru-structured-extraction.md](../PaperParse/PaperParse-mineru-structured-extraction.md)

## 执行者 / 并发

- 类型：纯代码 + 插件调用壳层
- 并发：paper 级并行
- 插件粒度：单 paper 内顺序执行，避免多个插件并发修改同一资产目录

## 上游依赖

- `papers_paper_retrieval`
- `paper_contents_content_acquisition`
- `paper_parses_mineru_structured_extraction`（若已有历史 parse 产物）
- 文件系统中的 PDF、旧 parse 大对象资产、调试副本

## 核心任务

1. 校验 `paper_contents_content_acquisition.pdf_object_key` 是否真实存在
2. 若已存在 `paper_parses_mineru_structured_extraction`，校验其 bundle 完整性
3. 对 PDF 做插件化预处理入口：路径归一、文件名稳定化、必要的预修复
4. 生成统一的 parser input manifest
5. 显式判断：直接复用 parse / 需要重跑 parse / 输入不合格阻断

## 输出对象

### plugin_prepared_assets_asset_normalization[]

```text
  { paper_id, input_manifest_id, pdf_ready, parse_reuse_candidate,
    normalized_pdf_path, normalized_asset_root, preprocess_flags[],
    issue_flags[], reuse_decision, notes }
```

### plugin_preprocess_jobs_asset_normalization[]

```text
{ preprocess_job_id, run_id, paper_id,
  inspection_status,
  reuse_decision,
  issue_flags: [],
  notes,
  completed_at }
```

### parse_input_manifests_asset_normalization[]

```text
{ input_manifest_id, run_id, paper_id,
  normalized_pdf_path,
  normalized_asset_root,
  parse_reuse_candidate,
  manifest_payload }
```

## 数据流

```text
paper_contents_content_acquisition + paper_parses_mineru_structured_extraction + filesystem assets
  -> asset inspection
  -> plugin normalization / repair
  -> preprocess decision
  -> plugin_prepared_assets_asset_normalization
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `plugin_prepared_assets_asset_normalization`
- `plugin_preprocess_jobs_asset_normalization`
- `parse_input_manifests_asset_normalization`


## 幂等设计

- 唯一键：`(run_id, paper_id)`
- 同一 paper 的插件预处理重跑必须覆盖既有 decision 与 flags
- 仅允许在插件实际生成新稳定资产时更新 `normalized_*` 路径
- 不能因为 runs 调试副本存在，就跳过正式 DB 回写

## 失败处理与恢复

- PDF 路径缺失：标记 `pdf_missing` 并阻断 parse
- 历史 parse manifest 存在但 bundle 缺件：标记 `parse_bundle_incomplete`，要求重跑 parse
- 插件变换步骤失败：标记 `plugin_transform_failed` 并阻断 parse；不得把未完成变换的资产记录为 ready

## 下游消费者

- `PaperParse + MineruStructuredExtraction` → [../PaperParse/PaperParse-mineru-structured-extraction.md](../PaperParse/PaperParse-mineru-structured-extraction.md)

## 质量要求

本模块产物必须满足以下最低质量底线：

- 不能把坏输入偷偷放给 parser
- 不能把本地临时修复当成正式可复用资产却不落库
- 对 parse reuse 的判断必须基于真实 bundle 完整性，而不是基于“目录看起来存在”

## failure_conditions

- `parse_reuse_candidate=true` 但被数据库索引的 parse 大对象资产实际不完整
- `pdf_ready=true` 但文件不可读或路径已失效
- 插件改写了资产却没有把结果写回正式 manifest

## authority 来源

- `../index.md`
- `./index.md`
- `../../old/Server/Medical/backtend/backend/application/services/parsing_service.py`
- `../../old/Server/Medical/backtend/backend/application/services/content_service.py`

