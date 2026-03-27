# 文档索引

## 文档体系目标

当前模板采用多文档分工，而不是把所有规则塞进 README。
同时把：
- `phase` 作为运行态控制面
- `card` 目录作为业务产物面
- `replay` 作为 execute 高频真实回归面
- `AGENTS.md` 作为 agent / plugin 工作约束

拆开维护，避免流程控制、回归策略与业务正文混在一起。

## 文档职责清单

| 文档 | 主要职责 | 什么时候必须更新 |
|------|----------|------------------|
| README.md | 项目目标、结构、流程、主命令 | 功能范围、结构、流程变更时 |
| AGENTS.md | agent / phase / plugin / replay 规则 | workflow、agent、compaction、replay gate 变化时 |
| ENVIRONMENT.md | 环境、变量、配置、前置检查、排障入口 | 运行前提或命令变化时 |
| docs/contracts.md | phase / card / replay / docs / Schema / OpenAPI / 代码之间的契约边界 | 契约边界变化时 |
| docs/domain-models.md | 关键领域对象与关系 | 数据模型变化时 |
| docs/api-spec.md | 业务级接口说明草案 | 外部接口变化时 |
| docs/openapi.md | OpenAPI 使用边界与维护规则 | OpenAPI 变更时 |
| docs/json-schema.md | Schema 维护规则 | Schema 变更时 |
| docs/logging.md | 日志字段与触点 | 日志策略变化时 |
| docs/validation.md | 校验策略、replay / real test 边界与入口 | 校验策略变化时 |
| docs/module-dependencies.md | 模块与依赖关系 | 模块边界变化时 |
| docs/error-semantics.md | 错误编码与错误语义 | 错误结构变化时 |
| docs/troubleshooting.md | 排障手册 | 新增已知故障或修复策略时 |
| docs/workflows.md | agent 工作流、phase 状态机与 card 规则 | 工作流变化时 |
| docs/cards/README.md | card 目录规范、replay 资产与产物命名 | card 结构变化时 |

## Card 目录

- `docs/cards/YYYY-MM-DD-[topic]/`
- card 目录是长期业务产物归档中心
- `phase` 不是正文源，`phase` 只负责恢复指针与门禁状态
- 进入 execute / test 前，当前 card 目录必须包含 `artifacts/validation-targets.json`
- replay 数据来源卡、replay 资产、regression profile 必须和当前 card 目录绑定
- execute / test 只认最新 `card-vN.md`

## Replay 相关关键产物

- `replay-plan-vN.md`
- `replay-sources-vN.md`
- `replay-report-vN.md`
- `artifacts/validation-targets.json`
- `artifacts/regression-profile.json`
- `artifacts/replay/db/*`
- `artifacts/replay/runs/*`
- `artifacts/replay/api/*`
- `artifacts/replay/ui/*`
