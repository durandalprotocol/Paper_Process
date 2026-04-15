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

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；cluster 主表只保留骨架字段，成员映射统一落到 `cluster_members`。

## 执行者

- 类型：纯代码
- 并发：graph component 级并行
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](../ClaimRelationBuild/ClaimRelationBuild-graph-construction.md)，`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](../ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md)，`ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](../ClaimRelationBuild/ClaimRelationBuild-confidence-propagation.md)

## 输入对象

- active `final_claims_semantic_deduplication[]`
- `cross_paper_relations_cross_paper_relation_judgement[]`
- `confidence_scores_confidence_propagation[]`

## 核心任务

1. 基于 EQUIVALENT / AGREE / REFINE 等关系做连通分量或约束聚类
2. 识别单论文簇、跨论文簇、争议簇
3. 为每个簇计算基础聚合统计

## 输出对象

### claim_clusters_claim_cluster_building[]

```text
{ cluster_id, run_id,
  cluster_type,
  paper_count,
  claim_count,
  aggregate_confidence,
  quality_flags: [] }
```

### cluster_members[]

```text
{ cluster_id,
  final_claim_id,
  membership_role,
  score }
```

## 数据流

```text
final_claims_semantic_deduplication + cross_paper_relations_cross_paper_relation_judgement + confidence_scores_confidence_propagation
  -> cluster construction
  -> claim_clusters_claim_cluster_building[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `claim_clusters_claim_cluster_building`
- `cluster_members`

### 建议关键列
- `cluster_id`
- `run_id`
- `cluster_type`
- `paper_count`
- `claim_count`
- `aggregate_confidence`
- `quality_flags`
- `cluster_members(cluster_id, final_claim_id, membership_role, score)`

## 幂等设计

- 唯一键建议：`(run_id, stable_member_signature)`
- 重跑 `ClaimClusterBuilding` 时整体覆盖 cluster 层

## 失败处理与恢复

- 若 cross-paper relation 极度缺失，应显式标记 `cluster_build_blocked`
- 不允许静默改成“一篇论文一个簇”而假装正常；若缺少跨论文 cluster 依据，应直接阻断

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

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `claim_clusters_claim_cluster_building`: `(run_id, stable_member_signature)` 或当前 `cluster_id` 覆盖式重建。
- `cluster_members`: `(cluster_id, final_claim_id)`。
- 若上游关系或 confidence 变化，可整体覆盖 cluster 骨架与成员映射，不必保留并列旧 cluster。

## 恢复语义细化

- 关系图或 confidence 变化后，cluster 分配必须重建。
- cluster membership 变化会直接使 `RepresentativeClaimWriting/ComparisonMatrixBuilding/ControversyReportWriting/FinalReportAssembly` 失效。


