# Card v1 — All-LLM v2/v3 Replan (scan shell)

## 0. 卡片元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| phase | `feature_arch_scan` |
| mode | `scan` |
| card_dir | `docs/cards/2026-03-30-all-llm-v2-v3-replan` |
| card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md` |
| selected_option | `pending_review` |
| recommended_option | `Option M2 — Staged hybrid migration to DB-first all-LLM architecture` |
| PLAN_LOCKED | `false` |

## 1. 上游 authority

1. `human_input_doc/20260328-quality_/architecturePRD-v2.md`
2. `human_input_doc/20260328-quality_/20260328-quality-v3.md`
3. `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`

旧 `docs/cards/2026-03-29-phase0-2-quality-upgrade/*` 仅作为 diagnostic history，非 binding architecture。

## 2. scan 结论摘要

本轮不是旧 file-first pipeline 的增量补丁，而是围绕新 authority stack 的 **DB-first 全 LLM 多阶段重规划**。当前代码库可复用 CLI / validators / logs / corpus / docs-first workflow，但主架构与 authority 的关键差距包括：

- 缺 PostgreSQL SoT / pgvector / DB repositories / migrations
- 缺 Phase1A/1B/1C/1D 与 `FinalClaims + ReviewNotes`
- 当前 JSON 是 runtime authority，而新 authority 要求 JSON 只是 DB snapshot
- 当前输出合同不足以承接 quality-v3 的 FinalClaims/Evidences/Entities/final outputs 验收

## 3. 当前阶段最优实现（最优实现）

当前阶段最优实现不是 telemetry overlay，也不是 clean-slate replatform，而是：

**`Option M2 — Staged hybrid migration to DB-first all-LLM architecture`**

理由：它既能实质对齐新 authority，又保留现有 repo 的可复用资产，并把 architectural replan 落成 staged migration，而不是无边界 broad rewrite。

## 4. scan-only 边界

- 本卡当前为 **scan shell**，不构成 plan lock
- 本卡不宣布 execute/test readiness
- 本卡只为后续 `feature_arch_review` 提供正式输入

## 5. 正式 scan 产物

- `architecture-scan-v1.md`
- `prd-alignment-review-v1.md`
- `optimality-review-v1.md`
- `artifacts/repo-map.json`
- `artifacts/dependency-map.json`
- `artifacts/affected-files.json`
- `artifacts/human-acceptance-contract.json`
- `artifacts/prd-audit-result.json`（由 `scope=scan` 审计回写）

## 6. 下一步（非锁定）

1. 进入 `feature_arch_review`
2. 显式确认是否采用 `Option M2`
3. review 通过后，进入 draft 再拆 migration phases / validation targets / git strategy

## 7. 说明

**scan does not lock the plan**。`PLAN_LOCKED=false`。
