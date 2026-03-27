# 契约边界

## 契约层次

当前模板把“契约”拆成七层：

1. **README / ENVIRONMENT 契约**：定义人类可读的目标、环境、命令、流程
2. **AGENTS / phase 契约**：定义运行态 phase、allowed_next_agents、replay gate 与 compact 恢复规则
3. **Card 契约**：定义一次 feature/debug 的唯一业务产物目录与正式计划正文
4. **Replay 契约**：定义 replay 数据来源卡、replay 资产、regression profile 与真实来源边界
5. **docs 契约**：定义结构化职责说明
6. **Schema / OpenAPI 契约**：定义机器可校验的数据与接口边界
7. **代码契约**：最终行为实现

## 一致性要求

- README / ENVIRONMENT / AGENTS 与 docs 不得互相矛盾
- phase 不承载正文，phase 只能指向 card 目录与下一步约束
- docs 与 card 不得互相矛盾
- replay 资产、replay 数据来源卡与 regression profile 不得脱离当前 card 目录单独存在
- Schema / OpenAPI 变更必须反映在 docs 与 card 中
- execute / test 只能依据最新锁定 card
- execute / test / replay 必须与当前 card 目录中的 `artifacts/validation-targets.json` 对齐
- execute 可以使用 replay；test 不得把 replay 结果当最终结论
- delegation 可见性必须与文档一致：scan / draft / replay_build 由主 agent 显式发起

## phase 的地位

phase 不是摘要，不是聊天记录，不是正式计划。
phase 只负责：
- 当前 workflow
- 当前 phase
- 当前 card 目录 / card 路径
- 当前架构选择
- 当前是否允许 ask
- 当前允许的 next agent
- 当前是否已锁定 `PLAN_LOCKED`
- 当前是否 `replay_locked=true`
- 当前 replay 数据来源卡与 regression profile 的恢复指针

## Card 的地位

card 目录不是聊天缓存，而是业务归档中心：
- feature scan 负责写入 `architecture-scan-vN.md` 与 artifacts
- 主 agent 负责写入 `architecture-review-vN.md`
- feature draft 负责补全或升级正式 `card-vN.md`
- feature / debug 计划负责写入 `artifacts/validation-targets.json`
- replay build 负责写入 `replay-plan-vN.md`、`replay-sources-vN.md`、`replay-report-vN.md` 与 replay assets
- execute / test 负责写入对应报告
- compact 后恢复时，优先重新读取 card 目录，而不是依赖聊天历史
- feature draft 的连续性依赖 card 目录现有产物，而不是 session id

## Replay 的地位

replay 不是假 mock，也不是最终测试结论。
replay 只负责：
- 为 execute 提供高频、可重复、真实来源的小步回归环境
- 明确当前任务的快反馈检查路径
- 标记哪些风险已被覆盖、哪些仍需正式 test

replay 必须：
- 绑定当前 locked card
- 绑定当前 `validation-targets.json`
- 在 `replay-sources-vN.md` 中写清真实来源、裁剪方式、覆盖范围、不覆盖项
- 在 `artifacts/regression-profile.json` 中写清 execute 阶段该怎么跑最小回归

replay 不得：
- 用无来源说明的假数据冒充真实来源
- 绕过 `PLAN_LOCKED=true`
- 代替 test 的非 replay 真实数据验证

## execute / test 边界

### execute
- 依据：最新 locked card + replay 数据来源卡 + replay 资产 + regression profile
- 目标：小步修改、小步回归、小步观察
- 若涉及 UI / 交互 / CLI 可见行为，必须立即做对应真实入口验证

### test
- 依据：最新 locked card + 非 replay 真实数据 + 真实命令 / 真实交互
- 目标：给出正式验证结论
- 不得把 replay pass 直接写成最终验收成功
