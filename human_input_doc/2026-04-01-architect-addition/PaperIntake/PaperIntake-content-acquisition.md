---
id: PaperIntake_content_acquisition
label: 全文获取与内容落库
order: 102
parent_id: PaperIntake
stage_type: module
main_semantic: PaperIntake
sub_semantic: ContentAcquisition
inputs:
  - papers_paper_retrieval
  - run_paper_links_paper_retrieval
outputs:
  - paper_contents_content_acquisition
---

# PaperIntake + ContentAcquisition

## 模块定位

`ContentAcquisition` 负责把 canonical paper 变成可解析内容资产。它的职责不是做解析，而是确定每篇论文到底属于：

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；入口资产状态统一围绕 `paper_id` 与正式内容来源字段组织。

- `full_text_ready`
- `abstract_only_ready`
- `missing_pdf`
- `content_fetch_failed`

引用关系统一写成语义名 + md 链接：
- 上游模块：`PaperIntake + PaperRetrieval` → [PaperIntake-paper-retrieval.md](./PaperIntake-paper-retrieval.md)
- 下游模块：`PaperParse + MineruStructuredExtraction` → [../PaperParse/PaperParse-mineru-structured-extraction.md](../PaperParse/PaperParse-mineru-structured-extraction.md)

## 执行者 / 并发

- 类型：纯代码 + PMC / OA 内容 provider
- 并发：paper 级并行
- 对外依赖：PMC mapping、PDF 下载、资产文件系统

## 上游依赖

- `papers_paper_retrieval`
- `run_paper_links_paper_retrieval`
- PMC / OA provider 连通性

## 输入对象

```text
InputPaperSelection
  { run_id, paper_id, pmid, pmcid, doi, title, abstract }
```

## 核心任务

1. 基于 `pmid` 或现有 `pmcid` 调用 PMC 映射接口
2. 若可获取全文，则下载 PDF 并写入资产层
3. 若无法获取全文，则保留 `abstract_only` 路径
4. 统一写入 `paper_contents_content_acquisition`
5. 回写 `run_paper_links_paper_retrieval.source_basis` 与 `content_status`
6. 在调试层导出 `runs/{run_id}/papers/{paper_id}/source.json`，但该副本不作为正式中继

## 输出对象

### paper_contents_content_acquisition[]

```text
{ paper_id, source_basis, abstract_text, oa_url,
  pdf_object_key, xml_object_key, fetch_status,
  provider, provider_payload_ref }
```

## 数据流

```text
papers_paper_retrieval + run_paper_links_paper_retrieval
  -> pmc mapping
  -> pdf fetch or abstract_only path
  -> paper_contents_content_acquisition
  -> run_paper_links_paper_retrieval.source_basis/content_status update
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `paper_contents_content_acquisition`
- `run_paper_links_paper_retrieval`（状态回写）


## 幂等设计

- 逻辑唯一键：`paper_id`
- 同一篇 paper 若已存在 `full_text_ready` 内容，不得被更差的 `abstract_only` 静默覆盖
- 若本轮重新成功下载 PDF，可把 `abstract_only_ready` 升级为 `full_text_ready`
- `run_paper_links_paper_retrieval` 中 `(run_id, paper_id)` 记录必须同步回写 `source_basis/content_status`
- `source_basis` 是后续 `paper_primary_evidence_mode` 判断的正式上游事实源，不得由下游阶段绕过或自行重命名为新的 abstract/full-text 主字段

## 失败处理与恢复

- PMC mapping 失败：保留 `abstract_only_ready`，并显式写入 `status_reason`
- PDF 下载失败：不得标为 `full_text_ready`
- 资产文件写入失败：数据库不能先标成功再补写文件
- 已有 `pdf_object_key` 但文件实际缺失：标记 `content_artifact_missing` 并要求重新抓取

## 下游消费者

- `PluginPreprocess + AssetNormalization` → [../PluginPreprocess/PluginPreprocess-asset-normalization.md](../PluginPreprocess/PluginPreprocess-asset-normalization.md)
- `PaperParse + MineruStructuredExtraction` → [../PaperParse/PaperParse-mineru-structured-extraction.md](../PaperParse/PaperParse-mineru-structured-extraction.md)
- `StructuredPreprocess + PhysicalSplitting` → [../StructuredPreprocess/StructuredPreprocess-physical-splitting.md](../StructuredPreprocess/StructuredPreprocess-physical-splitting.md)
  - 仅在已经存在 parse 资产时才间接消费本模块输出

## 质量要求

本模块产物必须满足以下最低质量底线：

- 每篇 paper 必须明确属于 `full_text` 或 `abstract_only`，不得状态模糊
- 全文路径必须真实可读，不能只在 DB 里挂一个无效路径
- `abstract_only` 路径必须可解释，不能把 provider 异常伪装成“论文本来就只有摘要”

## failure_conditions

- `paper_contents_content_acquisition` 缺失但 run 已继续进入解析阶段
- `source_basis=full_text` 但 `pdf_object_key` 不存在或不可读
- `abstract_only` 与 `full_text` 状态在 DB 与 runs 副本中不一致

## authority 来源

- `../index.md`
- `./index.md`
- `../../old/Server/Medical/backtend/backend/application/services/content_service.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/db/models.py`

