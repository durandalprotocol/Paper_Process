---
id: ClaimRelationBuild_feedback_orchestration
label: 反馈编排
order: 504
parent_id: ClaimRelationBuild
stage_type: module
main_semantic: ClaimRelationBuild
sub_semantic: FeedbackOrchestration
---

# ClaimRelationBuild + FeedbackOrchestration

## 模块定位

`FeedbackOrchestration` 负责根据 ClaimRelationBuild 的图结构、关系和 confidence 结果，识别系统性缺口并决定是否回流到 FinalClaimExtract。它是质量闭环的编排器，不是新一轮 extraction 模块。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；`degraded`、`active/current` 与反馈任务状态语义必须沿用控制文档统一口径。

## 执行者

- 类型：代码 + 规则
- 并发：paper / claim / cluster 级并行分析
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild-graph-construction.md)，`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild-cross-paper-relation-judgement.md)，`ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)

## 输入对象

- `graph_nodes_graph_construction[]`
- `graph_edges_graph_construction[]`
- `cross_paper_relations_cross_paper_relation_judgement[]`
- `confidence_scores_confidence_propagation[]`
- `coverage_gaps_embedding_cluster_recall[]`
- `cross_source_flags_cross_source_validation[]`

## 核心任务

1. 检测孤立高置信 claim
2. 检测零 evidence claim
3. 检测矛盾簇
4. 检测跨论文边异常稀疏
5. 形成反馈任务，回流到 `WideRecall / EmbeddingClusterRecall / ReviewApplication`

## 输出对象

### feedback_tasks_feedback_orchestration[]

```text
{ feedback_task_id, run_id,
  target_phase,
  target_module,
  target_paper_ids: [],
  target_claim_ids: [],
  trigger_type,
  trigger_evidence,
  suggested_scope,
  priority,
  status }
```

## 数据流

```text
graph_nodes_graph_construction + graph_edges_graph_construction + cross_paper_relations_cross_paper_relation_judgement + confidence_scores_confidence_propagation + coverage_gaps_embedding_cluster_recall + cross_source_flags_cross_source_validation
  -> anomaly detection
  -> feedback_tasks_feedback_orchestration[]
  -> FinalClaimExtract targeted rebuild
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `feedback_tasks_feedback_orchestration`

### 建议关键列
- `feedback_task_id`
- `run_id`
- `target_phase`
- `target_module`
- `target_paper_ids JSONB`
- `target_claim_ids JSONB`
- `trigger_type`
- `trigger_evidence JSONB`
- `suggested_scope`
- `priority`
- `status`

## 幂等设计

- 唯一键建议：`(run_id, trigger_type, stable_target_signature)`
- 相同异常重跑时更新状态与建议范围，而不是制造重复任务风暴

## 失败处理与恢复

- 若异常检测无法分类，应生成 `trigger_type=unknown_structural_risk`
- 不允许直接吞掉高风险异常
- 回流任务执行完毕后必须有状态回写，避免无限重复反馈

## 下游消费者

- `FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](../FinalClaimExtract/FinalClaimExtract-wide-recall.md)
- `FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](../FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md)
- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](../FinalClaimExtract/FinalClaimExtract-review-application.md)
- 运行编排器 / runner

## 质量要求

- 反馈必须是精准回流，而不是每次都全量重跑
- 高风险异常必须显式、可追踪、可关闭
- 反馈任务状态必须可审计

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- 同一异常源不应反复生成无穷多任务；建议用 `(run_id, trigger_type, stable_target_signature)` 去重。
- status 变化应 update，而不是新增近似重复任务。

## 恢复语义细化

- 任务关闭条件必须与真正的上游重建绑定。
- 已关闭任务若因新一轮图重算再次触发，应复开或生成新版本，而不是默默覆盖历史。


