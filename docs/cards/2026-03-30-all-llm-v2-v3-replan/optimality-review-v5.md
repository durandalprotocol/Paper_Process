# Optimality Review v5 — hard supervision draft audit

## 0. 结论

- review_scope: `draft`
- optimality_status: `option_m2_still_optimal_but_draft_not_lock_ready`
- can_advance_phase: `false`

## 1. 为什么 M2 仍然是最优实现

1. 它仍是唯一同时承认 PostgreSQL SoT、pgvector、Phase1A/1B/1C/1D、FinalClaims/review_report/final_output 的现实迁移路线。
2. 它仍优于 file-first incremental patch，也优于无必要的 clean-slate 重建。

## 2. 为什么现在仍不允许推进

最优方案不等于当前 draft 已达到 lock-ready。

当前问题不是选项错误，而是**选中的 M2 没有被单一一致的正式迁移顺序表达出来**：

- `card-v2.md` / `validation-targets.json` 让 runner-resume 更像后置 cutover；
- `git-management-v1.md` 却把 runner-resume 当成早期 G2 基础组。

这会把“最优实现”退化成“执行时再临场决定顺序”，不符合 hard-supervision 对 lock-ready draft 的要求。

## 3. 必须加强的最优实现约束

1. 统一 runner/resume 与 phase cutovers 的真实顺序。
2. 让 git 分组、validation targets、card stage sequencing 三者完全同构。
3. 明确 dual-write 何时开始、何时移除、与 runner cutover 的先后关系。

## 4. 结论

M2 仍是当前阶段最优方案；但在顺序冲突未消除前，不能把这份 draft 当作 `plan_locked review only` 的充分输入。
