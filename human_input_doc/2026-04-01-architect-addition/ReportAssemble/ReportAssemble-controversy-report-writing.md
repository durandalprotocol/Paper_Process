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

## 模型 / 并发

- 模型：L2
- 并发：controversy cluster 级并行
- 依赖：`ClaimRelationBuild + CrossPaperRelationJudgement` → [ClaimRelationBuild-cross-paper-relation-judgement.md](../ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md)，`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)，`ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)

## 输入对象

- `CrossPaperRelations[]`
- `ClaimClusters[]`
- `ClusterDetails[]`
- `FinalEvidences[]`
- `ConfidenceScores[]`

## 核心任务

1. 找出所有值得报告的矛盾关系和争议簇
2. 汇总争议两侧的 claims、papers、evidence 与 confidence
3. 给出可能原因和当前可达成的结论状态

## 输出对象

### ControversyReports[]

```text
{ controversy_id, run_id,
  cluster_id,
  topic,
  side_a_summary,
  side_b_summary,
  side_a_claim_refs: [],
  side_b_claim_refs: [],
  possible_reasons: [],
  current_resolution,
  quality_flags: [] }
```

## 数据流

```text
CrossPaperRelations + ClusterDetails + Evidences
  -> controversy grouping
  -> controversy narrative writing
  -> ControversyReports[]
```

## 数据库写入

### 主表
- `controversy_report`

### 建议关键列
- `controversy_id`
- `run_id`
- `cluster_id`
- `topic`
- `side_a_summary`
- `side_b_summary`
- `side_a_claim_refs JSONB`
- `side_b_claim_refs JSONB`
- `possible_reasons JSONB`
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

### controversy_reports
```text
controversy_reports
  controversy_id UUID PK
  run_id UUID FK -> runs
  relation_id UUID FK -> cross_paper_relations
  severity controversy_severity
  claim_a_id UUID FK -> final_claims
  claim_a_text TEXT
  claim_a_paper UUID FK -> papers
  claim_a_confidence REAL
  claim_b_id UUID FK -> final_claims
  claim_b_text TEXT
  claim_b_paper UUID FK -> papers
  claim_b_confidence REAL
  contradiction_type contradiction_type
  explanation TEXT
  dimension_comparison JSONB
  report_text TEXT
```

## 幂等键细化

- `controversy_reports`: 可按 `(run_id, relation_id)` 保证一条 cross-paper contradiction 只有一个当前 controversy narrative。
- 若严重度或 explanation 重算，应 update 当前记录，不生成重复 controversy。

## 恢复语义细化

- 只要 `cross_paper_relations` 中的 contradiction 判定变化，相关 controversy 就必须重建。
- controversy narrative 变化会直接影响 `FinalReportAssembly` 最终报告顺序与摘要内容。
