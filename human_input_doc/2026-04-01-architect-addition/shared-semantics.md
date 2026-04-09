---
id: shared_semantics
label: 共享语义契约
order: 14
parent_id: architecture_root
stage_type: control
main_semantic: SharedSemantics
sub_semantic: UnifiedFieldContract
outputs:
  - unified_shared_semantics_contract
---

# 共享语义契约

本文档是跨阶段共享语义、共享字段主名与共享状态解释的唯一正式口径。它不替代《对象周期表》或《PSQL-Schema-Registry》，而是负责统一这些文档共同引用的字段语义，避免同一业务含义在不同阶段被反复改名。

## 文档裁决顺序

1. [index.md](./index.md) 负责全局架构、阶段顺序与正式传递边界。
2. 本文档负责共享字段主名、共享状态语义与跨阶段通用契约。
3. [object-lifecycle-table.md](./object-lifecycle-table.md) 负责对象主名、正式/中间/辅助属性与生命周期。
4. [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md) 负责唯一正式 schema。
5. [acceptance-standards.md](./acceptance-standards.md) 负责结果验收能力下限。
6. 各阶段 `index.md` 与模块文档全部视为派生说明，不得再单独定义与本文冲突的共享字段主名。

## 命名总规则

- 同一业务语义在全文中只保留一个共享字段主名。
- 旧名、别名、模块内临时名只允许在迁移说明里出现，不得继续作为正式字段并列使用。
- 模块文档中的输出对象若为示意，必须与本文字段主名一致；具体表字段、类型与约束仍以 [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md) 为准。
- 共享字段主名优先按“业务可读 + 跨阶段稳定”命名，而不是按某一模块局部实现习惯命名。

## 当前正式集合语义

- 文中提到 `active`、`current`、`当前正式集合` 时，统一指**同一 run 当前生效的正式结果集合**。
- 当前体系默认采用“同一 run 全量覆盖”语义；正式结果表不额外依赖 `is_active` 才能表达当前集合。
- 历史版本、审计记录、去重 lineage、恢复线索应落到附属表、日志表或 lineage 字段中，不与当前正式结果并列混放。

## 降级语义

- `degraded` 不是常规路径，只能用于外部输入缺失、无法回链、上游正式对象不完整或其他不可恢复异常。
- 只要存在 `degraded=true`，必须同时保留明确 `degradation_reason`。
- 正常业务路径应优先补强正式对象与正式字段，不允许把 degraded 当成默认兜底设计。
- `quality_flags` 用于表达局部风险或可审计警告；只有当风险已经影响当前正式结果完整性时，才升级为 `degraded`。

## 共享字段主名

| 语义域 | 正式主名 | 不再并列使用的旧名 / 局部名 | 说明 |
|---|---|---|---|
| 运行标识 | `run_id` | - | 全链路统一运行标识 |
| 论文标识 | `paper_id` | - | 全链路统一论文主键 |
| chunk 来源 | `chunk_id` | `source_chunk_id` | 统一表示来源 chunk 主键 |
| 文本内容 | `content` | `evidence_text` | 统一表示文本型正文/证据内容 |
| 精确引用 | `exact_quote` | - | 统一表示原文精确引句 |
| parse 原始来源集合 | `source_refs` | `source_ref`（泛指单个来源时） | 仅用于 canonical parse / physical splitting 层的原始来源集合 |
| provenance | `provenance_refs` | - | 用于 chunk、review、final evidence 等下游正式对象的回链引用集合 |
| location | `location` | - | 统一表示正文/表格/图片中的位置描述 |
| 实体 mention 主键 | `mention_id` | `entity_id` | 宽召回实体候选主键 |
| 审核召回主键 | `review_recall_id` | `id`（在 review recall 表中） | review 输入召回对象主键 |
| 审核结果主键 | `review_id` | `review_result_id` | 审核结论主键 |
| 审核结论 | `verdict` | `decision` | 审核放行/拒绝/修订结论 |
| 审核说明主键 | `note_id` | `review_note_id` | review note 主键 |
| claim 文本 | `claim_text` | `reviewed_claim_text`, `final_claim_text`, `normalized_claim_text`（作为独立正式字段时） | 统一 claim 正文主名；对象前缀由表语义决定 |
| 证据来源主键 | `original_evidence_id` | `source_evidence_id` | review/final 链路统一引用上游 evidence |
| 关系对左值 | `claim_a_id` | `final_claim_a` | 跨论文关系/去重候选统一左侧 claim |
| 关系对右值 | `claim_b_id` | `final_claim_b` | 跨论文关系/去重候选统一右侧 claim |
| 关系标签 | `relation` | `relation_type` | 跨论文关系与去重关系统一标签主名 |
| 节点引用对象 | `ref_id` | `source_object_id` | 图节点所指向的上游对象主键 |
| 边起点 | `source_id` | `src_node_id` | 图边起点节点 |
| 边终点 | `target_id` | `dst_node_id` | 图边终点节点 |

## 共享结构约束

- claim / evidence / relation / report 这类跨阶段核心对象，只要进入正式表，就必须保留稳定主键与可回链字段主名。
- canonical parse / physical splitting 层允许继续使用 `source_refs` 表达原始 parse 来源；一旦进入 chunk、review、final evidence 等下游正式消费层，应统一转成 `provenance_refs`。
- 最终 evidence 层必须能表达 `source_type / source_id / location / exact_quote / provenance_refs` 之一组可复审回链信息，而不能只保留摘要内容。
- report 主对象只保留最终正式报告所需的稳定字段；排序、段落引用、局部 section 引用优先下沉到 section 层或 refs 字段。

## authority 来源

- `./index.md`
- `./object-lifecycle-table.md`
- `./PSQL-Schema-Registry.md`
- `./acceptance-standards.md`
