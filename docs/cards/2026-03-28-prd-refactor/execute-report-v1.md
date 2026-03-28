# Execute Report v1 — PRD Refactor

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v2.md`
- 计划意图类型：feature execute / PRD-aligned refactor
- 文档更新项：README / AGENTS / ENVIRONMENT / docs index/dependencies/domain-models/validation/api-spec/contracts/logging
- Schema 更新项：`phase0-text` / `phase0-visuals` / `phase1-extraction` / `run-manifest` / `phase2-relations`
- 代码修改项：config/router/cli/phase0 figures/phase1 extraction/phase2 relation/phase3 report/manifest/validators
- 日志要求：显式 timeout / route summary / invalid-run / gate failures / phase0~3 contract events
- 校验要求：compileall / schema list / provider-summary / single-paper phase0~3 / 3-paper structure / 10-paper real-run attempt
- 预期提交分组与关键回退点：见本卡与 `git-management-v2.md`

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv\Scripts\python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `artifacts/validation-targets.json`
- `git-management-v1.md`
- `replay-plan-v1.md`
- `replay-sources-v1.md`
- `replay-report-v1.md`
- `artifacts/regression-profile.json`

结论：

- git-management 已定义提交分组、全仓提交、提交模板与回退点
- replay 来源真实，且仅用于 execute 高频快回归
- formal-test-only 边界明确
- execute 可基于这些资产做高频真实回归

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

已先完成文档优先落地，再继续代码修改。

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 对齐 PRD authority、quality authority、L1/L2-only、canonical path、timeout/concurrency |
| AGENTS.md 更新 | P0 | 完成 | 增补当前仓库 authority 与 canonical path 约束 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 去掉 L3 作为正式运行层，明确 timeout/concurrency/credential 规则 |
| docs/* 更新 | P0 | 完成 | 重写 index / dependencies / domain-models / validation / api-spec / contracts / logging |
| Schema 更新 | P1 | 完成 | 新增 `phase0-text` / `phase0-visuals` / `phase1-extraction`，更新 manifest / relations schema |
| 代码修改 | P1 | 完成（含阻断说明） | canonical runtime 已切换；10-paper full-pass 仍被真实 gate 阻断 |

## 步骤 6：Schema 更新

已完成：

- 新增 `schemas/phase0-text.schema.json`
- 新增 `schemas/phase0-visuals.schema.json`
- 新增 `schemas/phase1-extraction.schema.json`
- 更新 `schemas/run-manifest.schema.json`
- 更新 `schemas/phase2-relations.schema.json`
- 新增 `validators.validate_prepared_markdown()` 用于 `prepared.md` 结构校验

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group A
- 文档与 authority reset
- 快检：compileall + schema list
- commit：`ceae8f7`

### Group B
- L1/L2 routing + provider-summary surface
- 快检：compileall + provider-summary
- commit：`838b8a6`

### Group C/D/E
- 切换到 canonical `text.json` / `visuals.json` / `prepared.md` / `extraction.json`
- downstream phase2/3 改为 L2-only path
- 单篇真实 phase0/1/2/3 与 3-paper structure 验证通过
- commit：`a9bcd50`

### Group F
- schema/logging/manifest/invalid-run closure 已落地
- 10-paper real run 尝试已执行，但被真实 `P0-G05` gate 阻断
- 结论：Group F 的“代码与契约闭环”完成，但“10-paper full-pass regression”阻断未解除

## 步骤 8：接入日志

本次新增或明确使用的日志触点：

- `phase0:paragraph_clean`
- `phase0:visual_extract`
- `phase0:assemble_prepared`
- `phase1:paper_extract`
- `phase2:relation_check`
- `phase2:feedback_retry`
- `phase3:controversy`
- `run:telemetry`

关键字段：`timeout_sec`、`provider_tier`、`sdk_family`、`request_mode`、`request_path`、`config_source`、`invalid_run`、`blocked_after_phase`、`gate_failures`、`artifact_path`。

## 步骤 9：接入 Schema 校验

- JSON 产物通过 `validate_input` / `validate_file`
- `prepared.md` 通过 `validate_prepared_markdown`
- CLI 写盘点已切换到 canonical artifacts 的 schema 校验

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v2.md`
- 已记录：card 校验、提交分组、真实回归、commit hash、10-paper 阻断项

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v1.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

主要修改文件：

- `README.md`
- `AGENTS.md`
- `ENVIRONMENT.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `docs/contracts.md`
- `docs/logging.md`
- `paper_claim_graph/config.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase0/figures.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase2/relation_resolution.py`
- `paper_claim_graph/phase3/report.py`
- `paper_claim_graph/run_manifest.py`
- `validators.py`
- `schemas/phase0-text.schema.json`
- `schemas/phase0-visuals.schema.json`
- `schemas/phase1-extraction.schema.json`
- `schemas/phase2-relations.schema.json`
- `schemas/run-manifest.schema.json`

### 高频全仓 commit 摘要

- `ceae8f7` — docs authority reset
- `838b8a6` — runtime surface locked to L1/L2 and explicit controls
- `a9bcd50` — canonical runtime artifacts + L2-only downstream flow

### 未完成项 / 阻断项

1. `run-all --paper-limit 10` 真实回归仍被 `P0-G05` 阻断。
2. 该阻断已如实记录，未被 replay 结果或降级路径掩盖。
3. formal test 仍需非 replay 真实数据重做完整质量 / release gate 结论。

## 检查点

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在
- [x] git 管理卡确认章节存在
- [x] regression profile 确认章节存在
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在
- [x] 小步修改与最小相关回归章节存在
- [x] 高频全仓 commit 章节存在
- [x] git-management 回写章节存在
- [x] execute-report 回写章节存在
- [x] 执行检查清单存在
