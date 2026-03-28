# Execute Report v1 — Paper Claim Graph

## 0. 执行元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| 当前 phase | `executing` |
| card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` |
| selected_option | `Artifact-First Batch Pipeline` |
| PLAN_LOCKED | `true` |
| replay_locked | `true` |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` |
| replay plan | `docs/cards/2026-03-27-paper-claim-graph/replay-plan-v1.md` |
| replay sources | `docs/cards/2026-03-27-paper-claim-graph/replay-sources-v1.md` |
| replay report | `docs/cards/2026-03-27-paper-claim-graph/replay-report-v1.md` |
| regression profile | `docs/cards/2026-03-27-paper-claim-graph/artifacts/regression-profile.json` |

## 1. Card 校验

- [x] card 存在：`card-v2.md`
- [x] card 为当前目录最新版本
- [x] `PLAN_LOCKED=true`
- [x] `artifacts/validation-targets.json` 存在
- [x] 已先读取 `.opencode/runtime/current-phase.json`

结论：允许进入 execute。

## 2. 计划确认

- 计划意图：按 locked card 落地 paper claim graph MVP
- 文档更新项：`README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md`、`docs/openapi.md`
- Schema 更新项：新增 paper manifest / run manifest / phase0~3 artifacts schemas
- 代码修改项：新增 `paper_claim_graph/` 包、统一 CLI、配置层、manifest、phase0~3 模块、provider router；最小扩展 `logs.py` 与 `validators.py`
- 日志要求：记录 `run_id`、`paper_id`、`phase`、`provider_tier`、`degraded`、`artifact_path` 摘要
- 校验要求：所有落盘 artifacts 与 manifest 使用 `validators.py` + `schemas/*.schema.json` 做严格校验

## 3. 虚拟环境确认

已执行：

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe }
```

结果：工作目录正确，`.venv\Scripts\python.exe` 存在。

## 4. replay / regression 输入确认

- replay 来源真实：`paper-assets/*` inventory + 脱敏 config 结构 + execute 生成 runs
- 覆盖范围明确：单篇 phase0、3 篇代表集 run-all、execute 后 run snapshot
- 不覆盖项明确：live provider / OCR 真实环境效果、formal test 结论、15+ 真正扩容结论
- 当前 execute 已补齐真实 `runs/<run_id>` snapshot 型资产：`26de730c-fa99-4887-b987-871bee90a8ca`、`e5aebae5-c803-4535-a878-0d7bbbfb1c77`、`33a45e34-4cad-4b84-98ff-1153fc9e17c6`

## 5. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 改为 paper claim graph 项目说明、CLI、输入/输出边界、10 篇 MVP / 15+ 扩展约束 |
| AGENTS.md 更新 | P0 | 未改正文 | 已做一致性校对；按 card 结论保持现有 phase / replay / test 规则不变 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 增加 `L1/L2/L3/OCR/EMBEDDING` 结构、repo 外私有配置边界、真实命令入口 |
| docs/* 更新 | P0 | 完成 | 更新 index / module-dependencies / domain-models / logging / validation / api-spec / openapi |
| Schema 更新 | P1 | 完成 | 新增 run manifest、paper manifest、phase0~3 schemas |
| 代码修改 | P1 | 完成 | 新增 `paper_claim_graph/` 包与 CLI，扩展 `logs.py` / `validators.py` |

P0 已完成，继续执行代码落地。

## 6. 实际修改文件 / 函数

### 6.1 文档

- `README.md`
- `ENVIRONMENT.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/logging.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `docs/openapi.md`

### 6.2 Schema

- `schemas/paper-manifest.schema.json`
- `schemas/run-manifest.schema.json`
- `schemas/phase0-sections.schema.json`
- `schemas/phase0-chunks.schema.json`
- `schemas/phase0-tables.schema.json`
- `schemas/phase0-figures.schema.json`
- `schemas/phase1-claims.schema.json`
- `schemas/phase1-evidences.schema.json`
- `schemas/phase1-entities.schema.json`
- `schemas/phase2-graph.schema.json`
- `schemas/phase2-relations.schema.json`
- `schemas/phase2-confidence.schema.json`
- `schemas/phase3-clusters.schema.json`
- `schemas/phase3-matrix.schema.json`
- `schemas/phase3-report.schema.json`

### 6.3 代码

- `logs.py`：`setup_loggers`、`log_step`、`log_data`、`log_warning`、`finalize_logs` 改为 run-scoped logging
- `validators.py`：支持新增 schemas、严格文件级校验、schema 列举
- `paper_claim_graph/config.py`
- `paper_claim_graph/run_manifest.py`
- `paper_claim_graph/cli.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/providers/ocr_router.py`
- `paper_claim_graph/phase0/{clean,sectioning,tables,figures,chunking}.py`
- `paper_claim_graph/phase1/{extract_claims,extract_evidence,extract_entities,dedupe}.py`
- `paper_claim_graph/phase2/{build_graph,relation_resolution,confidence}.py`
- `paper_claim_graph/phase3/{cluster,matrix,report}.py`

## 7. 小步修改与最小相关真实回归

### 7.1 结构快检

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
```

结果：通过；schema 列表包含 run manifest、paper manifest、phase0~3 所需新增合同。

### 7.2 单篇真实 Phase0

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
```

结果：通过；生成 run `26de730c-fa99-4887-b987-871bee90a8ca`，产出单篇 `sections/chunks/tables/figures.json`。

### 7.3 单 run 的 Phase1→Phase3

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 26de730c-fa99-4887-b987-871bee90a8ca
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id 26de730c-fa99-4887-b987-871bee90a8ca
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id 26de730c-fa99-4887-b987-871bee90a8ca
```

结果：通过；生成单 run 的 claims / evidences / entities / graph / relations / confidence / clusters / matrix / controversy-report。

### 7.4 3 篇代表集 run-all

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
```

结果：通过；生成 run `e5aebae5-c803-4535-a878-0d7bbbfb1c77`，3 篇代表集端到端 artifacts 全部落盘。

### 7.5 10 篇 MVP run-all

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

结果：通过；生成 run `33a45e34-4cad-4b84-98ff-1153fc9e17c6`，`manifest.json` 标记 `phase0~phase3` 全部 `completed`，并产出：

- `papers/<paper_id>/phase0/*.json`
- `papers/<paper_id>/phase1/*.json`
- `graph/phase2/{graph,relations,confidence}.json`
- `reports/phase3/{clusters,matrix,controversy-report}.json`

## 8. 日志接入

已接入：

- run-scoped `runs/<run_id>/logs/<run_id>/flow.log`
- run-scoped `runs/<run_id>/logs/<run_id>/data.log`
- run-scoped `runs/<run_id>/logs/<run_id>/index.json`

字段与语义：

- `run_id`：所有命令必带
- `phase`：phase0~3 / run-all 入口链路
- `paper_count` / `paper_id`：入口与 per-paper 摘要
- `provider_tier` / `degraded`：manifest phase 状态中记录
- `artifact_path`：manifest `artifact_paths` 记录

## 9. Schema 校验接入

已接入严格校验：

- `paper-manifest.json`
- `manifest.json`
- Phase0：`sections/chunks/tables/figures`
- Phase1：`claims/evidences/entities`
- Phase2：`graph/relations/confidence`
- Phase3：`clusters/matrix/controversy-report`

实现方式：生成前 `validate_input(..., strict=True)`，落盘后 `validate_file(..., strict=True)`。

## 10. 运行限制与未完成项

### 已完成

- 统一 `paper_claim_graph` 包与 CLI
- 安全配置层（env + repo 外私有配置）
- run manifest / paper manifest
- 可运行 Phase0
- 最小可运行 Phase1 / Phase2 / Phase3 命令链路
- validators 与 schemas 接入
- 真实命令回归（compile / schema list / 单篇 phase0 / 单 run phase1~3 / 3 篇 run-all / 10 篇 run-all）

### 明确保留到后续 testing / 进一步 execute

- live provider / OCR 真正外呼与质量结论
- 非 replay 真实环境下的 secrets / provider failure mode 正式验收
- 15+ papers 真实扩容结论
- heuristic fallback 之外的更高质量 claim/entity/graph 语义效果验证

当前未完成项均已在 card / validation targets / regression profile 的 formal-test-only 边界内。

## 11. execute 产物基础

本次 execute 已形成可进入 testing 的基础产物：

- 10 篇真实 paper-assets 的 phase0~3 运行产物
- schema-valid `manifest.json` / `paper-manifest.json`
- run-scoped logs
- 明确的 degraded/provider 边界记录
- execute 可复用的真实 run snapshots

## 12. Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 代码与文档已落地，且完成真实命令回归 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行，等待用户明确要求** |

## 13. 检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已确认 `PLAN_LOCKED=true`
- [x] 已读取 validation targets / replay 资产 / regression profile
- [x] 已先更新 README / ENVIRONMENT / docs
- [x] 已填写文档优先级执行表
- [x] 已完成 Schema 更新
- [x] 已按小步修改并做最小相关真实回归
- [x] 已说明日志接入
- [x] 已说明 Schema 校验接入
- [x] 已回写 execute-report
- [x] Git 提交项已标记为“未执行，等待用户明确要求”
