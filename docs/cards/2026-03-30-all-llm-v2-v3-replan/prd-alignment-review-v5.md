# PRD Alignment Review v5 — hard supervision draft audit

## 0. 结论

- review_scope: `draft`
- reviewed_card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v2.md`
- alignment_status: `blocked_for_plan_locked_review`
- can_advance_phase: `false`
- why_blocked: `核心迁移顺序在 card-v2 / validation-targets.json / git-management-v1.md 之间不一致，尤其 runner/resume cutover 的先后顺序互相冲突，导致 execute 分组、回退点与 replay/execute/test bridging 失去单一正式依据。`

## 1. 已直读 authority

- `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- `.opencode/runtime/current-phase.json`

## 2. 已直读 draft 正式产物

- `architecture-scan-v1.md`
- `architecture-review-v1.md`
- `card-v2.md`
- `git-management-v1.md`
- `artifacts/validation-targets.json`
- `artifacts/repo-map.json`
- `artifacts/dependency-map.json`
- `artifacts/affected-files.json`
- 以及现有 `artifacts/prd-audit-result.json`

## 3. 通过项

1. draft 明确声明 `implementation_state = draft only; no business code changes implemented yet`，且仓库中确无 `migrations/*`、`paper_claim_graph/db/*`、`phase1a/*`、`phase1b/*`、`phase1c/*`、`phase1d/*` 正式落地产物，诚实性通过。
2. draft 已明确区分 `execute-scope proof`、`formal-test-only proof`、`blocked until real`，没有把 replay 或未实现能力冒充最终验证。
3. Option M2 的目标链路已被正式写出：docs reset、DB foundation、pgvector、Phase0、Phase1A/1B/1C/1D、Phase2、Phase3、dual-write policy 均有落点。
4. `validation-targets.json` 与 `git-management-v1.md` 都承认：真实 PostgreSQL / pgvector / FinalClaims / final_output 仍未出现前，不能给 release 或 formal-quality 结论。

## 4. 阻断项

### 4.1 迁移顺序在正式产物之间互相冲突

直接证据：

- `card-v2.md` 把 `runner / resume / cutover strategy` 放在 `Stage H`，位于 Phase3 之后。
- `artifacts/validation-targets.json` 的 `migration_order` 也把 `runner-resume-cutover` 放在 Phase3 之后。
- 但 `git-management-v1.md` 把 `G2 runner-and-resume-cutover` 放在 `G3 phase0-db-first`、`G4 phase1a-1b`、`G5 phase1c-1d`、`G6 phase2`、`G7 phase3` 之前。

为什么这会阻断 draft -> plan_locked review：

1. runner/resume 是 `StorgePRD-v1` 的核心权威面，不是可随意前后互换的辅助项。
2. 若 execute 按 `git-management-v1.md` 先切 runner，再按 `card-v2.md` / `validation-targets.json` 视 runner 为后置 cutover，则提交分组、最小相关回归、回退点会指向两套不同架构路径。
3. replay_build、execute、test 都需要依赖 locked card 与 validation-targets 的单一正式时序；当前时序不是单一的，因此不能安全进入 `plan_locked` 审核。

必须加强：

- 统一 `card-v2.md`、`artifacts/validation-targets.json`、`git-management-v1.md` 的迁移顺序；明确 runner/resume 到底是早期基座切换，还是最终 hard cutover。
- 若选择“早切 runner”，则 card 与 validation-targets 必须同步改写，并说明各 phase 如何在 DB-progress runner 下逐步接管。
- 若选择“晚切 runner”，则 git-management 的 G2/G3~G8 分组必须重排，并重写对应最小相关回归与回退点。

## 5. 非阻断问题

1. `validation-targets.json` 对 DB foundation 与 phase cutovers 的真实命令仍为空数组；诚实，但 execute 前必须补成真实非交互命令。
2. repo 顶层 `README.md` / `docs/contracts.md` 仍停留在旧 authority；这不阻断 draft 审查本身，但 execute 前必须优先完成 docs reset。
3. `card-v2.md` 的 Stage A docs reset 列表未显式点名 `docs/workflows.md`，而 `validation-targets.json` 已点名；建议统一。

## 6. 结论

当前 draft 已经足够接近 `plan_locked review only` 输入，但**还不能通过**。

阻断原因不是“尚未实现”——draft 本来就不要求已实现；真正阻断点是：**正式迁移顺序在关键原始产物之间不一致，导致 execute/replay/test bridging 没有单一可审计依据。**
