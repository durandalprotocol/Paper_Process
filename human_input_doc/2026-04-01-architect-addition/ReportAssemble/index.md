---
id: ReportAssemble
label: 报告聚合输出
order: 600
parent_id: architecture_root
stage_type: stage
main_semantic: ReportAssemble
sub_semantic: Index
outputs:
  - claim_clusters_claim_cluster_building
  - cluster_details_representative_claim_writing
  - comparison_matrix_comparison_matrix_building
  - controversy_reports_controversy_report_writing
  - final_reports_final_report_assembly
---

# ReportAssemble：报告聚合输出

`ReportAssemble` 负责把图层、关系层、confidence 层聚合成最终对人可读的输出，包括论点簇、代表表述、对比矩阵、争议报告与最终报告。

它同时消费 authoritative final 层与 `context_claims_reference_context / context_evidences_reference_context` 背景保留层；前者用于主结论，后者只用于背景、比较与补充说明。

## 本阶段包含的文档

- `ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](./ReportAssemble-claim-cluster-building.md)
- `ReportAssemble + RepresentativeClaimWriting` → [ReportAssemble-representative-claim-writing.md](./ReportAssemble-representative-claim-writing.md)
- `ReportAssemble + ComparisonMatrixBuilding` → [ReportAssemble-comparison-matrix-building.md](./ReportAssemble-comparison-matrix-building.md)
- `ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](./ReportAssemble-controversy-report-writing.md)
- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](./ReportAssemble-final-report-assembly.md)

## 阶段职责

- 把 claim 图压缩成主题簇
- 为每个簇生成代表表述
- 产出 comparison matrix
- 写争议报告与不确定性说明
- 拼装 final report

## 对象生命周期

本阶段对象的正式命名、对象生命周期与相关阶段统一以 [对象周期表](../object-lifecycle-table.md) 为准；共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [共享语义契约](../shared-semantics.md) 为准；本阶段重点对象为 `claim_clusters_claim_cluster_building`、`cluster_details_representative_claim_writing`、`comparison_matrix_comparison_matrix_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly`。

## 正式传递原则

- 数据库是唯一正式转递源。
- `claim_clusters_claim_cluster_building / cluster_details_representative_claim_writing / comparison_matrix_comparison_matrix_building / controversy_reports_controversy_report_writing / final_reports_final_report_assembly` 是最终结构化交付层。
- `ReportAssemble` 必须显式区分 final 与 context：主结论只消费 `final_claims_semantic_deduplication / final_evidences_semantic_deduplication`，`context_claims_reference_context / context_evidences_reference_context` 只允许进入背景、比较、引文或补充说明段。
- cluster 成员映射、report section refs 与其他附属对象必须使用 schema 中的附表/refs 结构表达，不再在主表里平行定义另一套内嵌结构。
- 文本报告文件、导出副本、可视化快照都只是对正式结构化结果的渲染与调试产物。

## 交付条件

- 最终报告中的每个结论块都能回链到正式结构化对象
- comparison matrix、controversy report 与 `final_reports_final_report_assembly` 之间不存在相互矛盾的 active 集合
- uncertainty、failed、blocked、coverage gap 没有被静默删除；报告层只能消费成功完成的上游正式对象，不得自行补造替代结果

## authority 来源

- `../index.md`
- `../ClaimRelationBuild/index.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../20260328-quality_/20260328-quality-v4.md`
