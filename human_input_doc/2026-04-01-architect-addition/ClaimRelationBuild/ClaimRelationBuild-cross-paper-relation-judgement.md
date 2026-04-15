---
id: ClaimRelationBuild_cross_paper_relation_judgement
label: 跨论文关系精判
order: 502
parent_id: ClaimRelationBuild
stage_type: module
main_semantic: ClaimRelationBuild
sub_semantic: CrossPaperRelationJudgement
---

# ClaimRelationBuild + CrossPaperRelationJudgement

## 模块定位

`CrossPaperRelationJudgement` 负责把不同论文中的 `final_claims_semantic_deduplication` 对做跨论文关系判定，输出 AGREE / CONTRADICT / REFINE / INDEPENDENT。这一层是系统跨论文价值的核心。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；claim 对统一使用 `claim_a_id / claim_b_id`，关系标签统一使用 `relation`。

## 模型 / 并发

- 初筛：embedding / ANN / 规则
- 精判：L2
- L2 默认并发：64
- 并发：claim pair 级并行
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild-graph-construction.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](../FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md)

## 输入对象

- `graph_nodes_graph_construction[]` / `graph_edges_graph_construction[]`
- active `final_claims_semantic_deduplication[]`
- `claim_vectors_embedding_cluster_recall`
- cross-paper candidate pairs

## 核心任务

1. 用向量与阈值做候选对初筛
2. 过滤明显无关 pair
3. 对边界 pair 调用 L2 做精判
4. 输出 relation type、解释与置信度
5. 为 contradiction 类型附加后续深挖提示

## 输出对象

### cross_paper_relations_cross_paper_relation_judgement[]

```text
{ relation_id, run_id,
  claim_a_id,
  claim_b_id,
  relation,
  contradiction_type,
  explanation,
  dimension_comparison: {},
  model_role }
```

## 数据流

```text
final_claims_semantic_deduplication + claim_vectors_embedding_cluster_recall + graph context
  -> candidate pair generation
  -> L2 semantic relation judgment
  -> cross_paper_relations_cross_paper_relation_judgement[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `cross_paper_relations_cross_paper_relation_judgement`

### 建议关键列
- `relation_id`
- `run_id`
- `claim_a_id`
- `claim_b_id`
- `relation`
- `contradiction_type`
- `explanation`
- `dimension_comparison`
- `model_role`

## 幂等设计

- 唯一键建议：`(run_id, min(claim_a_id, claim_b_id), max(claim_a_id, claim_b_id))`
- 相同 claim 对重跑覆盖旧关系判断

## 失败处理与恢复

- L2 无法判断：必须记录 `cannot_judge` 或等价失败轨迹，不得把未完成判断写成 `INDEPENDENT`
- 某批 pair 失败：允许局部重试，不得把整轮关系层置空

## 下游消费者

- `ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)
- `ClaimRelationBuild + FeedbackOrchestration` → [ClaimRelationBuild-feedback-orchestration.md](./ClaimRelationBuild-feedback-orchestration.md)
- `ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](../ReportAssemble/ReportAssemble-claim-cluster-building.md)
- `ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](../ReportAssemble/ReportAssemble-controversy-report-writing.md)

## 质量要求

- 不能把高相似、实则矛盾的 pair 粗暴判成 AGREE
- explanation 必须可读、可复核，不是模板废话
- 若 cross-paper relation 数量降到几乎没有跨论文边，应视为关系构建失败并直接阻断

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../LLM_rules.txt`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- 关系唯一键为 `(run_id, claim_a_id, claim_b_id)`，并保持 `claim_a_id < claim_b_id`。
- relation 重判时覆盖 `relation / contradiction_type / explanation / dimension_comparison / model_role`。

## 恢复语义细化

- `final_claims_semantic_deduplication` 向量或候选 pair 集变化后，cross-paper relation 必须整体重判受影响 pair。
- `CrossPaperRelationJudgement` 结果变化会直接使 `ConfidencePropagation/FeedbackOrchestration/ClaimClusterBuilding/ControversyReportWriting` 失效。


