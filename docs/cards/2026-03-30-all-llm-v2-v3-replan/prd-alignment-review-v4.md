# PRD Alignment Review v4 — draft plan

## 0. 结论

- review_scope: `draft`
- reviewed_card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v2.md`
- selected_option: `Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- alignment_status: `draft_artifacts_align_to_authority_stack_pending_fresh_scope_draft_audit_confirmation`
- can_advance_phase_candidate: `true_if_latest_scope_draft_audit_confirms`
- honesty_status: `pass`（明确声明尚未实现）

## 1. 直读依据

### 1.1 PRD / authority

- `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`

### 1.2 当前 card-dir 连续性产物

- `architecture-scan-v1.md`
- `architecture-review-v1.md`
- `card-v1.md`
- `prd-alignment-review-v3.md`
- `optimality-review-v3.md`
- `artifacts/repo-map.json`
- `artifacts/dependency-map.json`
- `artifacts/affected-files.json`
- `artifacts/prd-audit-result.json`

### 1.3 本次 draft 新产物

- `card-v2.md`
- `artifacts/validation-targets.json`
- `git-management-v1.md`

## 2. 对齐 PRD 的关键判断

### 2.1 architecturePRD-v2 对齐

draft 已显式按 `Phase0 -> 1A -> 1B -> 1C -> 1D -> 2 -> 3` 输出迁移顺序，并写出：

1. Phase0 从 file assembler 迁为 `0A/0B/0C/0D/0E` DB-first decomposition。
2. Phase1 不再允许单 bundle authority，而是明确落 `raw_claims / clusters / recalls / merged_claims / review_results / final_claims`。
3. Phase2 以 final-claim graph 为输入。
4. Phase3 明确补齐 `review_report / final_output`。

### 2.2 StorgePRD-v1 对齐

draft 已显式写出：

1. PostgreSQL 是唯一业务 SoT。
2. JSON 只允许做 DB snapshot projection。
3. `DB commit -> SELECT -> dump JSON` 是唯一合法 snapshot policy。
4. runner / resume 要以 DB status 驱动。
5. pgvector 是 Phase1B / 1D 的正式 ANN substrate。

### 2.3 quality-v3 对齐

draft 已把正式目标从旧 extraction/graph/report 面，提升到：

- `FinalClaims`
- `Evidences`
- `Entities`
- `cross_paper_relations`
- `comparison_matrix`
- `controversy_report`
- `review_report`
- `final_output`

并显式区分：

- execute 可证明什么
- formal test 才能证明什么
- 在真实 PostgreSQL/pgvector/final outputs 出现前仍然 blocked 的是什么

## 3. 与 human acceptance contract 的一致性

| contract hard gate | draft 对应情况 |
|---|---|
| PostgreSQL 必须是 SoT | 已作为全局 cutover 约束写入 card-v2 与 validation targets |
| pgvector 必须存在 | 已作为 Stage C 与 blocked gate 写入 |
| 1A/1B/1C/1D 必须完整存在 | 已作为 Stage E 正式迁移主轴 |
| final outputs 必须完整存在 | 已作为 Stage G 与 formal-test-only target 写入 |
| FinalClaim 可溯源与 source_papers 正确 | 已明确列入 formal-test-only 质量证明，不被 execute/replay 冒充 |

## 4. 当前仍需高怀疑的点

1. draft 只证明计划已成形，不证明实现已可运行。
2. repo 顶层 docs 尚未真的改写；当前只是明确了执行顺序与内容。
3. DB / pgvector / final outputs 仍无真实运行证据。
4. 真实 CLI 命令中，新增 DB/runner/phase1a~1d/phase2/phase3 命令需在 execute 中按实际实现补齐。

## 5. 结论

**本次 draft 产物已对齐 PRD 约束，并保持对“尚未实现”的诚实描述。**

只要最新 `scope=draft` 审计确认 `artifacts/prd-audit-result.json` 允许推进，本卡即可作为 `plan_locked review only` 的正式输入。
