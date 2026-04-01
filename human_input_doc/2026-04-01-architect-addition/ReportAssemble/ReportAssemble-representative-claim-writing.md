---
id: ReportAssemble_representative_claim_writing
label: 代表表述写作
order: 602
parent_id: ReportAssemble
stage_type: module
main_semantic: ReportAssemble
sub_semantic: RepresentativeClaimWriting
---

# ReportAssemble + RepresentativeClaimWriting

## 模块定位

`RepresentativeClaimWriting` 负责为每个 claim cluster 生成代表性表述与簇详情，是结构聚合到人类可读表达的第一步。

## 模型 / 并发

- 模型：L2
- 并发：cluster 级并行
- 依赖：`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)

## 输入对象

- `ClaimClusters[]`
- `FinalClaims[]`
- `FinalEvidences[]`
- `ConfidenceScores[]`
- `Entities[]`

## 核心任务

1. 从簇内 claims 中挑选或重写代表性 claim
2. 汇总支持、反对、限定条件与代表性证据
3. 形成 cluster detail，供矩阵、争议报告和最终报告复用

## 输出对象

### ClusterDetails[]

```text
{ cluster_id, run_id,
  representative_claim,
  summary_type,
  direction,
  aggregate_confidence,
  supporting_papers: [],
  contradicting_papers: [],
  representative_evidence_refs: [],
  key_entities: [],
  quality_flags: [] }
```

## 数据流

```text
ClaimClusters + FinalClaims + Evidences + Confidence
  -> representative claim generation
  -> ClusterDetails[]
```

## 数据库写入

### 主表
- `cluster_details`

### 建议关键列
- `cluster_id`
- `run_id`
- `representative_claim`
- `summary_type`
- `direction`
- `aggregate_confidence`
- `supporting_papers JSONB`
- `contradicting_papers JSONB`
- `representative_evidence_refs JSONB`
- `key_entities JSONB`

## 幂等设计

- 唯一键建议：`(run_id, cluster_id)`
- cluster detail 重跑时覆盖旧 representative 文本和详情

## 失败处理与恢复

- 若 L2 无法生成高质量 representative，可退回为簇内最优原始 claim，但必须打 `representative_fallback`
- 不得输出章节名、元数据或垃圾标签作为 representative claim

## 下游消费者

- `ReportAssemble + ComparisonMatrixBuilding` → [ReportAssemble-comparison-matrix-building.md](./ReportAssemble-comparison-matrix-building.md)
- `ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](./ReportAssemble-controversy-report-writing.md)
- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](./ReportAssemble-final-report-assembly.md)

## 质量要求

- representative claim 必须是科学论断，不是关键词堆砌
- cluster detail 必须保留 evidence refs，避免只剩流畅描述

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

### cluster_paper_details / cluster_details 语义层
```text
cluster_paper_details
  id UUID PK
  run_id UUID FK -> runs
  cluster_id UUID FK -> claim_clusters
  paper_id UUID FK -> papers
  claim_text TEXT
  exact_quote TEXT
  study_design study_design
  evidence_level evidence_level
  final_claim_id UUID FK -> final_claims
  UNIQUE (cluster_id, paper_id)
```

当前文稿中的 `ClusterDetails[]` 应对齐到这个粒度：不仅要有 representative 文本，还要有每篇论文在该 cluster 中的表达细节。

## 幂等键细化

- `cluster_paper_details`: `(cluster_id, paper_id)`。
- 若同一 paper 在同一 cluster 内有多条 claim，需在写入前先完成 paper 内聚合或改为显式多行设计；当前按 `StorgePRD-v2` 采用单 paper 单 detail。

## 恢复语义细化

- representative 文本更新时，应同步校对 `cluster_paper_details` 的 paper-level 明细，不允许代表性说法与 paper-level 内容脱节。
