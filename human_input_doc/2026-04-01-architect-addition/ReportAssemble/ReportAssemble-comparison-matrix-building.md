---
id: ReportAssemble_comparison_matrix_building
label: 对比矩阵构建
order: 603
parent_id: ReportAssemble
stage_type: module
main_semantic: ReportAssemble
sub_semantic: ComparisonMatrixBuilding
---

# ReportAssemble + ComparisonMatrixBuilding

## 模块定位

`ComparisonMatrixBuilding` 负责把 cluster 视图转成横向对比矩阵，让人类可以直接看到每篇论文对每个论点簇的支持、矛盾、细化或未涉及状态。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；matrix 单元格正式字段以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。

## 执行者

- 类型：纯代码
- 并发：cluster 级或 paper 级并行
- 依赖：`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)，`ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)

## 输入对象

- `claim_clusters_claim_cluster_building[]`
- `cluster_details_representative_claim_writing[]`
- `cross_paper_relations_cross_paper_relation_judgement[]`
- `final_claims_semantic_deduplication[]`
- `confidence_scores_confidence_propagation[]`

## 核心任务

1. 构建 cluster × paper 维度矩阵
2. 为每个单元格确定 stance
3. 为每个单元格附加局部 confidence
4. 保留可回链到 claim 的 mapping

## 输出对象

### comparison_matrix_comparison_matrix_building[]

```text
{ row_id, run_id,
  cluster_id,
  paper_id,
  stance,
  local_confidence,
  quality_flags: [] }
```

## 数据流

```text
claim_clusters_claim_cluster_building + cluster_details_representative_claim_writing + final_claims_semantic_deduplication + cross_paper_relations_cross_paper_relation_judgement
  -> matrix assembly
  -> comparison_matrix_comparison_matrix_building[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `comparison_matrix_comparison_matrix_building`

### 建议关键列
- `row_id`
- `run_id`
- `cluster_id`
- `paper_id`
- `stance`
- `local_confidence`
- `quality_flags`

## 幂等设计

- 唯一键建议：`(run_id, cluster_id, paper_id)`
- 重跑时覆盖旧矩阵单元格

## 失败处理与恢复

- 若 cluster 层未完成，矩阵构建必须记录 `matrix_build_blocked`，不得生成伪完整 matrix
- 若某单元格无法判定 stance，不得随意填支持，应显式标记 unknown / --

## 下游消费者

- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](./ReportAssemble-final-report-assembly.md)
- 可视化或 UI 层

## 质量要求

- 矩阵必须维度正确、覆盖完整、可回链
- 单元格 stance 不能与上游 relation / claim 方向冲突

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `comparison_matrix_comparison_matrix_building`: `(run_id, cluster_id, paper_id)`。
- 若矩阵规则变化，应整体覆盖受影响 run 的 matrix cells，不保留旧 cell。

## 恢复语义细化

- cluster membership、representative 或 stance 规则变化都必须触发 matrix 重建。
- final report 组装必须读取当前 active matrix，而不是历史快照。


