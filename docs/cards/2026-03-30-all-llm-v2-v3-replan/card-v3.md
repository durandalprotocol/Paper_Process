# Card v3 — All-LLM v2/v3 Replan (locked execute authority sync)

## 0. 卡片元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| phase | `replay_locked` |
| mode | `locked_execute_authority` |
| card_dir | `docs/cards/2026-03-30-all-llm-v2-v3-replan` |
| card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md` |
| previous_card | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v2.md` |
| architecture_selected | `true` |
| selected_option | `Option M2 — Staged hybrid migration to DB-first all-LLM architecture` |
| implementation_state | `locked plan only; no business code changes implemented yet` |
| PLAN_LOCKED | `true` |
| REPLAY_LOCKED | `true` |
| control_plane_truth_source | `.opencode/runtime/current-phase.json` |
| control_plane_truth_summary | `plan_locked=true, replay_locked=true, phase=replay_locked` |
| sync_purpose | `把已由主 agent 做出的锁定决定正式同步到最新 card body，供 execute 读取` |

## 1. 同步目的与边界

1. 本卡不引入新架构决策，不改变 `Option M2` scope。
2. 本卡不声明任何 execute 成功、测试通过或 release readiness。
3. 本卡的作用仅是把已存在于 control-plane 与当前 card 目录证据链中的锁定事实，正式写入最新 card body。

## 2. 继承的 authority stack

### 2.1 Binding authorities

1. `human_input_doc/20260328-quality_/architecturePRD-v2.md`
2. `human_input_doc/20260328-quality_/20260328-quality-v3.md`
3. `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
4. `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`

### 2.2 继承并继续有效的正式产物

- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v2.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/agent-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/agent-review-v2.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/prd-audit-result.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-plan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-sources-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-report-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/regression-profile.json`

### 2.3 范围继承声明

`card-v2.md` 中定义的目标、scope in/out、PRD 对齐、最优实现、迁移 sequencing、execute/formal-test 边界、replay 输入、validation targets、Git 分组与回退策略，全部继续生效；本卡只把其 authority 状态从 draft 同步为 locked execute authority。

## 3. 已同步的锁定事实

### 3.1 来自 control-plane 的既有事实

已读取 `.opencode/runtime/current-phase.json`，其中当前真值为：

- `workflow=feature_change`
- `phase=replay_locked`
- `selected_option=Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- `plan_locked=true`
- `replay_locked=true`
- `replay_card_path=docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-plan-v1.md`
- `regression_profile_path=docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/regression-profile.json`

### 3.2 来自当前 card 目录的既有支持证据

1. `architecture-review-v1.md` 已批准 `Option M2` 进入 draft。
2. `artifacts/prd-audit-result.json` 已给出 `review_scope=draft` 且 `can_advance_phase=true`，结论为 `plan_locked review only`。
3. `agent-review-v1.md` 已确认 draft 可进入 `plan_locked` review only。
4. `replay-plan-v1.md`、`replay-sources-v1.md`、`replay-report-v1.md`、`artifacts/regression-profile.json` 已形成 replay 资产链。
5. `agent-review-v2.md` 已确认 replay 产物足以支撑 `replay_locked` 审查，并明确其结论不等于 execute/test/release 成功。

### 3.3 正式锁定结论

基于上述既有证据链，本卡正式同步以下状态为最新 card body 真值：

- `PLAN_LOCKED=true`
- `REPLAY_LOCKED=true`
- 本卡是 **execute authority**，不是 fresh draft。

## 4. execute authority 约束

1. execute 必须仍严格按 `Option M2` 与 `card-v2.md` 已定义的迁移顺序推进。
2. execute 必须读取并遵守：`git-management-v1.md`、`artifacts/validation-targets.json`、`replay-plan-v1.md`、`artifacts/regression-profile.json`、`artifacts/human-acceptance-contract.json`。
3. execute 仍不得把 replay 当 formal test 结论。
4. execute 仍不得把“locked”误读为“已实现”或“已通过测试”。

## 5. 诚实边界

1. 当前仍 **没有** 业务代码实现证据。
2. 当前仍 **没有** 真实 PostgreSQL / pgvector / FinalClaims / review_report / final_output 已实现结论。
3. 当前仍 **没有** execute success、test pass、release readiness 结论。
4. 本卡只修复“最新 formal card body 仍停留在 draft/unlocked 文案”这一同步问题。

## 6. 当前最新 authority 指针

当前 card 目录内应把以下文件视为与本卡配套的最新直接 authority/pointer 产物：

- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-plan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-sources-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-report-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/regression-profile.json`

## 7. 同步结果

- 最新 card 已从 `draft` 同步为 `locked execute authority`。
- `Option M2` scope 未变化。
- 尚未产生任何实现/测试成功声称。
