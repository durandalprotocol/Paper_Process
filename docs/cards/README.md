# Cards 说明

## 路径规范

计划目录必须放在：
- `docs/cards/YYYY-MM-DD-[topic]/`

示例：
- `docs/cards/2026-03-20-agent-rebuild/`
- `docs/cards/2026-03-22-bundle-refresh-fix/`

## 目录规范

一个完整的 card 目录允许包含：
- `card-vN.md`
- `architecture-scan-vN.md`
- `architecture-review-vN.md`
- `ask-notes-vN.md`
- `replay-plan-vN.md`
- `replay-sources-vN.md`
- `replay-report-vN.md`
- `execute-report-vN.md`
- `test-report-vN.md`
- `artifacts/repo-map.json`
- `artifacts/dependency-map.json`
- `artifacts/affected-files.json`
- `artifacts/validation-targets.json`
- `artifacts/regression-profile.json`
- `artifacts/replay/db/*`
- `artifacts/replay/runs/*`
- `artifacts/replay/api/*`
- `artifacts/replay/ui/*`

## 规则

- 同主题迭代必须升级版本号
- 最新版本才是权威版本
- card 目录是唯一业务产物归档中心
- execute / test 只认最新 `card-vN.md`
- 进入 execute / test 前必须存在 `artifacts/validation-targets.json`
- 最新 `card-vN.md` 必须包含 `PLAN_LOCKED=true` 才能进入 replay_build / execute / test
- `phase` 只负责控制面，不代替任何 card 正文
- replay 资产、replay 数据来源卡、regression profile 必须和当前 card 目录绑定
- replay 只服务 execute 高频回归，不得冒充 test 的最终结论

## `card-vN.md` 必填内容

- 标题 / 主题
- 版本信息
- 目标
- 触点文件 / 函数
- 文档更新项
- Schema / 日志 / 校验计划
- 执行命令
- 真实命令测试命令
- 验收标准
- replay build 输入与预期回归路径
- `PLAN_LOCKED=true|false`

## `architecture-scan-vN.md` 必填内容

- 目标
- 约束
- relevant files
- dependency / impact
- 架构候选
- 推荐方案
- 风险
- 初步 scope

## `architecture-review-vN.md` 必填内容

- 选中的方案
- 为什么
- 被否决的方案
- 是否允许进入 draft
- selected option

## `replay-plan-vN.md` 必填内容

- replay 目标
- 对应 locked card / validation target
- 目标回归路径
- 计划裁剪的真实来源
- 预期生成的 replay 资产
- 不覆盖项

## `replay-sources-vN.md` 必填内容

这是 replay 数据来源卡，必须写清：
- 每一类 replay 资产对应的真实来源
- 来源采集时间或 run 标识
- 裁剪方式
- 脱敏 / 最小化策略
- 为什么足够支撑 execute 高频回归
- 哪些结论仍必须留给 test

允许的真实来源包括：
- 真实 db 裁剪
- 真实 runs 快照
- 真实请求 / 响应录制
- 真实 UI 状态与最小交互路径

不允许：
- 为了让回归通过而臆造关键业务数据
- 无来源说明的假 mock
- 把虚构场景伪装成真实 replay 资产

## `replay-report-vN.md` 必填内容

- 实际生成的 replay 资产
- 资产路径
- 覆盖范围
- 不覆盖项
- 已知偏差
- 是否建议进入 `replay_locked`

## `artifacts/*` 建议内容

- `repo-map.json`：仓库目录与关键入口摘要
- `dependency-map.json`：模块 / 函数依赖关系
- `affected-files.json`：受影响文件与原因
- `validation-targets.json`：后续 replay / execute / test 需要验证的目标；进入 execute / test 前必须存在
- `regression-profile.json`：execute 阶段的小步回归说明，包括 fast checks、replay checks、真实入口验证要求、哪些结论必须留给 test

## `artifacts/replay/*` 建议内容

- `db/`：真实数据库裁剪快照或导出片段
- `runs/`：真实运行记录、任务结果、状态快照
- `api/`：真实请求 / 响应录制与最小重放输入
- `ui/`：真实页面状态、最小交互路径、必要截图或状态说明
