# Optimality Review v10 — G1 db-foundation self-review

## 0. Scope

- review_scope: `execute`
- execute group: `G1 db-foundation`

## 1. 为什么这仍是当前阶段最优实现

1. 在不偷跑 G2 runner cutover 的前提下，G1 最优实现不是空谈计划，而是先把 migration entrypoint、DB safety/config、repository surfaces、snapshot projection helpers 做成真实仓库资产。
2. 当前实现故意把 pgvector、live DB writes、business phase tables 保持为 future work，从而避免把“foundation scaffold”伪装成“architecture already migrated”。
3. 通过新增 schema validation 与真实 CLI commands，G1 已从“文档口头约束”提升为“可执行、可验证、可回归的 substrate”。
4. docs 同步更新保持了 truthfulness：既承认 G1 已存在，也明确说明 runner/business-path authority 尚未 cut over。

## 2. 为什么没有 broaden 到非当前组

1. 没有改动 Phase0/1/2/3 业务逻辑写路径。
2. 没有把 `run_manifest.py` 改成 DB-driven runner，仅增加 snapshot-role helper 常量与 metadata helper。
3. 没有启用 pgvector extension、没有实现 ANN query、没有声明 final outputs ready。

## 3. 当前最优实现结论

- optimality_status: `g1_foundation_is_real_and_truthful_without_g2_broadening`
- remaining_gap: `real DB apply/connect, runner cutover, and business phase migrations remain future optimal steps`
- can_advance_phase: `pending_execute_audit`
