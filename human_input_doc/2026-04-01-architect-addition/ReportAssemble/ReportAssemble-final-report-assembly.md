---
id: ReportAssemble_final_report_assembly
label: 最终报告拼装
order: 605
parent_id: ReportAssemble
stage_type: module
main_semantic: ReportAssemble
sub_semantic: FinalReportAssembly
---

# ReportAssemble + FinalReportAssembly

## 模块定位

`FinalReportAssembly` 是最终交付组装层。它不再创造新的分析事实，而是把已经过图、聚类、矩阵、争议整理后的内容编排成最终人类可读报告。

## 模型 / 执行者

- 结构拼装：纯代码
- 报告头部摘要与连接文本：L2
- 并发：report section 级并行 + 最终串联
- 依赖：`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)，`ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)，`ReportAssemble + ComparisonMatrixBuilding` → [ReportAssemble-comparison-matrix-building.md](./ReportAssemble-comparison-matrix-building.md)，`ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](./ReportAssemble-controversy-report-writing.md)

## 输入对象

- `ClaimClusters[]`
- `ClusterDetails[]`
- `ComparisonMatrixRows[]`
- `ControversyReports[]`
- `ConfidenceScores[]`
- `FinalEvidences[]`

## 核心任务

1. 生成报告总体摘要
2. 按 aggregate confidence 排列论点簇
3. 嵌入 comparison matrix 视角
4. 插入 controversy 专题
5. 拼装成最终 `final_report.txt` 或等价结构化报告对象

## 输出对象

### ReviewReport[] / FinalReport

```text
{ report_id, run_id,
  executive_summary,
  ordered_cluster_refs: [],
  matrix_ref,
  controversy_refs: [],
  degraded,
  degradation_reason,
  output_path }
```

## 数据流

```text
ClaimClusters + ClusterDetails + ComparisonMatrix + ControversyReports
  -> code assembly + L2 summary writing
  -> final_report.txt / review_report
```

## 数据库写入

### 主表
- `review_report`

### 文件输出
- `reports/{run_id}/final_report.txt`
- 可选 `reports/{run_id}/comparison_matrix.json`
- 可选 `reports/{run_id}/controversy_report.json`

### 建议关键列
- `report_id`
- `run_id`
- `executive_summary`
- `ordered_cluster_refs JSONB`
- `matrix_ref`
- `controversy_refs JSONB`
- `degraded`
- `degradation_reason`
- `output_path`

## 幂等设计

- 唯一键建议：`(run_id)` 或 `(run_id, report_type='final')`
- 重跑 final assembly 时覆盖旧 report 记录与 report 文件
- 若上游 cluster/matrix/controversy 任意变化，report 必须整体重建

## 失败处理与恢复

- 如果某个子模块结果缺失，报告可以失败退出，也可以降级输出，但必须显式 `degraded=true`
- 不允许在缺少 cluster/matrix/controversy 的情况下伪装完整 final report

## 下游消费者

- 人类审阅者
- 审计 agent
- UI / 导出层

## 质量要求

- final report 必须可读且可回链
- 报告中的每个主要结论都能追到 claim / evidence / paper
- 降级必须公开暴露，不允许静默降级

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`

## 数据库细化

### report_sections
```text
report_sections
  section_id UUID PK
  run_id UUID FK -> runs
  cluster_id UUID FK -> claim_clusters
  section_index INT
  section_text TEXT
  UNIQUE (run_id, cluster_id)
```

### final_reports
```text
final_reports
  report_id UUID PK
  run_id UUID FK -> runs
  summary_text TEXT
  full_report TEXT
  metadata JSONB
  audit_summary JSONB
```

当前文稿中的 `review_report` / `final_report.txt` 语义，应以 `report_sections + final_reports` 为落库主形态，文件输出只是一份导出副本。

## 幂等键细化

- `report_sections`: `(run_id, cluster_id)`。
- `final_reports`: 建议 `(run_id)` 保持一轮 run 只有一个当前 final report。
- 文件输出 `reports/{run_id}/final_report.txt` 必须和 `final_reports.full_report` 保持一致。

## 恢复语义细化

- 只要 cluster、matrix 或 controversy 任一变化，`report_sections` 与 `final_reports` 都必须整体重建。
- 不允许只更新头部摘要而保留旧正文。
