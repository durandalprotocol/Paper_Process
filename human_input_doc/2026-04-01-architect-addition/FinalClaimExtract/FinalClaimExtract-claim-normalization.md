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

## 模型 / 并发

- 模型：L1 为基础规范化，L2 处理复杂歧义
- 并发：merged claim 级并行
- 依赖：`FinalClaimExtract + MergeRefinement` → [FinalClaimExtract-merge-refinement.md](./FinalClaimExtract-merge-refinement.md)，`FinalClaimExtract + WideRecall` → [FinalClaimExtract-wide-recall.md](./FinalClaimExtract-wide-recall.md)

## 输入对象

- `MergedClaims[]`
- `Entities[]`
- 受控枚举配置（claim_type / direction / sig_flag / evidence_level / study_design）

## 核心任务

1. 统一 claim_type 枚举
2. 统一 direction / sig_flag
3. 标注 evidence_level / study_design（如需要）
4. 对实体做 canonical normalization
5. 建立或更新 `EntityRegistry` 思维模型（若 DB 里以实体表承担）

## 输出对象

### NormalizedClaims[]

```text
{ normalized_claim_id, run_id,
  merged_claim_id,
  normalized_claim_text,
  claim_type,
  direction,
  sig_flag,
  evidence_level,
  study_design,
  normalized_entity_refs: [],
  quality_flags: [] }
```

## 数据流

```text
MergedClaims[] + Entities[]
  -> enum normalization
  -> entity normalization
  -> NormalizedClaims[]
```

## 数据库写入

### 主表
- `normalized_claims`
- `entities`（更新 canonical_name / normalized markers）

### 建议关键列
- `normalized_claims(normalized_claim_id, run_id, merged_claim_id, normalized_claim_text, claim_type, direction, sig_flag, evidence_level, study_design, normalized_entity_refs)`

## 幂等设计

- 唯一键建议：`(run_id, merged_claim_id)`
- 重跑 `ClaimNormalization` 时覆盖 normalized claim 结果，不修改上游 merged claim 历史
- 实体规范化建议保留 `surface_form` 与 `canonical_name` 双字段，避免覆盖丢失原始信息

## 失败处理与恢复

- 枚举无法判断：允许落 `unknown` 或保守默认，但必须打 `normalization_uncertain`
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

### normalized_claims
```text
normalized_claims
  normalized_claim_id UUID PK
  run_id UUID FK -> runs
  merged_claim_id UUID FK -> merged_claims
  claim_text TEXT
  claim_type claim_type
  direction claim_direction
  strength evidence_strength
  sig_flag sig_flag
  evidence_level evidence_level
  study_design study_design
  exact_quote TEXT
  drugs TEXT[]
  outcomes TEXT[]
  populations TEXT[]
  source_papers UUID[]
  l1_raw_claim_ids UUID[]
  conflict_notes TEXT[]
  validation_notes TEXT
  split_from UUID FK -> normalized_claims
  split_siblings UUID[]
  normalization_uncertain BOOLEAN
```

### 规范化日志与实体注册
```text
normalization_log
  normalized_claim_id UUID FK
  field TEXT
  before_value TEXT
  after_value TEXT
  reason TEXT

atomization_log
  parent_claim_id UUID FK -> merged_claims
  child_claim_ids UUID[]
  split_reason TEXT

entity_registry
  registry_id UUID PK
  run_id UUID FK
  canonical_name TEXT
  entity_type entity_type
  UNIQUE (run_id, canonical_name, entity_type)

entity_aliases
  registry_id UUID FK -> entity_registry
  alias TEXT
  UNIQUE (registry_id, alias)

entity_registry_claims
  registry_id UUID FK -> entity_registry
  normalized_claim_id UUID FK -> normalized_claims
  UNIQUE (registry_id, normalized_claim_id)
```

## 幂等键细化

- `normalized_claims`: `(run_id, merged_claim_id)` 作为主规范化映射；若发生 atomization，则 child claim 使用新的 `normalized_claim_id`，并通过 `split_from` 追踪。
- `entity_registry`: `(run_id, canonical_name, entity_type)`。
- `entity_registry_claims`: `(registry_id, normalized_claim_id)`。

## 恢复语义细化

- 一旦 normalization 规则更新，应重跑受影响 merged_claim 的全部 `normalized_claims + normalization_log + entity_registry_claims`。
- atomization 变化会使 ReviewApplication review 目标集合变化，因此必须使 review 层失效。
