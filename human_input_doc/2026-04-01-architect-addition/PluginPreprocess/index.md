---
id: PluginPreprocess
label: 插件预处理
order: 150
parent_id: architecture_root
stage_type: stage
main_semantic: PluginPreprocess
sub_semantic: Index
outputs:
  - plugin_prepared_assets_asset_normalization
  - plugin_preprocess_jobs_asset_normalization
  - parse_input_manifests_asset_normalization
---

# PluginPreprocess：插件预处理

`PluginPreprocess` 是解析前的可扩展前置阶段，用于清点、修正、标准化解析输入资产，并决定哪些论文可以复用已有 parse，哪些必须重新解析。

## 本阶段包含的文档

- `PluginPreprocess + AssetNormalization` → [PluginPreprocess-asset-normalization.md](./PluginPreprocess-asset-normalization.md)

## 阶段职责

- 校验 PDF / 被数据库索引的 parse 大对象资产 / manifest 完整性
- 把解析前输入面统一到稳定形态
- 显式记录 reuse / rerun / blocked 决策
- 防止把文件系统里的脏状态直接推给 parser

## 阶段输入

- `papers_paper_retrieval`
- `paper_contents_content_acquisition`
- `paper_parses_mineru_structured_extraction`
- 文件系统中的 PDF 与历史 parse 大对象资产

## 阶段输出

- `plugin_prepared_assets_asset_normalization`
- `plugin_preprocess_jobs_asset_normalization`
- `parse_input_manifests_asset_normalization`

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [共享语义契约](../shared-semantics.md) 为准；本阶段重点对象为 `plugin_prepared_assets_asset_normalization`、`plugin_preprocess_jobs_asset_normalization`、`parse_input_manifests_asset_normalization`。

## 正式传递原则

- 数据库是唯一正式转递源。
- runs 副本只用于调试与复盘。
- 插件预处理若产生新稳定资产，必须回写正式表或正式 manifest 字段。

## 放行条件

- 待解析资产已完成清点
- reuse / rerun 决策已显式记录
- 不存在 DB 显示 ready、文件却缺失的悬空状态

## authority 来源

- `../index.md`
- `../../old/Server/Medical/backtend/backend/application/services/parsing_service.py`
- `../../old/Server/Medical/backtend/backend/application/services/content_service.py`
