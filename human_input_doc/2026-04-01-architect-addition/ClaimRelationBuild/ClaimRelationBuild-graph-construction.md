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

`GraphConstruction` 负责把 final claim 层、evidence 层和 entity 层装配成正式图结构。它不做复杂语义推理，而是完成节点、边、边权基础构建，为 `CrossPaperRelationJudgement/ConfidencePropagation` 提供可运算图。

## 执行者

- 类型：纯代码
- 并发：paper 级和 claim 级可并行
- 依赖：`FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](../FinalClaimExtract/FinalClaimExtract-review-application.md)，`FinalClaimExtract + SemanticDeduplication` → [FinalClaimExtract-semantic-deduplication.md](../FinalClaimExtract/FinalClaimExtract-semantic-deduplication.md)

## 输入对象

- active `FinalClaims[]`
- `FinalEvidences[]`
- normalized `Entities[]`
- paper 元信息

## 核心任务

1. 创建 Paper / FinalClaim / Evidence / Entity 节点
2. 建立 contains / supports / contradicts / about_entity 等边
3. 计算基础边权（根据证据类型、section、strength、显著性等）
4. 对 abstract-only paper 应用降权因子

## 输出对象

### GraphNodes[]

```text
{ node_id, run_id, node_type, source_object_id, paper_id, payload_ref }
```

### GraphEdges[]

```text
{ edge_id, run_id, edge_type,
  src_node_id, dst_node_id,
  weight,
  weight_reason,
  quality_flags: [] }
```

## 数据流

```text
FinalClaims + FinalEvidences + Entities
  -> node construction
  -> edge construction
  -> weighted graph
```

## 数据库写入

### 主表
- `graph_nodes`
- `graph_edges`

### 建议关键列
- `graph_nodes(node_id, run_id, node_type, source_object_id, paper_id)`
- `graph_edges(edge_id, run_id, edge_type, src_node_id, dst_node_id, weight, weight_reason)`

## 幂等设计

- node 唯一键：`(run_id, node_type, source_object_id)`
- edge 唯一键：`(run_id, edge_type, src_node_id, dst_node_id)`
- 重跑 `GraphConstruction` 时覆盖 graph_nodes / graph_edges 的该 run 版本

## 失败处理与恢复

- 若 final claims 不完整，`GraphConstruction` 不应静默建残图
- 某类 edge 无法生成时应显式标记，而不是默认无边

## 下游消费者

- `ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild-cross-paper-relation-judgement.md)
- `ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)

## 质量要求

- 节点数量、边数量与上游 final claims / evidences / entities 数量必须对得上
- 边权必须可解释，不能是黑盒魔法常数

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`

## 数据库细化

### graph_nodes
```text
graph_nodes
  node_id UUID PK
  run_id UUID FK -> runs
  node_type graph_node_type
  ref_id UUID
  label TEXT
  properties JSONB
  UNIQUE (run_id, node_type, ref_id)
```

### graph_edges
```text
graph_edges
  edge_id UUID PK
  run_id UUID FK -> runs
  source_id UUID FK -> graph_nodes
  target_id UUID FK -> graph_nodes
  edge_type graph_edge_type
  weight REAL
  properties JSONB
```

## 幂等键细化

- `graph_nodes`: `(run_id, node_type, ref_id)`。
- `graph_edges`: 建议逻辑唯一键为 `(run_id, source_id, target_id, edge_type)`。
- 若边权重重算，只覆盖 `weight/properties`，不生成新 edge。

## 恢复语义细化

- final claim、final evidence、entity registry 任一变化都会使对应 graph nodes/edges 失效。
- graph rebuild 应以 run 为单位整体覆盖，不建议在旧图上局部 patch 边集合。
