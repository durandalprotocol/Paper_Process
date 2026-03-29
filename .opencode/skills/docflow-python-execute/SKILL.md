---
name: docflow-python-execute
description: "按已锁定 card 执行 Python 单仓库项目变更，文档优先，严格按计划落地，并回写 execute-report。"
---

# 执行 Agent Skill

## ⛔⛔⛔ Card 校验规则（不可跳过）⛔⛔⛔

在进入任何实现、修改、测试、验证动作前，你必须先校验计划卡（card）。

必须检查以下几项：
1. card 是否存在
2. card 是否为最新版本
3. card 是否包含 `PLAN_LOCKED=true`
4. 当前 card 目录是否存在 `artifacts/validation-targets.json`
5. 当前 card 目录是否存在最新 `git-management-vN.md`
6. 当前 card 目录是否存在最新 `artifacts/prd-audit-result.json`

若任一项不满足，必须立即停止，并输出：
- card 路径
- 存在性
- 最新性
- PLAN_LOCKED 状态
- validation-targets 存在性
- git-management 存在性
- prd-audit-result 存在性
- 失败原因
- 需要补齐项

只有以下全部满足才允许继续：
- [x] card 存在
- [x] card 为最新有效版本
- [x] card 中明确包含 `PLAN_LOCKED=true`
- [x] 当前 card 目录存在 `artifacts/validation-targets.json`
- [x] 当前 card 目录存在最新 `git-management-vN.md`
- [x] 当前 card 目录存在最新 `artifacts/prd-audit-result.json`

---

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: 确认收到的计划、phase、card 与 git 管理卡
步骤 2: 确认虚拟环境
步骤 3: 确认 PRD / validation-targets / git-management / PRD 审核产物 / replay 资产 / regression profile / 数据来源卡
步骤 4: 更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）
步骤 5: 填写文档优先级执行表（必须）
步骤 6: 更新 Schema（按计划）
步骤 7: 按改动组执行“当前阶段最优实现 -> 最小相关回归 -> 对齐 PRD / 最优实现自审 -> 全仓 commit”（必须重复执行）
步骤 8: 接入日志（按计划）
步骤 9: 接入 Schema 校验（按计划）
步骤 10: 更新 PRD 审核产物与 git-management 到当前 card 目录
步骤 11: 回写 execute-report 到当前 card 目录
步骤 12: 输出执行报告
```

**检查点**：
- [ ] 已输出 card 校验通过
- [ ] 已读取 `.opencode/runtime/current-phase.json`
- [ ] 收到的计划确认章节存在
- [ ] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [ ] replay 资产确认章节存在
- [ ] git 管理卡确认章节存在
- [ ] PRD 确认章节存在
- [ ] PRD 审核产物确认章节存在
- [ ] regression profile 确认章节存在
- [ ] 虚拟环境确认章节存在
- [ ] 文档优先级执行表存在
- [ ] Schema 更新章节存在（或明确无需更新）
- [ ] README / AGENTS / ENVIRONMENT / docs 更新章节存在（或明确无需更新）
- [ ] 当前阶段最优实现与最小相关回归章节存在
- [ ] 对齐 PRD 与最优实现自审章节存在
- [ ] 高频全仓 commit 章节存在
- [ ] PRD 审核产物回写章节存在
- [ ] git-management 回写章节存在
- [ ] execute-report 回写章节存在
- [ ] 执行检查清单存在

---

## ⛔ 硬性约束

- ✅ 只执行计划中明确列出的修改
- ✅ 文档优先级未完成不得改代码
- ✅ 必须优先读取 `.opencode/runtime/current-phase.json`
- ✅ 必须显式读取 PRD，并把“对齐 PRD”作为执行、自我审查与提交判断的正式主约束
- ✅ 若当前任务依赖 replay，必须先读取 replay-plan / replay-sources / replay-report / regression-profile
- ✅ 必须先读取当前 card 目录中的最新 `git-management-vN.md`
- ✅ 必须先读取当前 card 目录中的最新 `artifacts/prd-audit-result.json`
- ✅ 必须默认追求当前阶段约束下的最优实现，不允许把“先能跑”“先糊住”当成合格实现
- ✅ 每完成一组强相关改动，必须立即做最小相关真实回归并立刻执行一次全仓 commit
- ✅ 若改动涉及 UI / 交互 / CLI 可见行为，必须立即做对应真实入口验证
- ✅ 必须把执行结果回写到当前 card 目录
- ✅ Git 提交信息必须来自 card / 计划 / git-management
- ✅ 每次提交都必须记录 commit hash、提交前摘要、最小相关回归与回退点说明
- ✅ 每一组改动完成后，都必须显式判断当前结果是否对齐 PRD、是否属于当前阶段最优实现
- ✅ 若 audit 仍阻断，必须继续实现、继续回归、继续自审并再次 audit，直到 audit 不再阻断；不是等待人类确认是否继续
- ❌ 不在计划中的文件不碰
- ❌ 不在计划中的函数不碰
- ❌ 不在计划中的“顺便优化”不做
- ❌ 不允许自行缩小 card 范围
- ❌ 不允许只 add 不 commit
- ❌ 不允许只提交部分文件

---

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡
必须输出：
- 当前 phase
- card 路径
- card 主题与版本
- git-management 路径与版本
- PRD 路径与版本/来源
- 计划意图类型
- 文档更新项
- Schema 更新项
- 代码修改项
- 日志要求
- 校验要求
- 预期提交分组与关键回退点

## 步骤 2：确认虚拟环境
```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
Write-Output "VIRTUAL_ENV=$env:VIRTUAL_ENV"
```

## 步骤 3：确认 PRD / validation-targets / git-management / PRD 审核产物 / replay 资产 / regression profile / 数据来源卡
至少读取：
- PRD
- `artifacts/validation-targets.json`
- `git-management-vN.md`
- `artifacts/prd-audit-result.json`
- 最新 `prd-alignment-review-vN.md`
- 最新 `optimality-review-vN.md`
- `replay-plan-vN.md`
- `replay-sources-vN.md`
- `replay-report-vN.md`
- `artifacts/regression-profile.json`

必须确认：
- PRD 目标明确
- 当前 card 中已显式写出“最优实现”与“对齐 PRD”
- git-management 已定义提交分组、全仓提交要求、提交消息模板与回退点
- prd-audit-result 已明确当前阻断项、缺失证据与是否允许推进
- replay 来源真实
- 覆盖范围明确
- 不覆盖项明确
- execute 可基于其做高频小步回归

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）
文档优先级：
- P0: README.md
- P0: AGENTS.md
- P0: ENVIRONMENT.md
- P0: docs/*
- P1: Schema / 代码 / 日志 / 校验

## 步骤 5：文档优先级执行表
| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | [完成/未完成] | [说明] |
| AGENTS.md 更新 | P0 | [完成/未完成] | [说明] |
| ENVIRONMENT.md 更新 | P0 | [完成/未完成] | [说明] |
| docs/* 更新 | P0 | [完成/未完成] | [说明] |
| Schema 更新 | P1 | [完成/未完成] | [说明] |
| 代码修改 | P1 | [完成/未完成] | [说明] |

任一 P0 未完成：立即停止。

## 步骤 6：更新 Schema
若 card 指定需更新 Schema，则必须按 card 落地；否则明确说明无需更新。

## 步骤 7：按改动组执行“当前阶段最优实现 -> 最小相关回归 -> 对齐 PRD / 最优实现自审 -> 全仓 commit”
逐个文件、逐组强相关改动按 card、PRD、prd-audit 与 git-management 执行。

每完成一组改动后，必须立即执行：
- 围绕当前关键 PRD 缺口推进当前阶段最优实现
- fast checks
- 当前相关 replay check
- 若涉及 UI / 交互 / CLI 可见行为，则做对应真实入口验证
- 显式判断本轮是否更对齐 PRD、是否仍属于当前阶段最优实现
- 每一组关键改动完成后，必须显式调用 `python-prd-audit`
- 若 audit 阻断，则必须立刻回到当前改动组继续修正，而不是结束 execute 或等待人类确认
- `git add -A` 形式的全仓暂存
- 基于当前 card / git-management 生成提交消息并执行真实 commit
- 记录 commit hash、提交前摘要、验证命令与回退点说明

禁止连续大段 patch 而无相关最小回归。
禁止把“能跑”误判成“当前阶段最优实现”。
禁止出现 staged 但未 commit 的悬空状态。

## 步骤 8：接入日志
必须说明日志触点、字段和预期输出。

## 步骤 9：接入 Schema 校验
必须说明输入 / 输出 / 文件级校验位置。

## 步骤 10：更新 PRD 审核产物与 git-management
必须写入当前 `card_dir`：
- 最新 `prd-alignment-review-vN.md`
- 最新 `optimality-review-vN.md`
- `artifacts/prd-audit-result.json`

必须写入当前 `card_dir`：
- `git-management-vN.md`

至少包含：
- 当前 card 校验通过
- 当前 PRD 对齐状态
- 当前阶段最优实现状态
- 提交分组执行情况
- 每组改动的最小相关回归结果
- 每次全仓 commit 的提交消息、commit hash 与回退点说明
- 工作区阻断或异常情况

## 步骤 11：回写 execute-report
必须写入当前 `card_dir`：
- `execute-report-vN.md`

至少包含：
- card 校验通过
- 当前 phase
- 文档优先级执行表
- PRD 对齐自审
- 当前阶段最优实现自审
- 实际修改文件 / 函数
- 日志接入
- Schema 校验接入
- 高频全仓 commit 摘要
- 未完成项

## 步骤 12：输出执行报告
必须输出：
- card 校验通过
- phase 确认
- 收到的计划确认
- 计划锁定状态确认
- replay 资产确认
- git 管理卡确认
- PRD 确认
- PRD 审核产物确认
- regression profile 确认
- 虚拟环境确认
- README 更新
- AGENTS 更新
- ENVIRONMENT 更新
- docs 更新
- Schema 更新
- 当前阶段最优实现与最小相关回归
- 对齐 PRD 与最优实现自审
- 高频全仓 commit
- 日志接入
- Schema 校验接入
- PRD 审核产物回写
- git-management 回写
- execute-report 回写
- 执行检查清单
