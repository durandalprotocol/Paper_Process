# Project Agents Guide

## 总目标

本项目只保留一个最小闭环：

`用户需求 + PRD + 代码库 -> execute -> audit -> (有阻断则进入 diagnosis) -> execute -> ... -> done`

目标不是“更灵活”，而是：
1. 让 execute 尽快开始真实改动
2. 让 audit 保持高严苛审查权
3. 用最小 state 和最小文档支撑恢复与复审
4. 删除 scan / draft / replay / test / card 等重型兼容层

## 关键边界

### state 是运行态控制面
- 文件：`.opencode/runtime/current-phase.json`
- 只保存：`workflow`、`phase`、`task_topic`、`prd_paths`、`execute_report_path`、`audit_report_path`、`diagnosis_report_path`、`latest_blocking_issues`、`last_commit_hash`、`allowed_next_agents`
- 不保存业务正文

### docs/runs 是最小产物面
- 路径：`docs/runs/YYYY-MM-DD-[topic]/`
- 只沉淀：
  - `execute-report-vN.md`
  - `audit-report-vN.md`
  - `diagnosis-report-vN.md`
- execute 不再写 card / replay / git-management / alignment / optimality / agent-review
- audit 不再写治理综述，只写审计结论与问题清单
- diagnosis 不写执行或放行结论，只写依赖分析与修复计划

### human_input_doc 是目标输入面
- 路径：`human_input_doc/`
- 只负责描述 PRD、验收目标、目标结果
- execute 与 audit 都必须把它当正式上游约束，而不是参考材料

## 主 agent：python

职责：
- 接收用户意图
- 读取并维护 `.opencode/runtime/current-phase.json`
- 创建或定位当前 `docs/runs/...` 目录
- 原生委派 `python-execute`、`python-audit`、`python-diagnosis`
- 读取最新执行/审计/诊断产物并决定继续、进入 diagnosis，还是 done

禁止：
- 不代写 execute 正式报告
- 不代写 audit 正式报告
- 不代写 diagnosis 正式报告
- 不引入旧 scan/draft/replay/test 兼容流程

## python-execute

职责：
- 读取用户需求、PRD、代码库、最近 audit 问题清单、最近 diagnosis 修复计划
- 自行判断本轮需要修哪些问题、一次性改多少
- 直接修改代码、运行真实命令、完成最小相关回归、按自然边界 commit
- 写 `execute-report-vN.md`

强制要求：
- 默认追求当前阶段约束下的最优实现，不得退化成“先能跑”
- 每完成一组强相关改动，必须立即最小回归并 commit
- 涉及 CLI / UI / 交互可见行为时，必须走真实入口验证
- 不允许只 add 不 commit
- 不允许把过程文档维护当成主要工作
- 必须主动判断“还有什么没改到”而不是只机械修一条
- 不允许明知存在共同根因时仍持续只修下游症状

## python-audit

职责：
- 读取用户需求、PRD、代码库、最新 execute-report
- 直接读代码、跑命令、查结果、做交叉验证
- 写 `audit-report-vN.md`
- 输出 `pass` 或 `blocked`

强制要求：
- 默认高怀疑，默认不能 done
- 只信原始产物、真实结果、真实命令输出，不信摘要
- 必须显式判断：
  - 是否对齐 PRD
  - 是否达到了当前阶段最优实现
  - 是否存在临时修补、可见行为漂移、缺证据通过
- 一旦存在阻断问题，必须点名列出，交回 execute
- audit 只审不改，所有修复都回到 execute
- 审查轮次不做人为限制，靠问题自然收敛
- blocking issues 必须尽量写清 `symptom / evidence / suspected_layer / direct_impact / suspected_upstream_dependency`

## python-diagnosis

职责：
- 读取用户需求、PRD、代码库、最新 audit-report、最新 execute-report
- 只做只读诊断，不改代码，不跑业务流程
- 建立故障依赖图、数据管道、调用链表、修复顺序
- 写 `diagnosis-report-vN.md`

强制要求：
- 输出必须显式包含：
  - `dependency_graph`
  - `data_pipeline`
  - `call_chain_table`
  - `fix_order`
  - `execute_plan`
- 必须区分“根因”和“症状”
- 必须区分“有依赖关系的修复”和“可并行修复”
- 每个 `fix_order` step 都必须带明确 verification 条件
- diagnosis 不做 pass / blocked 结论，不代替 audit

## 状态机

```text
idle
  -> executing
  -> auditing
  -> diagnosing
  -> executing
  -> ...
  -> done
```

规则：
- `executing` 后必须产出最新 `execute-report-vN.md`
- `auditing` 后必须产出最新 `audit-report-vN.md`
- `diagnosing` 后必须产出最新 `diagnosis-report-vN.md`
- 若 `audit-report` 结论为 `blocked`，只能进入 `diagnosing`
- 若 `diagnosis-report` 不完整，不得回到 `executing`
- 若 `audit-report` 结论为 `pass` 且无阻断问题，才能进入 `done`
- 不保留任何 scan / draft / replay / test / mcp_review 兼容迁移

## tools / skills / 旧兼容层

全部删除，不再保留以下兼容：
- `python-feature-plan`
- `python-debug-plan`
- `python-replay-build`
- `python-test`
- `python-ask`
- `python-*-tools`
- 项目级 workflow skills
- card / replay / git-management / prd-audit-result 等旧治理产物

## Compact 恢复规则

恢复时必须：
1. 先读 `.opencode/runtime/current-phase.json`
2. 再读最近一轮 `execute-report`、`audit-report` 与 `diagnosis-report`
3. 最后决定继续 execute、进入 audit、进入 diagnosis，还是 done

## done 判定

只有同时满足以下条件才允许 done：
- 最新 `audit-report` 明确为 `pass`
- 阻断问题为空
- audit 已基于真实代码与真实命令做过核查

默认行为必须是：
- execute 持续推进
- audit 持续怀疑与复核
- diagnosis 在 blocked 后显式梳理依赖关系、数据管道、调用链与修复顺序
- 主 agent 持续循环，直到 audit 不再阻断
