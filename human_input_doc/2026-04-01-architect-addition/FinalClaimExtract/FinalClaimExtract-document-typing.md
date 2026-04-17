---
id: FinalClaimExtract_document_typing
label: 文档类型判定
order: 400
branch: a
execution_slot: 400a
parent_id: FinalClaimExtract
stage_type: module
main_semantic: FinalClaimExtract
sub_semantic: DocumentTyping
---

# FinalClaimExtract + DocumentTyping

## 模块定位

`DocumentTyping` 是 FinalClaimExtract 的论文级语义定界模块。它负责先判断当前 paper 被当作什么类型文档消费，并产出 `paper_profiles_document_typing`，为后续 final release gate 提供**论文级约束**，而不是直接替代 claim 级 review 裁决。

本文中的共享字段主名统一以 [共享语义契约](../shared-semantics.md) 为准；`paper_genre / paper_primary_evidence_mode / allowed_final_claim_roles / background_claim_policy` 的正式字段口径与下游消费边界以本文为 SSOT。

## 模型 / 并发

- 模型：L2
- L2 默认并发：32
- 并发：paper 级并行
- 依赖：`PaperIntake + ContentAcquisition`、`StructuredPreprocess + ChunkFusion`

## 输入对象

- `papers_paper_retrieval[]`
- `paper_contents_content_acquisition[]`
- `fused_chunks_chunk_fusion[]`

## 模块边界

本模块负责：

- 判定当前 paper 的 `paper_genre`
- 判定当前 paper 的 `paper_primary_evidence_mode`
- 给出允许进入 authoritative final 的 `allowed_final_claim_roles`
- 给出背景/引文类 claim 的 `background_claim_policy`
- 产出解释性 `typing_confidence / typing_notes`

本模块不负责：

- 对单条 claim 做 `pass / revise / reject`
- 直接裁决某条 claim 是否进入 `final_claims_semantic_deduplication`
- 替代 `ReviewApplication` 的 final/context gate

## 核心任务

1. 综合标题、摘要、全文结构与 chunk 证据判断论文类型
2. 区分 trial / original study / review / guideline / commentary 等论文级语义边界
3. 给出当前 paper 允许进入 final 的 claim role 范围
4. 明确背景、外部文献总结、guideline recommendation 的默认处理策略
5. 产出可供审核复核的 typing 说明

## 输出对象

### paper_profiles_document_typing[]

```text
{ paper_profile_id, run_id, paper_id,
  paper_genre,
  paper_primary_evidence_mode,
  allowed_final_claim_roles: [],
  background_claim_policy,
  typing_confidence,
  typing_notes: [] }
```

- `typing_confidence / typing_notes` 只承担解释与复核支持职责，不直接替代 downstream gate checks。
- `allowed_final_claim_roles` 是论文级允许集合；单条 claim 是否真正可放行，仍需结合 `claim_role / source_scope / evidence / warning_signals` 由 `ReviewApplication` 裁决。

## 数据流

```text
papers_paper_retrieval[] + paper_contents_content_acquisition[] + fused_chunks_chunk_fusion[]
  -> DocumentTyping
  -> paper_profiles_document_typing[]
  -> ReviewApplication
  -> final/context 分流与后续 report 消费
```

## 数据库写入

正式对象主名、对象归属与生命周期统一以 [对象周期表](../object-lifecycle-table.md) 为准；数据库落库表、字段、类型、约束、JSONB 承载与审计字段统一以 [PSQL Schema Registry](../PSQL-Schema-Registry.md) 为准。以下仅保留本模块的写入范围、状态回写、幂等与恢复语义。

### 主表
- `paper_profiles_document_typing`

### 建议关键列
- `paper_profiles_document_typing(paper_profile_id, run_id, paper_id, paper_genre, paper_primary_evidence_mode, allowed_final_claim_roles, background_claim_policy, typing_confidence, typing_notes)`

## 幂等设计

- 唯一键：`(run_id, paper_id)`
- 同一 `run_id` 下不得为同一 paper 并存多个 active profile
- 若 `paper_genre` 或 `paper_primary_evidence_mode` 判断规则改变，应以 paper 级整体重算覆盖旧 profile，而不是只局部改某个下游 claim

## 失败处理与恢复

- 全文缺失但有摘要时，可以产出低置信 `paper_profiles_document_typing`，但必须在 `typing_notes` 中明确说明依据受限
- 若无法稳定区分 review / guideline / commentary 边界，必须显式记录不确定性，不得把不确定解释伪装成确定 genre
- 本模块失败不得阻止后续问题定位，但 `ReviewApplication` 不得在缺失 paper profile 的情况下静默假定默认 genre

## 下游消费者

- `FinalClaimExtract + ReviewApplication` → [FinalClaimExtract-review-application.md](./FinalClaimExtract-review-application.md)
- `ReportAssemble + FinalReportAssembly` → [ReportAssemble-final-report-assembly.md](../ReportAssemble/ReportAssemble-final-report-assembly.md)

## 质量要求

- paper profile 必须反映整篇 paper 的主导语义，而不是被单个局部句子带偏
- guideline / review / commentary 边界必须保守，不得把背景性总结误当作当前论文 primary finding 放行前提
- typing 输出必须可解释、可复核、可被下游 gate 显式消费

## authority 来源

- `../../20260328-quality_/architecturePRD-v3.md`
- `../../20260328-quality_/StorgePRD-v2.md`
- `../../LLM_rules.txt`
