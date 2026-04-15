---
id: ClaimRelationBuild_graph_construction
label: 图构建
order: 501
parent_id: ClaimRelationBuild
stage_type: module
main_semantic: ClaimRelationBuild
sub_semantic: GraphConstruction
---

# ClaimRelationBuild + GraphConstruction

## 模块定位

`GraphConstruction` 负责把 dedup 后 `final_claims_semantic_deduplication`、`final_evidences_semantic_deduplication` 和正式 `entity_registry_claim_normalization` 装配成正式图结构。它不做复杂语义推理，而是完成节点、边、边权基础构建，为 `CrossPaperRelationJudgement/ConfidencePropagation` 提供可运算图。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；图节点引用上游对象统一使用 `ref_id`，图边统一使用 `source_id / target_id`。

## 执行者

- 类型：纯代码
- 并发：paper 级和 claim 级可并行
- 依赖：`FinalClaimExtract + ClaimNormalization` → [../FinalClaimExtract/FinalClaimExtract-claim-normalization.md](../FinalClaimExtract/FinalClaimExtract-claim-normalization.md)，`FinalClaimExtract + SemanticDeduplication` → [../FinalClaimExtract/FinalClaimExtract-semantic-deduplication.md](../FinalClaimExtract/FinalClaimExtract-semantic-deduplication.md)

## 输入对象

- active `final_claims_semantic_deduplication[]`（来自 `final_claims_semantic_deduplication`）
- `final_evidences_semantic_deduplication[]`（来自 `final_evidences_semantic_deduplication`）
- normalized `entity_registry_claim_normalization[]`（来自 `entity_registry_claim_normalization`）
- `entity_registry_claim_links_claim_normalization[]`（用于显式构建 claim ↔ entity 关联）
- paper 元信息

## 核心任务

1. 创建 Paper / FinalClaim / Evidence / Entity 节点
2. 建立 contains / supports / contradicts / about_entity 等边
3. 计算基础边权（根据证据类型、section、strength、显著性等）
4. 对 abstract-only paper 应用降权因子

## 输出对象

### graph_nodes_graph_construction[]

```text
{ node_id, run_id, node_type, ref_id, paper_id, properties }
```

### graph_edges_graph_construction[]

```text
{ edge_id, run_id, edge_type,
  source_id, target_id,
  weight,
  properties,
  quality_flags: [] }
```

## 数据流

```text
final_claims_semantic_deduplication + final_evidences_semantic_deduplication + entity_registry_claim_normalization + entity_registry_claim_links_claim_normalization
  -> node construction
  -> edge construction
  -> weighted graph
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `graph_nodes_graph_construction`
- `graph_edges_graph_construction`

### 建议关键列
- `graph_nodes_graph_construction(node_id, run_id, node_type, ref_id, paper_id, properties)`
- `graph_edges_graph_construction(edge_id, run_id, source_id, target_id, edge_type, weight, properties)`

## 幂等设计

- node 唯一键：`(run_id, node_type, ref_id)`
- edge 唯一键：`(run_id, edge_type, source_id, target_id)`
- 重跑 `GraphConstruction` 时覆盖 `graph_nodes_graph_construction / graph_edges_graph_construction` 的该 run 版本

## 失败处理与恢复

- 若 `final_claims_semantic_deduplication` 不完整，`GraphConstruction` 不应静默建残图
- 某类 edge 无法生成时应显式标记，而不是默认无边

## 下游消费者

- `ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild-cross-paper-relation-judgement.md)
- `ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)

## 质量要求

- 节点数量、边数量与上游 `final_claims_semantic_deduplication / final_evidences_semantic_deduplication / entity_registry_claim_normalization / entity_registry_claim_links_claim_normalization` 数量必须对得上
- 边权必须可解释，不能是黑盒魔法常数

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `graph_nodes_graph_construction`: `(run_id, node_type, ref_id)`。
- `graph_edges_graph_construction`: 建议逻辑唯一键为 `(run_id, source_id, target_id, edge_type)`。
- 若边权重重算，只覆盖 `weight/properties`，不生成新 edge。

## 恢复语义细化

- `final_claims_semantic_deduplication`、`final_evidences_semantic_deduplication`、`entity_registry_claim_normalization` 任一变化都会使对应 graph nodes/edges 失效。
- graph rebuild 应以 run 为单位整体覆盖，不建议在旧图上局部 patch 边集合。


