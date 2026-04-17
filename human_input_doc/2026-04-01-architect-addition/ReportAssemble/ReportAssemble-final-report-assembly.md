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

`FinalReportAssembly` 是最终交付组装层。它不再创造新的分析事实，而是把已经过图、聚类、矩阵、争议整理后的内容编排成唯一正式最终报告对象，并按需导出人类可读报告文件。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；正式 report 主对象只保留稳定字段，排序与段落引用优先下沉到 `report_sections_final_report_assembly` 或其 `refs`。

## 模型 / 执行者

- 结构拼装：纯代码
- 报告头部摘要与连接文本：L2
- L2 默认并发：64
- 并发：report section 级并行 + 最终串联
- 依赖：`ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)，`ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)，`ReportAssemble + ComparisonMatrixBuilding` → [ReportAssemble-comparison-matrix-building.md](./ReportAssemble-comparison-matrix-building.md)，`ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](./ReportAssemble-controversy-report-writing.md)

## 输入对象

- `claim_clusters_claim_cluster_building[]`
- `cluster_details_representative_claim_writing[]`
- `comparison_matrix_comparison_matrix_building[]`
- `controversy_reports_controversy_report_writing[]`
- `confidence_scores_confidence_propagation[]`
- `context_claims_reference_context[]`
- `context_evidences_reference_context[]`
- `final_evidences_semantic_deduplication[]`

## 核心任务

1. 生成报告总体摘要
2. 按 aggregate confidence 排列论点簇
3. 嵌入 comparison matrix 视角
4. 插入 controversy 专题，并把 context 对象放入背景/比较/补充段
5. 拼装成唯一正式 `final_reports_final_report_assembly`
6. 导出 `final_report.txt` 作为渲染副本（如需要）

## 输出对象

### final_reports_final_report_assembly[]

```text
{ report_id, run_id,
  executive_summary,
  full_report,
  matrix_ref,
  report_status,
  failure_reason,
  output_path }
```

## 数据流

```text
claim_clusters_claim_cluster_building + cluster_details_representative_claim_writing + comparison_matrix_comparison_matrix_building + controversy_reports_controversy_report_writing + context_claims_reference_context + context_evidences_reference_context
  -> code assembly + L2 summary writing
  -> final_reports_final_report_assembly
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `final_reports_final_report_assembly`

### 文件输出
- `reports/{run_id}/final_report.txt`
- 可选 `reports/{run_id}/comparison_matrix_comparison_matrix_building.json`
- 可选 `reports/{run_id}/controversy_report.json`

### 建议关键列
- `report_id`
- `run_id`
- `executive_summary`
- `full_report`
- `matrix_ref`
- `report_status`
- `failure_reason`
- `output_path`

## 幂等设计

- 唯一键建议：`(run_id)` 或 `(run_id, report_type='final')`
- 重跑 final assembly 时覆盖旧 report 记录与 report 文件
- 若上游 cluster/matrix/controversy 任意变化，report 必须整体重建

## 失败处理与恢复

- 如果某个子模块结果缺失，报告必须失败退出或写为 `report_status=failed|blocked|incomplete`，不得输出替代性成功报告
- 不允许在缺少 cluster/matrix/controversy 的情况下伪装完整 final report
- 不允许把 `context_claims_reference_context` 包装成当前论文 authoritative final 结论；context 只能进入背景、比较、引文或补充说明段

## 下游消费者

- 人类审阅者
- 审计 agent
- UI / 导出层

## 质量要求

- `final_reports_final_report_assembly` 必须可读且可回链
- 报告中的每个主要结论都能追到 claim / evidence / paper
- 报告失败或未完成状态必须公开暴露，不允许静默缺失
- 主结论层必须忠实对应 `final_claims_semantic_deduplication`；若使用 `context_claims_reference_context / context_evidences_reference_context`，必须在语气、归属和结构位置上与 final 结论显式区分

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/20260328-quality-v4.md`
- `../../2026.3.27-quality_reclaim/human_standard_20260327.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `report_sections_final_report_assembly`: `(report_id, section_type, section_order)`。
- `final_reports_final_report_assembly`: 建议 `(run_id)` 保持一轮 run 只有一个当前 final report。
- 文件输出 `reports/{run_id}/final_report.txt` 必须和 `final_reports_final_report_assembly.full_report` 保持一致。

## 恢复语义细化

- 只要 cluster、matrix 或 controversy 任一变化，`report_sections_final_report_assembly` 与 `final_reports_final_report_assembly` 都必须整体重建。
- 不允许只更新头部摘要而保留旧正文。


