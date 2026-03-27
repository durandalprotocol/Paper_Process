# 模块依赖关系

## 目标

任何 feature / debug 规划都必须先识别模块边界，避免“改一处、炸一片”。
在当前模板中，还要额外区分：
- 控制面（phase / plugin / agent）
- 业务产物面（card 目录）
- replay 回归面（replay source / replay assets / regression profile）
- 基础设施层（logs / validators / schema）

## 建议拆分

| 层级 | 典型内容 |
|------|----------|
| 控制面 | `AGENTS.md` / `.opencode/agents/*` / `.opencode/plugins/*` / `.opencode/runtime/current-phase.json` |
| 文档层 | `README.md` / `ENVIRONMENT.md` / `docs/*` / `docs/cards/*` |
| Replay 层 | `replay-plan-vN.md` / `replay-sources-vN.md` / `replay-report-vN.md` / `artifacts/regression-profile.json` / `artifacts/replay/*` |
| 合同层 | `schemas/*` / `openapi/*` |
| 基础设施层 | `logs.py` / `validators.py` |
| 业务层 | 具体功能模块 |
| 配置层 | `config/*` |

## 关键依赖

| 组件 | 依赖 | 说明 |
|------|------|------|
| `python` 主 agent | phase runtime + card 目录 + plugin guard | 负责流程控制、原生 delegation、审核与 phase 推进 |
| `python-feature-plan` | README / ENVIRONMENT / docs / 代码 / Schema / card 目录 | scan / draft 的正式产物生成者，并负责产出 `validation-targets.json` |
| `python-debug-plan` | README / ENVIRONMENT / docs / 代码 / Schema / card 目录 | Debug 规划产物生成者，并负责产出 `validation-targets.json` |
| `python-replay-build` | 最新 locked `card-vN.md` + `validation-targets.json` + 真实来源 | 负责 replay 数据来源卡、replay 资产、regression profile |
| `python-execute` | 最新 locked `card-vN.md` + `validation-targets.json` + replay 资产 + `replay-sources-vN.md` + `regression-profile.json` | 负责小步执行与小步回归 |
| `python-test` | 最新 locked `card-vN.md` + `validation-targets.json` + 非 replay 真实数据 | 负责正式验证 |
| `phase-guard.ts` | runtime + card artifacts | 负责 phase 更新、transition guard、关键产物校验、系统提示约束 |
| `compaction.ts` | runtime + 当前 card 目录 | 负责 compact 恢复指针 |

## 关键关系

- `feature_arch_scan` 只允许 `python-feature-plan(mode=scan)` 做 repo-wide scan
- `feature_plan_draft` 只允许 `python-feature-plan(mode=draft)` 延续当前 card 工作流，禁止重新全仓扫描
- `plan_locked` 后先进入 `python-replay-build`，再决定是否可进入 execute
- `replay_locked=true` 之前，`python-execute` 不得把 replay 当可用前提
- `python-test` 必须与 replay 资产解耦，正式结论只能来自非 replay 真实验证
- `phase-guard.ts` 不再创建或续跑子会话；子 agent delegation 由 `python` 主 agent 直接发起

## 规划要求

Feature / Debug 计划至少要产出：
- 模块 / 函数依赖关系表
- 变更触点影响表
- 当前 card 目录中的结构化 artifacts
- 若进入 replay_build，还必须产出：
  - replay 数据来源说明
  - 回归覆盖范围 / 不覆盖项
  - execute 高频回归所需的 regression profile
