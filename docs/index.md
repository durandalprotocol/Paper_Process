# 文档索引

## 推荐阅读顺序

1. `README.md`：项目目标、CLI、输入输出边界
2. `ENVIRONMENT.md`：环境变量组、私有配置边界、真实命令入口
3. `AGENTS.md`：phase / card / replay / execute / test 规则
4. `docs/module-dependencies.md`：模块边界与依赖
5. `docs/domain-models.md`：paper / section / chunk / figure live 摘要 / claim / graph 领域对象
6. `docs/logging.md`：run_id / paper_id / phase / provider_tier / degraded / artifact_path 字段
7. `docs/validation.md`：per-phase schema 校验、live route 验证与 replay / test 边界
8. `docs/api-spec.md`：CLI / 文件接口合同与 live route 脱敏输出边界
9. `docs/openapi.md`：OpenAPI 维持最小 health baseline 的规则
10. `docs/cards/2026-03-27-paper-claim-graph/card-v2.md`：当前锁定执行计划

## 本 feature 关键文档职责

| 文档 | 主要职责 |
|------|----------|
| `README.md` | 说明 paper-assets → runs 边界、CLI 入口、10 篇 MVP / 15+ 扩展目标 |
| `ENVIRONMENT.md` | 说明 `L1/L2/L3/OCR/EMBEDDING` 配置结构与私有配置边界 |
| `docs/module-dependencies.md` | 说明 CLI、config、manifest、phase0~3、provider router 的依赖关系 |
| `docs/domain-models.md` | 说明 typed artifacts 与 claim graph 聚合对象 |
| `docs/logging.md` | 说明 execute 期最小观测字段与落盘位置 |
| `docs/validation.md` | 说明 validators 与 schemas 在每个 phase 的接入点 |
| `docs/api-spec.md` | 说明 CLI / 文件型对外接口 |
| `docs/openapi.md` | 说明 OpenAPI 不是本 MVP 主接口 |

## Card / Replay 绑定提醒

- execute / test 只认最新且 `PLAN_LOCKED=true` 的 card
- 当前 feature card：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- execute 前必须读取 `artifacts/validation-targets.json`
- replay 产物、regression profile 与 execute-report 必须与当前 card 目录绑定
