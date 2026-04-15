---
id: FinalClaimExtract_claim_normalization
label: 论点规范化
order: 403
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: ClaimNormalization
---

# FinalClaimExtract + ClaimNormalization

## 模块定位

`ClaimNormalization` 负责把 `MergeRefinement` 的中间 claim 层和实体层规范化到统一枚举、统一表述、统一实体注册形式，减少后续 review / graph / report 的结构漂移。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；claim 正文统一使用 `claim_text`，实体-claim 关联统一使用 `registry_id / normalized_claim_id`。

## 模型 / 并发

- 模型：L1 为基础规范化，L2 处理复杂歧义
- L1 默认并发：128
- L2 默认并发：64
- 并发：merged claim 级并行
- 依赖：`FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)，`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)

## 输入对象

- `merged_claims_merge_refinement[]`
- `entity_mentions_wide_recall[]`
- 受控枚举配置（claim_type / direction / sig_flag / evidence_level / study_design）

## 核心任务

1. 统一 claim_type 枚举
2. 统一 direction / sig_flag
3. 标注 evidence_level / study_design（如需要）
4. 对实体做 canonical normalization
5. 建立或更新正式 `entity_registry_claim_normalization`

## 输出对象

### normalized_claims_claim_normalization[]

```text
{ normalized_claim_id, run_id,
  merged_claim_id,
  claim_text,
  claim_type,
  direction,
  strength,
  sig_flag,
  evidence_level,
  study_design,
  exact_quote,
  drugs: [],
  outcomes: [],
  populations: [],
  source_papers: [],
  conflict_notes: [],
  validation_notes: [],
  normalization_uncertain }
```

### entity_registry_claim_normalization[]

```text
{ registry_id, run_id,
  canonical_name,
  entity_type }
```

### entity_registry_claim_links_claim_normalization[]

```text
{
  registry_id,
  normalized_claim_id,
}
```

## 数据流

```text
merged_claims_merge_refinement[] + entity_mentions_wide_recall[]
  -> enum normalization
  -> entity normalization
  -> normalized_claims_claim_normalization[]
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `normalized_claims_claim_normalization`
- `entity_registry_claim_normalization`
- `entity_registry_claim_links_claim_normalization`

### 建议关键列
- `normalized_claims_claim_normalization(normalized_claim_id, run_id, merged_claim_id, claim_text, claim_type, direction, strength, sig_flag, evidence_level, study_design, exact_quote, normalization_uncertain)`

## 幂等设计

- 唯一键建议：`(run_id, merged_claim_id)`
- 重跑 `ClaimNormalization` 时覆盖 normalized claim 结果，不修改上游 merged claim 历史
- 实体规范化建议保留 `surface_form` 与 `canonical_name` 双字段，避免覆盖丢失原始信息
- `ClaimNormalization` 是正式实体注册层的唯一生产者

## 失败处理与恢复

- 枚举无法判断：允许落 `unknown`，并显式打 `normalization_uncertain`；不得写入带默认猜测的规范化值
- 实体规范化失败：保留原 surface 实体，不得硬并到错误 canonical entity

## 下游消费者

- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)
- `ClaimRelationBuild + GraphConstruction` → [ClaimRelationBuild-graph-construction.md](../ClaimRelationBuild/ClaimRelationBuild-graph-construction.md)

## 质量要求

- 枚举必须稳定可控，不能任由模型发散
- entity canonicalization 不能误并不同药物/结局/人群
- 规范化后文本不能丢掉关键限定条件

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../20260328-quality_/20260328-quality-v4.md`

## 数据库细化

- 该模块涉及的正式 PSQL 表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。
- 本文不再重复展开 schema 细节，避免与统一 registry 发生漂移。

## 幂等键细化

- `normalized_claims_claim_normalization`: `(run_id, merged_claim_id)` 作为主规范化映射；若发生 atomization，则 child claim 使用新的 `normalized_claim_id`，并通过 `split_from` 追踪。
- `entity_registry_claim_normalization`: `(run_id, canonical_name, entity_type)`。
- `entity_registry_claim_links_claim_normalization`: `(registry_id, normalized_claim_id)`。

## 恢复语义细化

- 一旦 normalization 规则更新，应重跑受影响 merged_claim 的全部 `normalized_claims_claim_normalization + normalization_log_claim_normalization + entity_registry_claim_links_claim_normalization`。
- atomization 变化会使 ReviewApplication review 目标集合变化，因此必须使 review 层失效。

