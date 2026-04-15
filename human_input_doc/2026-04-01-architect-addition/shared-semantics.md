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
- 一旦引用《对象周期表》中的正式对象，必须直接写正式对象全名；不允许简称，不允许括号别名。

## 当前正式集合语义

- 文中提到 `active`、`current`、`当前正式集合` 时，统一指**同一 run 当前生效的正式结果集合**。
- 当前体系默认采用“同一 run 全量覆盖”语义；正式结果表不额外依赖 `is_active` 才能表达当前集合。
- 历史版本、审计记录、去重 lineage、恢复线索应落到附属表、日志表或 lineage 字段中，不与当前正式结果并列混放。

## 失败与阻断语义

- 正式对象只有两类状态：**成功完成并可正式消费**，或**失败/阻断而不得进入正式主链**。
- 文档中不允许定义任何“失败后仍生成替代成功对象”的语义；模型阶段不存在第二条成功路径。
- `failed / blocked / provider_unavailable / cannot_judge / incomplete` 只用于显式记录失败、缺失或未完成状态，不得伪装成正式成功对象。
- `quality_flags` 只表达局部风险或审计提示，不得把本应失败的对象改写成可继续消费的正式结果。

## 共享字段主名

| 语义域 | 正式主名 | 不再并列使用的旧名 / 局部名 | 说明 |
|---|---|---|---|
| 运行标识 | `run_id` | - | 全链路统一运行标识 |
| 论文标识 | `paper_id` | - | 全链路统一论文主键 |
| chunk 来源 | `chunk_id` | `source_chunk_id` | 统一表示来源 chunk 主键 |
| 文本内容 | `content` | `evidence_text` | 统一表示文本型正文/证据内容 |
| 精确引用 | `exact_quote` | - | 统一表示原文精确引句 |
| parse 原始来源集合 | `source_refs` | `source_ref`（泛指单个来源时） | 仅用于 canonical parse / physical splitting 层的原始来源集合 |
| provenance | `provenance_refs` | - | 用于 chunk、review、`final_evidences_semantic_deduplication` 等下游正式对象的回链引用集合 |
| location | `location` | - | 统一表示正文/表格/图片中的位置描述 |
| 实体 mention 主键 | `mention_id` | `entity_id` | 宽召回实体候选主键 |
| 审核召回主键 | `review_recall_id` | `id`（在 review recall 表中） | review 输入召回对象主键 |
| 审核结果主键 | `review_id` | `review_result_id` | 审核结论主键 |
| 审核结论 | `verdict` | `decision` | 审核放行/拒绝/修订结论 |
| 审核动作 | `transformation_actions` | `revision_actions`, `apply_actions` | 审核后对 claim 做的 rewrite/split/backfill 等动作集合 |
| 审核说明主键 | `note_id` | `review_note_id` | review note 主键 |
| claim 文本 | `claim_text` | `reviewed_claim_text`, `final_claim_text`, `normalized_claim_text`（作为独立正式字段时） | 统一 claim 正文主名；对象前缀由表语义决定 |
| 论文类型 | `paper_genre` | `document_type`, `paper_type` | 统一表示论文语义画像类型，如 protocol / rct_result / meta_analysis |
| claim 语义角色 | `claim_role` | `claim_origin_role`, `claim_kind` | 统一表示 claim 在当前论文中的职责，如 primary_finding / method_design / cited_background |
| claim 来源范围 | `source_scope` | `claim_scope`, `ownership_scope` | 统一表示 claim 属于当前论文、引文论文还是 mixed context |
| claim 家族 | `claim_family_id` | `semantic_group_id` | 统一表示同一主题/同一设计单元下的多粒度 claim 归属 |
| 粒度级别 | `granularity_level` | `scope_level` | 统一表示 overview / atomic / detail / schedule / assumption |
| 证据来源主键 | `original_evidence_id` | `source_evidence_id` | review/final 链路统一引用上游 evidence |
| 关系对左值 | `claim_a_id` | `final_claim_a` | 跨论文关系/去重候选统一左侧 claim |
| 关系对右值 | `claim_b_id` | `final_claim_b` | 跨论文关系/去重候选统一右侧 claim |
| 关系标签 | `relation` | `relation_type` | 跨论文关系与去重关系统一标签主名 |
| 节点引用对象 | `ref_id` | `source_object_id` | 图节点所指向的上游对象主键 |
| 边起点 | `source_id` | `src_node_id` | 图边起点节点 |
| 边终点 | `target_id` | `dst_node_id` | 图边终点节点 |

## 共享结构约束

- claim / evidence / relation / report 这类跨阶段核心对象，只要进入正式表，就必须保留稳定主键与可回链字段主名。
- `final_claims_semantic_deduplication` 只承载当前论文正式放行的 authoritative final 结论记录；背景引文或 guideline context 应进入 `context_claims_reference_context`，不得与 `final_claims_semantic_deduplication` 混放。
- canonical parse / physical splitting 层允许继续使用 `source_refs` 表达原始 parse 来源；一旦进入 chunk、review、`final_evidences_semantic_deduplication` 等下游正式消费层，应统一转成 `provenance_refs`。
- 最终 evidence 层必须能表达 `source_type / source_id / location / exact_quote / provenance_refs` 之一组可复审回链信息，而不能只保留摘要内容。
- report 主对象只保留最终正式报告所需的稳定字段；排序、段落引用、局部 section 引用优先下沉到 section 层或 refs 字段。

## 核心字段语义边界

### `paper_genre`

- `paper_genre` 是**论文级语义画像字段**，描述整篇 paper 当前被当作什么类型文档看待。
- 它约束当前论文允许出现哪些 `claim_role` 进入正式 final 流程，但**不直接替代**单条 claim 的 review 结论。
- 它不是 claim 级标签；同一篇论文内的 claim 不应各自发明不同 `paper_genre`。

### `claim_role`

- `claim_role` 是**claim 在当前论文语境里的职责角色**，回答“这句话在这篇 paper 里扮演什么功能”。
- 它与 `claim_type` 不同：`claim_type` 更偏向结论性质或证据类型，`claim_role` 更偏向论文内职责。
- `claim_role` 至少应能稳定区分：
  - 当前论文正式主张：`primary_finding / method_design / objective / hypothesis / statistical_plan`
  - 非当前论文正式主张：`cited_background / guideline_context / speculative_implication`

### `source_scope`

- `source_scope` 是**当前 claim 的语义归属范围**，回答“这条 claim 说的是当前论文，还是外部研究/混合上下文”。
- 它与 `source_papers` 不同：`source_papers` 记录来源链路，`source_scope` 记录语义归属判断。
- 一条 claim 即使 provenance 回链到了当前 paper 的 chunk，也仍可能因为语义上在转述外部研究而被判定为非 `current_paper`。

### `transformation_actions`

- `transformation_actions` 只记录 review 后对 claim 本体做过的动作，例如 rewrite / split / backfill / metadata normalize。
- 它是**动作日志**，不是裁决字段；不得拿 `transformation_actions` 直接代替 `verdict` 或 `release_status`。
- 若 claim 原样通过 review，可以为空；为空不代表没有审过。

### `claim_family_id` 与 `granularity_level`

- `claim_family_id` 用于组织同一主题、同一设计单元、同一背景簇下的多条 claim。
- `granularity_level` 用于表达同一 claim family 内的粒度差异，例如 overview / atomic / detail / schedule / assumption。
- 二者用于分组、审计、追踪和 report 组织，**不直接承担 dedup 主键职责**。

## 禁止混淆

- `reviewed_claims_review_application` 是 review 后可继续处理的对象层，**不等于** `final_claims_semantic_deduplication`。
- `final_claims_semantic_deduplication` 是当前论文 authoritative final set，必须是 `reviewed_claims_review_application` 的真子集，而不是平行集合。
- `context_claims_reference_context` 是平行保留层，**不等于** rejected claims，也不是失败垃圾桶。
- `verdict=pass` 只表示 review 通过，**不自动等于** ready for final release。
- `source_scope=current_paper`、角色允许、证据可回链，是进入 final release gate 的必要条件；缺任一项都不得直接进入 `final_claims_semantic_deduplication`。

## authority 来源

- `./index.md`
- `./object-lifecycle-table.md`
- `./PSQL-Schema-Registry.md`
- `./acceptance-standards.md`
