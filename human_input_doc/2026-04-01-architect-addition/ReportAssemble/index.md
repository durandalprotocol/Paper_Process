---
id: ReportAssemble
label: 报告聚合输出
order: 600
parent_id: architecture_root
stage_type: stage
main_semantic: ReportAssemble
sub_semantic: Index
outputs:
  - claim_clusters
  - comparison_matrix
  - controversy_reports
  - final_report
---

# ReportAssemble：报告聚合输出

`ReportAssemble` 负责把图层、关系层、confidence 层聚合成最终对人可读的输出，包括论点簇、代表表述、对比矩阵、争议报告与最终报告。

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

## 正式传递原则

- 数据库是唯一正式转递源。
- `claim_clusters / comparison_matrix / controversy_reports / final_reports` 是最终结构化交付层。
- 文本报告文件、导出副本、可视化快照都只是对正式结构化结果的渲染与调试产物。

## 交付条件

- 最终报告中的每个结论块都能回链到正式结构化对象
- comparison matrix、controversy report 与 final report 之间不存在相互矛盾的 active 集合
- uncertainty、degraded、coverage gap 没有被静默删除

## authority 来源

- `../index.md`
- `../ClaimRelationBuild/index.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../20260328-quality_/20260328-quality-v4.md`
