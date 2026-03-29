# Project Agents Guide

## 总目标

本项目的 agent 设计目标不是“更灵活”，而是：
1. 减少重复上下文构建
2. 保持正式计划与执行纪律
3. 把 phase 控流与 card 业务产物拆开
4. 让 compact 后的恢复依赖 card 目录与 phase 指针，而不是依赖长对话记忆
5. 让 replay 只服务 execute 高频真实回归，而不冒充最终测试结论
6. 让 scan / draft / replay_build 的 delegation 在 OpenCode 中显式可见

## 关键边界

### phase 是运行态控制面
- 文件：`.opencode/runtime/current-phase.json`
- 只保存轻量状态：workflow、phase、card_dir、card_path、selected_option、plan_locked、replay_locked、allowed_next_agents、replay_card_path、regression_profile_path 等
- 不保存业务正文

### card 目录是业务产物面
- 路径：`docs/cards/YYYY-MM-DD-[topic]/`
- 负责沉淀：`card-vN.md`、`architecture-scan-vN.md`、`architecture-review-vN.md`、`ask-notes-vN.md`、`replay-plan-vN.md`、`replay-sources-vN.md`、`replay-report-vN.md`、`git-management-vN.md`、`execute-report-vN.md`、`test-report-vN.md`、`prd-alignment-review-vN.md`、`optimality-review-vN.md`、`agent-review-vN.md`、`artifacts/*.json`
- execute / test 只认最新且 `PLAN_LOCKED=true` 的 `card-vN.md`
- 进入 execute / test 前必须存在 `artifacts/validation-targets.json`
- 若存在人类输入文档，进入 execute / test 前还应存在 `artifacts/human-acceptance-contract.json`
- 进入 execute / test 前必须存在最新 `artifacts/prd-audit-result.json`
- 进入 execute 前必须存在最新 `git-management-vN.md`，并写明提交分组、全仓提交要求、回退点与提交消息规则
- replay 资产、数据来源卡、regression profile 必须和当前 card 目录绑定
- 规划、执行、测试都必须显式写出“最优实现”与“对齐 PRD”，不能退化成“先能跑”
- 默认行为必须是持续推进、持续自审、持续迭代，直到 audit 不再阻断；不是等待人类确认是否继续

### human_input_doc 是人类目标输入面
- 路径：`human_input_doc/`
- 只负责描述目标架构、目标结果、验收门槛、PRD、结果 review
- 默认不写代码细节、patch 分组、命令细节
- agent 若采用这些输入，必须沉淀为当前 card 目录下的 `artifacts/human-acceptance-contract.json`

## 主 agent：python

职责：
- 接收用户意图
- 判断当前 workflow / phase
- 创建或定位 card 目录
- 使用 `phase_update` 维护 `.opencode/runtime/current-phase.json`
- 决定是否允许 ask
- 原生委派子 agent
- 审核正式产物
- 推进到下一阶段
- 在 scan 后 / draft 后 / execute 后 / test 后显式调用 PRD/最优实现硬监督子 agent，并且只有 audit 允许推进时才推进 phase

禁止：
- 不直接代写 feature / debug 的正式计划正文
- 不直接代写 execute / test 的正式报告
- 不把自己的摘要当作 card 正文
- 不把 delegation 隐藏在插件内部包装里

## Feature 约束

默认状态机：
```text
feature_intake
  -> feature_arch_scan
  -> feature_arch_review
  -> feature_plan_draft
  -> plan_locked
  -> replay_build
  -> replay_locked
  -> executing
  -> testing
  -> mcp_review
  -> done
```

规则：
- `feature_arch_scan` 是 feature 阶段唯一允许全仓扫描的阶段
- `feature_arch_scan` 与 `feature_plan_draft` 都由主 agent 原生委派给 `python-feature-plan`
- `feature_plan_draft` 禁止 repo-wide rescan，连续性依赖同一 `card_dir` 下的最新产物
- ask 默认禁止；只有 `ask_allowed=true` 时才可进入
- `PLAN_LOCKED=true` 前禁止 replay_build / execute / test
- `replay_locked=true` 前禁止 execute
- `artifacts/prd-audit-result.json` 未就绪前禁止 plan_locked / execute / test
- `git-management-vN.md` 未就绪前禁止 execute
- test 不得把 replay 结果当最终结论
- feature / debug plan、execute、test 都必须显式强调“最优实现”与“对齐 PRD”

## python-feature-plan 的两模式

### mode=scan
- 由主 agent 原生委派并执行
- 必须全仓扫描
- 必须输出架构候选、推荐方案、依赖关系表、影响表
- 必须写入 `architecture-scan-vN.md` 与 `artifacts/*.json`
- 可以初始化轻壳 `card-vN.md`

### mode=draft
- 由主 agent 再次原生委派继续执行
- 禁止 repo-wide rescan
- 必须基于已选架构与当前 card 目录中已有产物补全或升级正式 `card-vN.md`
- 必须写出 `artifacts/validation-targets.json`
- 必须写出或升级 `git-management-vN.md`
- 必须写出或升级 `prd-alignment-review-vN.md`、`optimality-review-vN.md` 与 `artifacts/prd-audit-result.json`
- 必须完成 `PLAN_LOCKED` 校验
- 必须在正式 card 中显式写明“最优实现”与“对齐 PRD”，并写明 replay build 输入、真实来源要求、回归路径与提交分组 / 回退策略

## Git 管理卡

`git-management-vN.md` 是当前 card 目录中的 Git 正式产物，负责沉淀：
- 提交分组策略
- 每组改动完成后的最小相关回归要求
- 每次提交必须覆盖整个仓库当前工作区的规则
- 提交消息模板与来源约束
- commit hash、提交前摘要、回退点说明

规则：
- feature draft / debug plan 必须先产出 `git-management-vN.md`
- execute 必须持续更新 `git-management-vN.md`，而不是只在最后补一条提交记录
- 不允许只 add 不 commit
- 不允许连续积攒大段未提交改动
- 每次提交都要服务于“容易回退”

## python-replay-build

职责：
- 读取 locked card 与验证目标
- 读取 `artifacts/validation-targets.json`
- 识别真实 db / runs / api / ui 来源
- 建立 replay 资产
- 输出 replay 数据来源卡、replay 设计与 replay 构建报告
- 生成 `artifacts/regression-profile.json`

约束：
- 禁止使用无来源说明的假 mock
- replay 只服务 execute 高频回归
- 必须明确不覆盖项与哪些结论留给 test

## 插件工具约定

项目级插件提供以下工具：
- `phase_update`：更新 `.opencode/runtime/current-phase.json`

共享 tools agents：
- `python-context-tools`
- `python-regression-tools`
- `python-git-tools`
- `python-ui-check-tools`
- `python-card-tools`

共享硬监督子 agent：
- `python-prd-audit`

主 agent 使用规则：
- `feature_arch_scan` 阶段原生委派 `python-feature-plan`
- `feature_plan_draft` 阶段原生委派 `python-feature-plan`
- `replay_build` 阶段原生委派 `python-replay-build`
- 主 agent 与业务子 agent 都可显式调用上述 tools agents 与 `python-prd-audit`
- 主 agent 在 scan 后 / draft 后 / execute 后 / test 后必须显式调用 `python-prd-audit` 做 PRD、architecture、最优实现与最终原始结果硬监督
- 若 audit 仍阻断，主 agent 必须继续组织修正、复审与再 audit，直到 audit 不再阻断；只有出现真实业务决策缺口时才允许回问人类
- 每次 phase 推进前后都先读取最新 `current-phase.json`
- 收到子 agent 结果后，优先读取 card 目录中的最新产物再做审核
- 推进到 executing 前，必须确认 `git-management-vN.md` 已就绪且与 locked card 一致
- `phase-guard.ts` 只负责 transition guard，并且只把最新 `artifacts/prd-audit-result.json` 当作硬性产物门槛；其他业务产物仍由主 agent / 业务子 agent / review 自行负责，不再负责子会话创建 / 续跑

tools 调用协议：
- 调用 tools 前，caller 必须显式提供当前 `workflow` / `phase` / `card_dir` / `card_path`
- 调用 tools 前，caller 必须显式提供当前 PRD 路径或 PRD 指针，以及本次调用服务的 PRD 缺口
- 若存在 `artifacts/human-acceptance-contract.json` 与 `artifacts/validation-targets.json`，caller 必须一并传入
- tools 返回后，caller 必须回读 card / artifacts 实际产物，再自己判断是否满足“最优实现”与“对齐 PRD”
- `python-prd-audit` 返回后，caller 必须先确认 audit 已逐项说明哪些是原始产物、为什么它们影响后续流程、缺陷是什么；否则不得推进 phase
- tools 不得替 caller 宣布 phase 推进、锁定、测试通过或任务完成

## Compact 恢复规则

`compaction.ts` 会注入最小恢复指针：
- `workflow`
- `phase`
- `card_dir`
- `card_path`
- `selected_option`
- `plan_locked`
- `replay_locked`
- `ask_allowed`
- `allowed_next_agents`
- `replay_card_path`
- `regression_profile_path`
- `latest_artifacts`

恢复时必须遵守：
1. 先读 `.opencode/runtime/current-phase.json`
2. 再读当前 card 目录中的最新业务产物
3. 最后决定是否推进到下一阶段

## Ask 策略

`python-ask` 只做：
- 外部最佳实践咨询
- 纯方案比较
- 非仓库内可解问题的补充分析

默认不走 ask。
只有以下情况允许：
- 用户明确要求“先 ask”
- scan 后仍无法定夺
- 需要仓库外知识

若 ask 被调用：
- 主 agent 必须把有效结论沉淀为 `ask-notes-vN.md`
- `plan_locked` 后默认禁止 ask

## Execute / Test 边界

### execute
- 必须读取 locked card、PRD、`git-management-vN.md`、replay 资产、replay 数据来源卡、regression profile
- 若存在 `artifacts/human-acceptance-contract.json`，必须优先按其中目标结果与验收门槛评估产物质量
- 必须默认追求当前阶段约束下的最优实现，并且每一轮都显式审查是否对齐 PRD
- 每完成一组强相关改动，必须立即做最小相关真实回归并立刻执行一次全仓 commit
- 每次提交都必须记录 commit hash、提交前摘要、验证命令与回退点说明
- 若涉及 UI / 交互 / CLI 可见行为，必须立即做对应真实入口验证
- 不允许连续大段 patch 而无相关最小回归
- 不允许只 add 不 commit，也不允许只提交部分文件

### test
- 必须使用非 replay 真实数据
- 必须运行真实命令与必要的真实交互
- 若存在 `artifacts/human-acceptance-contract.json`，最终通过/不通过必须优先按其 hard gates 与 release gate 判定
- 必须先默认完成模型自我审查，并显式判断当前结果是否对齐 PRD、是否达到了当前阶段应有的最优实现
- 主 agent 在读取 execute / test 关键原始产物后，必须写出或升级 `agent-review-vN.md`，明确记录已覆盖 PRD/architecture、当前缺陷与下一轮迭代方向
- replay 结果只能作为参考，不得直接视为最终结论
