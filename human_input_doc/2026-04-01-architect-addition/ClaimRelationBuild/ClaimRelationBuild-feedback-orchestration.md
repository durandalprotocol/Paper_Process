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

## 执行者

- 类型：代码 + 规则
- 并发：paper / claim / cluster 级并行分析
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild-graph-construction.md)，`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild-cross-paper-relation-judgement.md)，`ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)

## 输入对象

- `GraphNodes[]`
- `GraphEdges[]`
- `CrossPaperRelations[]`
- `ConfidenceScores[]`
- `CoverageGaps[]`
- `CrossSourceFlags[]`

## 核心任务

1. 检测孤立高置信 claim
2. 检测零 evidence claim
3. 检测矛盾簇
4. 检测跨论文边异常稀疏
5. 形成反馈任务，回流到 `WideRecall / EmbeddingClusterRecall / ReviewApplication`

## 输出对象

### FeedbackTasks[]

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
Graph + Relations + Confidence + Coverage + CrossSourceFlags
  -> anomaly detection
  -> FeedbackTasks[]
  -> FinalClaimExtract targeted rebuild
```

## 数据库写入

### 主表
- 建议新增 `feedback_tasks`
- 若暂不新增，可复用 `coverage_gaps` / `review_notes` 的任务字段，但长期不建议这样做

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

### 反馈任务建议表
```text
feedback_tasks
  feedback_task_id UUID PK
  run_id UUID FK -> runs
  target_phase TEXT
  target_module TEXT
  target_paper_ids JSONB
  target_claim_ids JSONB
  trigger_type TEXT
  trigger_evidence JSONB
  suggested_scope TEXT
  priority INT
  status TEXT
  UNIQUE (run_id, trigger_type, suggested_scope, status)  -- 逻辑建议
```

### 若暂不新增表
- 最低限度也应把反馈状态挂在 `coverage_gaps`、`review_notes` 或独立 orchestration 状态表中。
- 但长期应有独立 `feedback_tasks`，否则无法清晰审计回流闭环。

## 幂等键细化

- 同一异常源不应反复生成无穷多任务；建议用 `(run_id, trigger_type, stable_target_signature)` 去重。
- status 变化应 update，而不是新增近似重复任务。

## 恢复语义细化

- 任务关闭条件必须与真正的上游重建绑定。
- 已关闭任务若因新一轮图重算再次触发，应复开或生成新版本，而不是默默覆盖历史。
