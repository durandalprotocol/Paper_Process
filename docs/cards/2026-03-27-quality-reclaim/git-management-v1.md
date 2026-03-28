# Git Management v1 — Quality Reclaim

## 0. 关联元信息

| 项目 | 值 |
|------|----|
| card | `docs/cards/2026-03-27-quality-reclaim/card-v3.md` |
| validation targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` |
| PLAN_LOCKED | `true` |
| 当前阶段 | `executing`（控制面以 `.opencode/runtime/current-phase.json` 为准） |
| 本文件用途 | 约束 execute 阶段的提交分组、最小回归、全仓提交规则、提交消息与回退点 |

---

## 1. 提交分组策略

| 组 | 对应切片 | 预期文件范围 | 每组完成后的最小相关真实回归 | 回退点说明 |
|----|----------|--------------|-------------------------------|------------|
| G1 | Slice A — `P0-G05` 签名对齐 | `paper_claim_graph/phase0/chunking.py`、`paper_claim_graph/cli.py`、`docs/validation.md`、相关 card/report | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5` + chunk / coverage 审计脚本 | 若签名解释错误或 coverage 下降，回退到 G1 前 commit |
| G2 | Slice B — telemetry / anti-cheat 合同 | `paper_claim_graph/run_manifest.py`、`schemas/run-manifest.schema.json`、`logs.py`、`docs/logging.md`、`docs/api-spec.md` | 5-paper phase0 + telemetry contract 断言脚本 | 若 schema/manifest 不一致或 telemetry 为空，回退到 G2 前 commit |
| G3 | Slice C — phase0 paper-level 并发 | `paper_claim_graph/cli.py`、相关配置/日志/docs | 5-paper phase0 真跑 + paper concurrency 统计检查 | 若活跃 paper 数没有提升或结果漂移，回退到 G3 前 commit |
| G4 | Slice D — phase1 chunk-level 并发 | `paper_claim_graph/phase1/extract_claims.py`、相关日志/docs | `phase1 --run-id <latest-5paper-run-id>` + chunk concurrency / retry 审计 | 若 chunk 并发未达标或限流失控，回退到 G4 前 commit |
| G5 | Slice E — P0 文档回写 | `README.md`、`ENVIRONMENT.md`、`docs/validation.md`、`docs/logging.md`、`docs/api-spec.md` | 仅在对应实现与字段已落地后回读 docs，一并执行受影响最小真实回归 | 若 docs 与实现不一致，修正文档后重新提交 |
| G6 | Slice F — acceptance ladder / 报告 | `docs/cards/.../execute-report-vN.md`、必要 docs、可能的测试前准备产物 | 5-paper → 10-paper → real 15-paper 阶梯命令 | 若 10/15 paper 不达标，回退到最近稳定提交继续修复 |

原则：每组提交必须是**强相关改动 + 最小真实回归 + 全仓 commit** 的完整闭环。

---

## 2. 全仓提交规则

1. **不允许只 `git add` 不 `git commit`。**
2. 每完成一组强相关改动，必须先做最小相关真实回归，再对**整个当前工作区**执行一次全仓提交。
3. 若工作区出现与当前切片无关的改动，先暂停并由主 agent/用户决策，不得把无关脏改动混入当前提交。
4. 若最小真实回归失败，不得提交该组；必须修复或回退后再继续。
5. formal test 之前的 replay / 高频回归记录只能写进报告，不得替代非 replay 真实测试结论。

---

## 3. 提交消息规则

### 3.1 模板

```text
debug(quality-reclaim): <why-focused summary>
```

### 3.2 示例方向

- `debug(quality-reclaim): align phase0 gate diagnostics before concurrency work`
- `debug(quality-reclaim): add telemetry contracts to prove performance without cheating`
- `debug(quality-reclaim): document acceptance ladder for formal quality reclaim`

### 3.3 每次提交说明必须覆盖

1. 对应切片 / 组号。
2. 提交前摘要（为什么要改）。
3. 最小相关真实回归命令。
4. 回退点说明。

---

## 4. 提交日志占位表（execute 持续回写）

| 组 | 状态 | commit hash | 提交前摘要 | 已执行回归 | 回退点说明 |
|----|------|-------------|------------|------------|------------|
| G1 | 执行中（用户要求本轮不 commit） |  | 对齐历史/当前 `P0-G05` 签名，确认不是 gate 漂移或 coverage 缩减 | 5-paper `phase0` + chunk/coverage 审计 | 回退到本轮修改前工作区快照 |
| G2 | 执行中（用户要求本轮不 commit） |  | 落地 PF-G14 telemetry 与 PF-G16 anti-cheat 字段 | 5-paper `phase0` + telemetry 断言 | 回退到本轮修改前工作区快照 |
| G3 | 待执行 |  | 引入 phase0 论文级并发与资源保护 | 5-paper `phase0` + 并发统计检查 | 回退到 G3 前稳定点 |
| G4 | 待执行 |  | 提升 phase1 chunk 并发并补齐 retry/backoff 统计 | `phase1 --run-id <latest-5paper-run-id>` + chunk 审计 | 回退到 G4 前稳定点 |
| G5 | 待执行 |  | 回写 README / ENVIRONMENT / docs 正式说明 | 回读 docs + 受影响命令复核 | 回退到 G5 前稳定点 |
| G6 | 待执行 |  | 完成 5/10/15 paper acceptance ladder 与 execute 报告 | 5-paper → 10-paper → 15-paper | 回退到最近稳定验收点 |

---

## 5. 当前规划阶段结论

1. 本阶段**未执行任何 git commit**；本文件只定义 execute 纪律。
2. `card-v3.md` 已把计划修正为 `PLAN_LOCKED=true`，因此 execute 阶段必须严格按本文件分组提交。
3. 任一组若无法在最小回归下成立，优先小回退，不允许积攒大段未提交改动。

## 6. 当前 executing 例外记录（2026-03-28）

1. 用户明确要求：**本轮不要 git commit**；因此 G1/G2 仅允许完成真实修改、最小相关回归与文档回写，不执行提交。
2. 该用户约束与默认“每组改动后立即全仓 commit”纪律冲突；当前已在 execute-report 中显式记录，后续若继续 executing，建议用户解除该限制后再恢复正式提交节奏。
3. 本轮 git-management 仍需持续回写真实回归结果与阻断说明，避免出现未记录的工作区漂移。
