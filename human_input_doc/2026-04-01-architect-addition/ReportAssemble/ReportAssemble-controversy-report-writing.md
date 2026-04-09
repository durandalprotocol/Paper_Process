---
id: ReportAssemble_controversy_report_writing
label: 争议报告写作
order: 604
parent_id: ReportAssemble
stage_type: module
main_semantic: ReportAssemble
sub_semantic: ControversyReportWriting
---

# ReportAssemble + ControversyReportWriting

## 模块定位

`ControversyReportWriting` 负责把图中的 CONTRADICT / 强 REFINE 关系整理成争议专题输出，给人类呈现真正有价值的冲突点、双方证据和可能原因。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；正式 controversy 主对象字段以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准，扩展分析内容应下沉到 refs 或附属结构，而不是平行定义第二套主字段。

## 模型 / 并发

- 模型：L2
- L2 默认并发：64
- 并发：controversy cluster 级并行
- 依赖：`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](../ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md)，`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)，`ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)

## 输入对象

- `cross_paper_relations_cross_paper_relation_judgement[]`
- `claim_clusters_claim_cluster_building[]`
- `cluster_details_representative_claim_writing[]`
- `final_evidences_semantic_deduplication[]`
- `confidence_scores_confidence_propagation[]`

## 核心任务

1. 找出所有值得报告的矛盾关系和争议簇
2. 汇总争议两侧的 claims、papers、evidence 与 confidence
3. 给出可能原因和当前可达成的结论状态

## 输出对象

### controversy_reports_controversy_report_writing[]

```text
{ controversy_id, run_id,
  cluster_id,
  side_a_summary,
  side_b_summary,
  current_resolution,
  quality_flags: [] }
```

## 数据流

```text
cross_paper_relations_cross_paper_relation_judgement + cluster_details_representative_claim_writing + final_evidences_semantic_deduplication
  -> controversy grouping
  -> controversy narrative writing
  -> controversy_reports_controversy_report_writing[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `controversy_reports_controversy_report_writing`

### 建议关键列
- `controversy_id`
- `run_id`
- `cluster_id`
- `side_a_summary`
- `side_b_summary`
- `current_resolution`
- `quality_flags`

## 幂等设计

- 唯一键建议：`(run_id, cluster_id, stable_controversy_signature)`
- 重跑时覆盖旧 controversy narrative

## 失败处理与恢复

- 若争议原因无法高质量分析，可保留结构化 sides 与 unresolved 结论，但不得编造原因
- 不得把轻微表述差异夸大成争议专题

## 下游消费者

- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](./ReportAssemble-final-report-assembly.md)
- 人类审阅与决策层

## 质量要求

- 争议报告必须真实建立在冲突 claim 与证据上
- possible reasons 必须是可读分析，不是模板化套话

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `controversy_reports_controversy_report_writing`: 可按 `(run_id, relation_id)` 保证一条 cross-paper contradiction 只有一个当前 controversy narrative。
- 若严重度或 explanation 重算，应 update 当前记录，不生成重复 controversy。

## 恢复语义细化

- 只要 `cross_paper_relations_cross_paper_relation_judgement` 中的 contradiction 判定变化，相关 controversy 就必须重建。
- controversy narrative 变化会直接影响 `FinalReportAssembly` 最终报告顺序与摘要内容。


