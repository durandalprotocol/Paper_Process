---
id: PaperIntake
label: 论文入口准备
order: 100
parent_id: architecture_root
stage_type: stage
main_semantic: PaperIntake
sub_semantic: Index
outputs:
  - papers_paper_retrieval
  - run_paper_links_paper_retrieval
  - paper_contents_content_acquisition
---

# PaperIntake：论文入口准备

`PaperIntake` 负责把用户问题转成正式论文集合，并把论文元信息与内容状态沉淀为后续阶段可以稳定消费的上游资产层。

## 本阶段包含的文档

- `PaperIntake + PaperRetrieval` → [PaperIntake-paper-retrieval.md](./PaperIntake-paper-retrieval.md)
- `PaperIntake + ContentAcquisition` → [PaperIntake-content-acquisition.md](./PaperIntake-content-acquisition.md)

## 阶段职责

- 生成正式检索 query 与候选集
- 建立稳定 `paper_id` 与 `canonical_key`
- 在 `papers_paper_retrieval / run_paper_links_paper_retrieval / paper_contents_content_acquisition` 中沉淀正式入口资产
- 把每篇论文明确区分为 `full_text_ready`、`abstract_only_ready` 或失败态

## 阶段输入

- `RetrievalRequest`
- PubMed / PMC provider

## 阶段输出

- `papers_paper_retrieval`
- `run_paper_links_paper_retrieval`
- `paper_contents_content_acquisition`

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；共享字段主名、`active/current` 语义与 `degraded` 约束统一以 [共享语义契约](../shared-semantics.md) 为准；本阶段重点对象为 `papers_paper_retrieval`、`run_paper_links_paper_retrieval`、`paper_contents_content_acquisition`。

## 正式传递原则

- 数据库是唯一正式转递源。
- `runs/` 中的 `source.json` 只用于调试，不作为后续阶段正式输入。
- `PaperParse` 只能通过 `paper_contents_content_acquisition` 与相关正式对象读取上游内容状态。

## 放行条件

- 每篇进入后续链条的论文都有稳定 `paper_id`
- `run_paper_links_paper_retrieval` 已明确 `source_basis` 和 `content_status`
- `paper_contents_content_acquisition` 与资产文件实际状态一致

## authority 来源

- `../index.md`
- `../../old/Server/Medical/backtend/backend/application/services/retrieval_service.py`
- `../../old/Server/Medical/backtend/backend/application/services/content_service.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/db/models.py`
