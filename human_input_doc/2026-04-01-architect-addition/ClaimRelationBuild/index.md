---
id: ClaimRelationBuild
label: 论点关系建模
order: 500
parent_id: architecture_root
stage_type: stage
main_semantic: ClaimRelationBuild
sub_semantic: Index
outputs:
  - graph_nodes
  - graph_edges
  - cross_paper_relations
  - confidence_scores
---

# ClaimRelationBuild：论点关系建模

`ClaimRelationBuild` 负责把最终论点层组织成正式图结构，并在图上做跨论文关系判断、置信度传播和反馈回流编排。

## 本阶段包含的文档

- `ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild-graph-construction.md)
- `ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild-cross-paper-relation-judgement.md)
- `ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)
- `ClaimRelationBuild + FeedbackOrchestration` → [ClaimRelationBuild-feedback-orchestration.md](./ClaimRelationBuild-feedback-orchestration.md)

## 阶段职责

- 基于 final claims / evidences / entities 构建正式图
- 对跨论文 support / contradiction / overlap 做精判
- 传播可解释 confidence
- 发现 coverage gap 与结构性空洞并回流提取阶段

## 正式传递原则

- 数据库是唯一正式转递源。
- `graph_nodes / graph_edges / cross_paper_relations / confidence_scores` 是 `ReportAssemble` 的唯一正式图层输入。
- runs 中的图快照、反馈清单只用于调试与审查。

## 放行条件

- 图节点、图边、关系、confidence 已形成一致的正式数据面
- 关键 feedback 决策已显式记录
- 不存在图层与 final claim 层数量或 active 状态对不上的情况

## authority 来源

- `../index.md`
- `../FinalClaimExtract/index.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
