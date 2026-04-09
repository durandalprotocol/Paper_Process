# Architecture Review v1

## 0. 结论

- review stage: `feature_arch_review`
- reviewed card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- verdict: `APPROVED FOR DRAFT`
- approved option: `Option M2 — Staged hybrid migration to DB-first all-LLM architecture`

## 1. 本次 review 实际依据

- `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/prd-alignment-review-v2.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/optimality-review-v2.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/prd-audit-result.json`

## 2. review 判断

1. 新 authority stack 已实质改变目标系统，不再是旧 file-first quality-upgrade 卡的延续。
2. `Option M2` 正确认定本轮属于 **DB-first + pgvector + Phase1A/1B/1C/1D + FinalClaims/review_report/final_output** 的 staged hybrid migration。
3. 该选项比 file-first incremental patch 更诚实，也比 clean-slate replatform 更符合当前仓库资产复用现实。

## 3. review 通过边界

本次通过只允许推进到 `feature_plan_draft`，不允许误读为：

- `PLAN_LOCKED`
- execute readiness
- test readiness
- quality-v3 已被真实证明

## 4. draft 必带要求

进入 draft 后必须至少完成：

1. 明确 migration sequencing，覆盖 DB foundation / migrations / repositories / snapshot inversion / pgvector / runner cutover / Phase1A/1B/1C/1D / Phase2 / Phase3 / final outputs。
2. 产出 `artifacts/validation-targets.json`。
3. 产出 `git-management-vN.md`。
4. 切出 docs / contracts / runtime pointer 的 authority reset 与 cutover 约束。
5. 明确 transitional dual-write / snapshot policy / DB-first cutover boundary。
6. 明确 execute 与 formal test 的真实验证边界，禁止把 replay 当最终结论。

## 5. scope 锁定

本轮 draft 必须围绕以下范围展开：

- PostgreSQL 作为 Single Source of Truth
- JSON 从 runtime authority 反转为 DB snapshot projection
- pgvector 作为 ANN substrate
- Phase1A / 1B / 1C / 1D 完整链路
- FinalClaims / Evidences / Entities / review_report / final_output 合同面
- Phase2 / Phase3 围绕 final-claim graph 的重构

同时，draft 不应退化为无边界 broad rewrite；需保持 staged migration 约束。
