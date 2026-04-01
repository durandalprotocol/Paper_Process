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

`CrossPaperRelationJudgement` 负责把不同论文中的 final claim 对做跨论文关系判定，输出 AGREE / CONTRADICT / REFINE / INDEPENDENT。这一层是系统跨论文价值的核心。

## 模型 / 并发

- 初筛：embedding / ANN / 规则
- 精判：L2
- 并发：claim pair 级并行
- 依赖：`ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild-graph-construction.md)，`FinalClaimExtract + EmbeddingClusterRecall` → [FinalClaimExtract-embedding-cluster-recall.md](../FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md)

## 输入对象

- `GraphNodes[]` / `GraphEdges[]`
- active `FinalClaims[]`
- `claim_vectors`
- cross-paper candidate pairs

## 核心任务

1. 用向量与阈值做候选对初筛
2. 过滤明显无关 pair
3. 对边界 pair 调用 L2 做精判
4. 输出 relation type、解释与置信度
5. 为 contradiction 类型附加后续深挖提示

## 输出对象

### CrossPaperRelations[]

```text
{ relation_id, run_id,
  final_claim_a,
  final_claim_b,
  relation_type,
  explanation,
  confidence,
  quality_flags: [] }
```

## 数据流

```text
FinalClaims + claim_vectors + graph context
  -> candidate pair generation
  -> L2 semantic relation judgment
  -> CrossPaperRelations[]
```

## 数据库写入

### 主表
- `cross_paper_relations`

### 建议关键列
- `relation_id`
- `run_id`
- `final_claim_a`
- `final_claim_b`
- `relation_type`
- `explanation`
- `confidence`
- `quality_flags`

## 幂等设计

- 唯一键建议：`(run_id, min(final_claim_a, final_claim_b), max(final_claim_a, final_claim_b))`
- 相同 claim 对重跑覆盖旧关系判断

## 失败处理与恢复

- L2 无法判断：允许落 `INDEPENDENT` 之前必须有不确定标记，不可静默保守化
- 某批 pair 失败：允许局部重试，不得把整轮关系层置空

## 下游消费者

- `ClaimRelationBuild + ConfidencePropagation` → [ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild-confidence-propagation.md)
- `ClaimRelationBuild + FeedbackOrchestration` → [ClaimRelationBuild-feedback-orchestration.md](./ClaimRelationBuild-feedback-orchestration.md)
- `ReportAssemble + ClaimClusterBuilding` → [ReportAssemble-claim-cluster-building.md](../ReportAssemble/ReportAssemble-claim-cluster-building.md)
- `ReportAssemble + ControversyReportWriting` → [ReportAssemble-controversy-report-writing.md](../ReportAssemble/ReportAssemble-controversy-report-writing.md)

## 质量要求

- 不能把高相似、实则矛盾的 pair 粗暴判成 AGREE
- explanation 必须可读、可复核，不是模板废话
- cross-paper relation 数量不能退化到几乎没有跨论文边

## authority 来源

- `../../architecturePRD.md`
- `../../20260328-quality_/architecturePRD-v3.md`
- `../../LLM_rules.txt`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

### cross_paper_relations
```text
cross_paper_relations
  relation_id UUID PK
  run_id UUID FK -> runs
  claim_a_id UUID FK -> final_claims
  claim_b_id UUID FK -> final_claims
  relation cross_paper_relation
  contradiction_type contradiction_type
  explanation TEXT
  dimension_comparison JSONB
  model_role TEXT
  CHECK (claim_a_id < claim_b_id)
```

## 幂等键细化

- 关系唯一键为 `(run_id, claim_a_id, claim_b_id)`，并保持 `claim_a_id < claim_b_id`。
- relation 重判时覆盖 `relation / contradiction_type / explanation / dimension_comparison / model_role`。

## 恢复语义细化

- final claim 向量或候选 pair 集变化后，cross-paper relation 必须整体重判受影响 pair。
- `CrossPaperRelationJudgement` 结果变化会直接使 `ConfidencePropagation/FeedbackOrchestration/ClaimClusterBuilding/ControversyReportWriting` 失效。
