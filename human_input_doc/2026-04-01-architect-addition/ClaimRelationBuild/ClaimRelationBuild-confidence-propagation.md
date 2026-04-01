---
id: ClaimRelationBuild_confidence_propagation
label: 置信度传播
order: 503
parent_id: ClaimRelationBuild
stage_type: module
main_semantic: ClaimRelationBuild
sub_semantic: ConfidencePropagation
---

# ClaimRelationBuild + ConfidencePropagation

## 模块定位

`ConfidencePropagation` 负责把局部证据强度、跨论文关系和 paper 权重融合成全局置信度。它必须可解释、可收敛、可审计，不能变成黑盒分数发生器。

## 执行者

- 类型：纯代码
- 并发：graph component 级并行
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild-graph-construction.md)，`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild-cross-paper-relation-judgement.md)

## 输入对象

- `GraphNodes[]`
- `GraphEdges[]`
- `CrossPaperRelations[]`
- `FinalClaims[]`
- `FinalEvidences[]`

## 核心任务

1. 为每个 final claim 计算 local score
2. 按 edge 权重和 relation 传播信息
3. 加入 abstract-only paper 降权与矛盾惩罚
4. 迭代直到收敛或达到轮数上限
5. 输出 local / global confidence 与收敛状态

## 输出对象

### ConfidenceScores[]

```text
{ score_id, run_id,
  final_claim_id,
  local_confidence,
  global_confidence,
  iteration_count,
  converged,
  score_explanation,
  quality_flags: [] }
```

## 数据流

```text
Graph + Relations + Evidence Weights
  -> local score initialization
  -> iterative propagation
  -> ConfidenceScores[]
```

## 数据库写入

### 主表
- `confidence_scores`

### 建议关键列
- `score_id`
- `run_id`
- `final_claim_id`
- `local_confidence`
- `global_confidence`
- `iteration_count`
- `converged`
- `score_explanation`

## 幂等设计

- 唯一键建议：`(run_id, final_claim_id)`
- 重跑传播时覆盖旧 confidence 结果
- 不允许多轮结果并存而不区分 active 版本

## 失败处理与恢复

- 若 propagation 不收敛，应写入 `converged=false`，不得假装收敛
- 若局部图结构异常导致 score 爆炸或塌缩，应标记并交给 `FeedbackOrchestration`

## 下游消费者

- `ClaimRelationBuild + FeedbackOrchestration` → [ClaimRelationBuild-feedback-orchestration.md](./ClaimRelationBuild-feedback-orchestration.md)
- `ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](../ReportAssemble/ReportAssemble-claim-cluster-building.md)
- `ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](../ReportAssemble/ReportAssemble-representative-claim-writing.md)
- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](../ReportAssemble/ReportAssemble-final-report-assembly.md)

## 质量要求

- confidence 排序必须与证据直觉一致
- 存在强矛盾时，不得出现异常高 global confidence
- explanation 必须足以支持 audit 抽检

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

### confidence_scores
```text
confidence_scores
  id UUID PK
  run_id UUID FK -> runs
  final_claim_id UUID FK -> final_claims
  local_score REAL
  global_confidence REAL
  confidence_stable BOOLEAN
  strength_weight REAL
  evidence_level_coeff REAL
  sig_flag_coeff REAL
  quality_penalty REAL
  n_supporting INT
  n_contradicting INT
  n_cross_agree INT
  n_cross_contradict INT
  UNIQUE (run_id, final_claim_id)
```

### robustness_checks
```text
robustness_checks
  id UUID PK
  run_id UUID FK -> runs
  iteration INT
  perturbation_pct REAL
  kendall_tau REAL
  is_stable BOOLEAN
  rank_changes JSONB
```

## 幂等键细化

- `confidence_scores`: `(run_id, final_claim_id)`。
- `robustness_checks`: 可按 `(run_id, iteration, perturbation_pct)` 防止重复校验记录。

## 恢复语义细化

- 关系边或证据边变化时，所有受影响 claim 的 confidence 必须重算。
- 若算法参数变化（阻尼、惩罚、系数），应 run 级整体重算 `confidence_scores`，不能局部 patch。
