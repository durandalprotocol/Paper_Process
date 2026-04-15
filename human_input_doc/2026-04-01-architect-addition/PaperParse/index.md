---
id: PaperParse
label: P2 解析
order: 200
parent_id: architecture_root
stage_type: stage
main_semantic: PaperParse
sub_semantic: Index
outputs:
  - paper_parses_mineru_structured_extraction
  - parse_bundles_mineru_structured_extraction
---

# PaperParse：P2 解析

`PaperParse` 负责把全文内容资产转成由 `paper_parses_mineru_structured_extraction` 与 `parse_bundles_mineru_structured_extraction` 索引的正式 parse 大对象资产层。当前 accepted 主路径是 MinerU，但本阶段的正式输出不是“一个 markdown + 若干附件”，而是一套**可被下游按职责分工消费**的多源 parse 工件集合。

## 本阶段包含的文档

- `PaperParse + MineruStructuredExtraction` → [PaperParse-mineru-structured-extraction.md](./PaperParse-mineru-structured-extraction.md)

## 阶段职责

- 上传 PDF 到 MinerU
- 轮询与下载 `result.zip`
- 提取 `full.md`、`content_list_v2.json`、`*_content_list.json`、`layout.json`、`*_model.json`、`images/`
- 直接落成 `paper-assets/{paper_id}/parse/mineru/`
- 写入 `paper_parses_mineru_structured_extraction / parse_bundles_mineru_structured_extraction`

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [共享语义契约](../shared-semantics.md) 为准；本阶段重点对象为 `paper_parses_mineru_structured_extraction`、`parse_bundles_mineru_structured_extraction`。

## 正式传递原则

- 后续阶段必须先通过 `paper_parses_mineru_structured_extraction` 定位 `paper-assets/{paper_id}/parse/mineru/`，再进入 parse 层。
- runs 里的 parse 副本只用于调试，不承担正式中继。
- 下游必须显式区分各 parse 工件职责：`content_list_v2.json` 提供阅读顺序骨架，`*_content_list.json` 提供扁平对账与补充索引，`layout.json` 提供 block / line / span provenance，`*_model.json` 提供表图 caption / footnote / ref_text 补丁，`full.md` 仅提供渲染与回查辅助。
- 被数据库索引的 structured artifacts 与 markdown 拥有同等资产地位，但 markdown 不再允许成为唯一主消费面。

## 放行条件

- `parse_provider / parse_task_id / parse_batch_id` 已写明
- `paper-assets/{paper_id}/parse/mineru/` 已可定位正式 bundle
- `parse_markdown_ready` 与 `parse_structured_ready` 状态真实可靠
- `parse_bundles_mineru_structured_extraction` 已能索引 `full.md / content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/`

## authority 来源

- `../index.md`
- `../../old/Server/Medical/backtend/backend/application/services/parsing_service.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/clients/mineru_client.py`
- `../../OCR.txt`
