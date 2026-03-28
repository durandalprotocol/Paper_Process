# Git Management v1 — PRD Refactor

## 0. 适用范围

- card：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- workflow：`feature_change`
- phase：`feature_plan_draft` 之后的 execute / replay / test 审核
- 目标：保证本轮 refactor 按“强相关改动 -> 最小真实回归 -> 全仓 commit”的节奏推进，避免大块不可回退变更堆积

## 1. 强制 Git 规则

1. 不允许只 `git add` 不 `git commit`。
2. 每次提交必须覆盖整个仓库当前工作区，不允许只提交部分文件把剩余改动悬空。
3. 每完成一组强相关改动，必须先完成该组最小相关真实回归，再执行一次全仓 commit。
4. 每次提交都必须在本文件追加：提交前摘要、最小回归命令、commit hash、回退点说明。
5. 若最小相关回归失败，不得提交；必须先修复后再做新的 commit。
6. 若本轮改动导致 release gate 语义变化，必须同步更新本 card 与 `artifacts/validation-targets.json` 后再提交。

## 2. 提交分组

| Group | 范围 | 主要触点 | 最小相关真实回归 | 回退点说明 |
|------|------|----------|------------------|------------|
| A | P0 authority/doc closure | `README.md` `ENVIRONMENT.md` `AGENTS.md` `docs/*` | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` + `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | 回退到“文档 authority 已统一，但未触及 runtime” |
| B | config/router/compatibility deletion | `paper_claim_graph/config.py` `providers/*` `cli.py` | Group A 回归 + `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary` | 回退到“两层 runtime surface 已固定，但 Phase0~3 未重写” |
| C | `L0 / Phase0` + assembly | `phase0/*` `cli.py` `run_manifest.py` `logs.py` `validators.py` `schemas/phase0-*` | Group B 回归 + `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | 回退到“Phase0 canonical outputs 已稳定，Phase1~3 仍未切换” |
| D | Phase1 full-paper extraction | `phase1/*` `cli.py` `schemas/phase1-*` | Group C 回归 + `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id> --phase1-timeout-sec 120` | 回退到“单篇 extraction bundle 已稳定，跨论文逻辑未切换” |
| E | Phase2/3 L2-only normalization | `phase2/*` `phase3/*` `schemas/phase2-*` `schemas/phase3-*` | Group D 回归 + `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | 回退到“3 篇真实多论文链路可运行，但全量 gate 未闭环” |
| F | schema/logging/validation/release closure | `run_manifest.py` `logs.py` `validators.py` `schemas/*` `docs/validation.md` | Group E 回归 + `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | 回退到“全量真实集合与 release gate 骨架已闭环” |

## 3. 提交消息模板

统一使用以下模板之一：

- `docs(prd-refactor): <why>`
- `refactor(prd-refactor): <why>`
- `feat(prd-refactor): <why>`
- `fix(prd-refactor): <why>`

约束：

- message 重点写“为什么这一组改动现在必须发生”，不是罗列文件名。
- 不得使用模糊消息如 `update`、`misc`、`wip`。

## 4. 执行期记录模板

每次 commit 后，在本文件追加一段：

```text
### Commit N
- Group: <A/B/C/D/E/F>
- Summary before commit: <1-3 bullets>
- Validation commands:
  - <command 1>
  - <command 2>
- Result: pass/fail
- Commit hash: <hash>
- Rollback point: <what this commit safely restores>
```

## 5. 当前计划状态

| 项目 | 状态 |
|------|------|
| 计划已锁定 | `true` |
| 已发生业务提交 | `0` |
| 下一组 | `Group A — P0 authority/doc closure` |

## 6. 结论

execute 阶段必须把本文件当作正式 Git 管理产物持续更新；不得在最后一次性补记。
