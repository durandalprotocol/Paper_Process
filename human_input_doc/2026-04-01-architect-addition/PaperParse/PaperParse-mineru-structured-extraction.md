---
id: PaperParse_mineru_structured_extraction
label: MinerU 结构化解析
order: 201
parent_id: PaperParse
stage_type: module
main_semantic: PaperParse
sub_semantic: MineruStructuredExtraction
inputs:
  - paper_contents_content_acquisition
  - plugin_prepared_assets_asset_normalization
outputs:
  - paper_parses_mineru_structured_extraction
  - parse_bundles_mineru_structured_extraction
---

# PaperParse + MineruStructuredExtraction

## 模块定位

`MineruStructuredExtraction` 是正式解析入口。它的职责不是简单下载一个 `full.md`，而是把 MinerU 的多源 parse 工件直接落成 `paper-assets/{paper_id}/parse/mineru/` 目录，并登记成由 `paper_parses_mineru_structured_extraction` 与 `parse_bundles_mineru_structured_extraction` 索引、可被后续阶段按职责分工消费的正式 parse 大对象资产层。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；被数据库索引的 parse 大对象资产中的原始来源字段与后续阶段的回链字段必须沿控制文档统一口径衔接。

引用关系统一写成语义名 + md 链接：
- 上游模块：`PluginPreprocess + AssetNormalization` → [../PluginPreprocess/PluginPreprocess-asset-normalization.md](../PluginPreprocess/PluginPreprocess-asset-normalization.md)
- 下游模块：`StructuredPreprocess + PhysicalSplitting` → [../StructuredPreprocess/StructuredPreprocess-physical-splitting.md](../StructuredPreprocess/StructuredPreprocess-physical-splitting.md)

## 执行者 / 并发

- 类型：纯代码 + 外部 MinerU API
- 并发：paper 级并行，单 paper 内遵循 `create_batch -> upload -> poll -> download -> extract` 顺序
- accepted parser：MinerU precise upload 路径

## 上游依赖

- `paper_contents_content_acquisition`
- `plugin_prepared_assets_asset_normalization`
- `paper_parses_mineru_structured_extraction`（若已有 reuse candidate）
- MinerU API token / base_url / poll config

## 输入对象

```text
ParseInputBundle
  { run_id, paper_id, pdf_path, reuse_candidate, input_manifest }
```

## 核心任务

1. 校验本 paper 是否具备 `full_text_ready` 与真实 PDF
2. 若已有完整 parse manifest，则判断是否可复用
3. 创建 MinerU upload batch
4. 上传 PDF
5. 轮询批次结果
6. 下载 `result.zip`
7. 解压并整理到 `paper-assets/{paper_id}/parse/mineru/`
8. 校验并索引 `full.md / content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/`
9. 写入 `paper_parses_mineru_structured_extraction / parse_bundles_mineru_structured_extraction`
10. 回写 `run_paper_links_paper_retrieval.parse_status`
11. 导出 runs 调试副本，但不让 runs 成为正式输入

## 输出对象

### paper_parses_mineru_structured_extraction

```text
{ parse_provider, parse_task_id, parse_batch_id,
  parse_markdown_ready, parse_structured_ready,
  bundle_root, result_zip_path, workspace_path, files[],
  structured_files: {
    markdown,
    content_list_v2,
    flat_content_lists: [],
    layout,
    model_jsons: [],
    images_dir
  } }
```

### parse_bundles_mineru_structured_extraction

```text
{ bundle_root,
  files: [full.md, content_list_v2.json, *_content_list.json, layout.json, *_model.json, images/*, result.zip],
  structured_files: {
    markdown,
    content_list_v2,
    flat_content_lists: [],
    layout,
    model_jsons: [],
    images_dir
  },
  image_count,
  table_object_count,
  block_object_count }
```

## 数据流

```text
pdf asset
  -> MinerU create batch
  -> upload
  -> poll result
  -> download result.zip
  -> normalize to paper-assets/{paper_id}/parse/mineru/
  -> index `paper_parses_mineru_structured_extraction` / `parse_bundles_mineru_structured_extraction`
  -> paper_parses_mineru_structured_extraction / parse_bundles_mineru_structured_extraction
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `paper_parses_mineru_structured_extraction`
- `parse_bundles_mineru_structured_extraction`
- `run_paper_links_paper_retrieval`（`parse_status` 回写）


## 幂等设计

- `paper_parses_mineru_structured_extraction` 逻辑唯一键：`paper_id`
- 同一 paper 重跑 parse 时覆盖 `parse_task_id / parse_batch_id / manifest / ready flags`
- 同一批次重复轮询只更新状态，不重复生成新 paper_parse 记录
- reuse path 必须基于 manifest 完整性校验，而不是仅检查目录存在
- 完整性校验必须覆盖 `content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/`，而不是只检查 markdown 与少数 json

## 失败处理与恢复

- 无 PDF：`parse_status=not_applicable` 或 `missing_pdf`
- API token 缺失：`parse_status=skipped_missing_token`
- batch 无 upload_url 或 batch_id：`invalid_batch`
- full_zip_url 缺失：`failed`
- 结构化文件部分缺失：允许 `parse_markdown_ready=true` 且 `parse_structured_ready=false`，但不得标记为完整 parse
- `full.md` 缺失：允许 `parse_markdown_ready=false` 且 `parse_structured_ready=true`；只能记录 markdown 资产缺失，不得把它直接等同于结构化 authority 失败
- `*_content_list.json` 或 `*_model.json` 缺失：不得放行为可进入多源融合的完整 authority

## 下游消费者

- `StructuredPreprocess + PhysicalSplitting` → [../StructuredPreprocess/StructuredPreprocess-physical-splitting.md](../StructuredPreprocess/StructuredPreprocess-physical-splitting.md)
- 其他 `StructuredPreprocess` 模块均通过 `PhysicalSplitting` 产出的 canonical 对象间接消费本模块输出

## 质量要求

本模块产物必须满足以下最低质量底线：

- 不能只保留 `full.md` 就宣称 parse 已完整完成
- `full.md` 属于正式 bundle 资产，但不是 `parse_structured_ready=true` 的必要条件；结构化成功与 markdown 可读性必须分开表达
- `content_list_v2.json`、`*_content_list.json`、`layout.json`、`*_model.json`、`images/` 必须被显式登记进 manifest
- parse ready 标志必须真实反映结构化产物可用性
- 后续阶段必须能通过 `paper_parses_mineru_structured_extraction` / `parse_bundles_mineru_structured_extraction` 找到被数据库索引的 parse 大对象资产，而不是靠人工猜目录
- `structured_files` 必须足以让下游区分阅读顺序骨架、扁平对账层、layout provenance、model 补丁和图片资产

## failure_conditions

- `paper_parses_mineru_structured_extraction` 已写成功，但 bundle 文件集不完整
- structured 文件缺失却仍然放行为完整 parse
- downstream 只能从 runs 副本找到文件，无法从正式 parse manifest 找到
- downstream 能定位 `full.md`，却无法定位 `*_content_list.json` 或 `*_model.json`

## authority 来源

- `../index.md`
- `./index.md`
- `../../old/Server/Medical/backtend/backend/application/services/parsing_service.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/clients/mineru_client.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/db/models.py`
- `../../OCR.txt`
