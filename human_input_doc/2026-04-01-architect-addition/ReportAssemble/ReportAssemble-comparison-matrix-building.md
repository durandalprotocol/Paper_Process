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

## 执行者

- 类型：纯代码
- 并发：cluster 级或 paper 级并行
- 依赖：`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)，`ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)

## 输入对象

- `ClaimClusters[]`
- `ClusterDetails[]`
- `CrossPaperRelations[]`
- `FinalClaims[]`
- `ConfidenceScores[]`

## 核心任务

1. 构建 cluster × paper 维度矩阵
2. 为每个单元格确定 stance
3. 为每个单元格附加局部 confidence
4. 保留可回链到 claim 的 mapping

## 输出对象

### ComparisonMatrixRows[]

```text
{ row_id, run_id,
  cluster_id,
  paper_id,
  stance,
  local_confidence,
  source_final_claim_ids: [],
  quality_flags: [] }
```

## 数据流

```text
ClaimClusters + ClusterDetails + FinalClaims + Relations
  -> matrix assembly
  -> ComparisonMatrixRows[]
```

## 数据库写入

### 主表
- `comparison_matrix`

### 建议关键列
- `row_id`
- `run_id`
- `cluster_id`
- `paper_id`
- `stance`
- `local_confidence`
- `source_final_claim_ids JSONB`
- `quality_flags`

## 幂等设计

- 唯一键建议：`(run_id, cluster_id, paper_id)`
- 重跑时覆盖旧矩阵单元格

## 失败处理与恢复

- 若 cluster 层退化，矩阵仍可生成，但必须打 `matrix_degraded`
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

### comparison_matrix
```text
comparison_matrix
  id UUID PK
  run_id UUID FK -> runs
  cluster_id UUID FK -> claim_clusters
  paper_id UUID FK -> papers
  stance comparison_stance
  claim_text TEXT
  evidence_level evidence_level
  created_at TIMESTAMPTZ
  UNIQUE (run_id, cluster_id, paper_id)
```

## 幂等键细化

- `comparison_matrix`: `(run_id, cluster_id, paper_id)`。
- 若矩阵规则变化，应整体覆盖受影响 run 的 matrix cells，不保留旧 cell。

## 恢复语义细化

- cluster membership、representative 或 stance 规则变化都必须触发 matrix 重建。
- final report 组装必须读取当前 active matrix，而不是历史快照。
