---
id: ReportAssemble_claim_cluster_building
label: 论点簇构建
order: 601
parent_id: ReportAssemble
stage_type: module
main_semantic: ReportAssemble
sub_semantic: ClaimClusterBuilding
---

# ReportAssemble + ClaimClusterBuilding

## 模块定位

`ClaimClusterBuilding` 负责把 `ClaimRelationBuild` 的 claim 图压缩成面向最终输出的论点簇。它不生成自然语言，只做结构聚合，是 ReportAssemble 的骨架层。

## 执行者

- 类型：纯代码
- 并发：graph component 级并行
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](../ClaimRelationBuild/ClaimRelationBuild-graph-construction.md)，`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](../ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md)，`ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](../ClaimRelationBuild/ClaimRelationBuild-confidence-propagation.md)

## 输入对象

- active `FinalClaims[]`
- `CrossPaperRelations[]`
- `ConfidenceScores[]`

## 核心任务

1. 基于 EQUIVALENT / AGREE / REFINE 等关系做连通分量或约束聚类
2. 识别单论文簇、跨论文簇、争议簇
3. 为每个簇计算基础聚合统计

## 输出对象

### ClaimClusters[]

```text
{ cluster_id, run_id,
  member_final_claim_ids: [],
  cluster_type,
  paper_count,
  claim_count,
  aggregate_confidence,
  quality_flags: [] }
```

## 数据流

```text
FinalClaims + CrossPaperRelations + ConfidenceScores
  -> cluster construction
  -> ClaimClusters[]
```

## 数据库写入

### 主表
- `claim_clusters`

### 建议关键列
- `cluster_id`
- `run_id`
- `member_final_claim_ids JSONB`
- `cluster_type`
- `paper_count`
- `claim_count`
- `aggregate_confidence`
- `quality_flags`

## 幂等设计

- 唯一键建议：`(run_id, stable_member_signature)`
- 重跑 `ClaimClusterBuilding` 时整体覆盖 cluster 层

## 失败处理与恢复

- 若 cross-paper relation 极度缺失，应显式标记 `cluster_degraded`
- 不允许静默退化到“一篇论文一个簇”而假装正常

## 下游消费者

- `ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)
- `ReportAssemble + ComparisonMatrixBuilding` → [ReportAssemble-comparison-matrix-building.md](./ReportAssemble-comparison-matrix-building.md)
- `ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](./ReportAssemble-controversy-report-writing.md)
- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](./ReportAssemble-final-report-assembly.md)

## 质量要求

- cluster 必须体现真实跨论文聚合
- aggregate_confidence 必须与 member claim confidence 一致

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

### claim_clusters
```text
claim_clusters
  cluster_id UUID PK
  run_id UUID FK -> runs
  cluster_index INT
  representative_claim_id UUID FK -> final_claims
  global_confidence REAL
  evidence_level_summary evidence_level
  n_papers_supporting INT
  n_papers_contradicting INT
  consistency_score REAL
  UNIQUE (run_id, cluster_index)
```

### cluster_members
```text
cluster_members
  cluster_id UUID FK -> claim_clusters
  final_claim_id UUID FK -> final_claims
  UNIQUE (cluster_id, final_claim_id)
```

## 幂等键细化

- `claim_clusters`: `(run_id, cluster_index)`。
- `cluster_members`: `(cluster_id, final_claim_id)`。
- 若 representative 选择变化，可覆盖 `representative_claim_id/global_confidence/consistency_score`，不必新增 cluster。

## 恢复语义细化

- 关系图或 confidence 变化后，cluster 分配必须重建。
- cluster membership 变化会直接使 `RepresentativeClaimWriting/ComparisonMatrixBuilding/ControversyReportWriting/FinalReportAssembly` 失效。
