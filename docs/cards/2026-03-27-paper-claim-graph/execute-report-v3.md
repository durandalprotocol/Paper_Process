# Execute Report v3 — Paper Claim Graph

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
| 本次 execute 目标 | 修复 testing 阻塞的日志契约问题，并做最小必要文档一致性整理 |

## 1. Card 校验

- [x] card 存在：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- [x] 当前目录最新 card 为 `card-v2.md`
- [x] `PLAN_LOCKED=true`
- [x] `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` 存在
- [x] 已先读取 `.opencode/runtime/current-phase.json`

结论：card 校验通过，允许继续 execute。

## 2. 收到的计划 / phase / card 确认

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- card 主题与版本：`paper-claim-graph / v2`
- 计划意图类型：在 locked card 下做**日志契约修复**与**最小文档一致性整理**
- 文档更新项：`docs/logging.md`、`ENVIRONMENT.md`
- Schema 更新项：无；本次不改 schema，也不改 `validators.py`
- 代码修改项：`logs.py`、`paper_claim_graph/cli.py`
- 日志要求：实际日志需满足 `run_id`、`phase`、`paper_id`（per-paper）、`provider_tier`、`degraded`、`artifact_path`，且 `index.json` 不得为空数组
- 校验要求：保持 env / `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 私有配置边界，不把仓库内 `credentials/credentials.json` 变成真实 secret 源

## 3. 虚拟环境确认

已执行：

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
Write-Output "VIRTUAL_ENV=$env:VIRTUAL_ENV"
```

结果：工作目录为仓库根目录；`.venv\Scripts\python.exe` 存在；当前 shell 未显式激活 `VIRTUAL_ENV`，但后续真实命令均直接使用 `.venv\Scripts\python.exe`。

## 4. replay / regression 输入确认

- 已读取 `artifacts/validation-targets.json`
- 已读取 `replay-plan-v1.md`
- 已读取 `replay-sources-v1.md`
- 已读取 `replay-report-v1.md`
- 已读取 `artifacts/regression-profile.json`
- 已读取 `test-report-v1.md` 与 `execute-report-v2.md`

确认结论：

1. replay 来源真实：以 `paper-assets/*`、脱敏 config 结构与 execute 生成的真实 run 为边界。
2. 覆盖范围明确：execute 可围绕 CLI / 文件路径做高频小步回归。
3. 不覆盖项明确：formal test 仍必须使用非 replay 真实数据重新给结论。
4. 本次修复适合采用单篇真实 run 的 Phase0→Phase3 最小链路回归。

## 5. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 已核对；本次日志修复不需要改 README 正文 |
| AGENTS.md 更新 | P0 | 完成 | 已核对；phase / replay / test 边界不变 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 补充日志 / manifest 仅记录脱敏 provider 摘要与 `provider_tier`/`degraded` 边界 |
| docs/* 更新 | P0 | 完成 | 更新 `docs/logging.md`，明确文本日志字段与 `index.json` 结构化索引要求 |
| Schema 更新 | P1 | 完成 | 无需更新 schema |
| 代码修改 | P1 | 完成 | 修复 `logs.py` / `paper_claim_graph/cli.py` 的日志字段与 index 行为 |

P0 已完成，允许继续代码修改。

## 6. Schema 更新

- 本次无需更新 Schema。
- 原因：问题集中在日志字段与日志索引产出，不涉及 artifact JSON 合同变更。
- 约束遵守：未修改 `validators.py`。

## 7. 小步修改与最小相关真实回归

### 7.1 文档先行

实际修改：

- `docs/logging.md`：补充文本日志字段必须直接出现、`paper_id` 仅对 per-paper 事件强制、`index.json` 必须镜像关键结构化事件且不能是空数组。
- `ENVIRONMENT.md`：补充 manifest / 日志只记录 `provider_tier`、`degraded` 与脱敏 provider/model 摘要，不记录真实 `api_key` 或完整私有 endpoint。

### 7.2 代码改动组 A：日志基建

实际修改：

- `logs.py`
  - 为 `setup_loggers` 增加 base context 合并逻辑
  - 复用已有 `index.json`，避免后续 phase 覆盖前序事件
  - 让 `log_step` / `log_data` / `log_warning` 都写入结构化 `index.json`
  - 让 `finalize_logs()` 写出非空结构化索引并记录 `index_path`

最小相关真实回归：

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py
```

结果：通过。

### 7.3 代码改动组 B：CLI 日志触点

实际修改：

- `paper_claim_graph/cli.py`
  - 新增 `_log_artifact_writes()`，对每个产物单独记录 `artifact_path`
  - `run_phase0()`：记录 `phase0:start`、`phase0:route`、per-artifact 与 per-paper 摘要
  - `run_phase1()`：记录 `phase1:route`、per-artifact 与 per-paper 摘要
  - `run_phase2()` / `run_phase3()`：记录聚合阶段 artifact 写入与 summary，补齐 `provider_tier`、`degraded`、`artifact_path`

最小相关真实回归：

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id d862a0d4-3619-40b8-bbcc-6c78a6785809
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id d862a0d4-3619-40b8-bbcc-6c78a6785809
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id d862a0d4-3619-40b8-bbcc-6c78a6785809
```

结果：全部通过；新 run 为 `d862a0d4-3619-40b8-bbcc-6c78a6785809`。

### 7.4 新 run 日志检查

已检查：

- `runs/d862a0d4-3619-40b8-bbcc-6c78a6785809/logs/d862a0d4-3619-40b8-bbcc-6c78a6785809/flow.log`
- `runs/d862a0d4-3619-40b8-bbcc-6c78a6785809/logs/d862a0d4-3619-40b8-bbcc-6c78a6785809/data.log`
- `runs/d862a0d4-3619-40b8-bbcc-6c78a6785809/logs/d862a0d4-3619-40b8-bbcc-6c78a6785809/index.json`

并执行：

```powershell
.venv\Scripts\python.exe -c "from pathlib import Path; import json; run_id='d862a0d4-3619-40b8-bbcc-6c78a6785809'; log_dir=Path('runs')/run_id/'logs'/run_id; flow=(log_dir/'flow.log').read_text(encoding='utf-8'); data=(log_dir/'data.log').read_text(encoding='utf-8'); index=json.loads((log_dir/'index.json').read_text(encoding='utf-8')); required=['run_id=','phase=','provider_tier=','degraded=','artifact_path=']; print('FLOW_OK=' + str(all(token in flow for token in required))); print('DATA_OK=' + str(all(token in data for token in required))); print('PAPER_ID_OK=' + str('paper_id=' in flow and 'paper_id=' in data)); print('INDEX_COUNT=' + str(len(index))); print('INDEX_ARTIFACT_OK=' + str(any(isinstance(item, dict) and item.get('artifact_path') for item in index))); print('INDEX_PROVIDER_OK=' + str(any(isinstance(item, dict) and item.get('provider_tier') for item in index)))"
```

结果：

- `FLOW_OK=True`
- `DATA_OK=True`
- `PAPER_ID_OK=True`
- `INDEX_COUNT=31`
- `INDEX_ARTIFACT_OK=True`
- `INDEX_PROVIDER_OK=True`

## 8. 日志接入

### 8.1 实际日志触点

| 触点 | 文件 / 函数 | 结果 |
|------|-------------|------|
| logger 初始化 | `logs.py:setup_loggers` | 记录 phase/run context，并保留结构化 index |
| 阶段启动 | `logs.py:log_step` + `cli.py:run_phase0~3` | `flow.log` / `index.json` 有 `run_id`、`phase` |
| provider 路由 | `cli.py:run_phase0`、`run_phase1` | 记录 `provider_tier`、`degraded` |
| artifact 写入 | `cli.py:_log_artifact_writes` | 对每个 artifact 单独记录 `artifact_path`；per-paper 时带 `paper_id` |
| 聚合摘要 | `cli.py:run_phase2`、`run_phase3` | 记录 summary，同时保留 `provider_tier`、`degraded`、`artifact_path` |
| 日志收尾 | `logs.py:finalize_logs` | `index.json` 不再为空数组 |

### 8.2 当前 happy-path 日志契约结论

- `run_id`：已出现在 `flow.log`、`data.log`、`index.json`
- `phase`：已出现在 `flow.log`、`data.log`、`index.json`
- `paper_id`（per-paper）：已出现在 Phase0 / Phase1 per-paper 与 per-artifact 日志
- `provider_tier`：已出现在 OCR / heuristic / aggregated 日志
- `degraded`：已出现在各阶段日志
- `artifact_path`：已在 artifact 与聚合摘要日志中明确出现
- `index.json`：已为结构化事件数组，不再是空数组

## 9. Schema 校验接入

- 本次未新增 Schema 校验接入点。
- 现有 per-phase artifact 校验仍通过 `validate_input` / `validate_file` 执行。
- 本次验证重点为日志契约，不改变 artifact schema。

## 10. execute-report 回写

- 已回写：`docs/cards/2026-03-27-paper-claim-graph/execute-report-v3.md`

## 11. Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 已完成日志契约修复与最小文档一致性整理 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行；用户明确要求不要做 git commit** |

## 12. 输出执行报告

### 12.1 实际修改文件 / 函数

- `docs/logging.md`
- `ENVIRONMENT.md`
- `logs.py`：`setup_loggers`、`log_step`、`log_data`、`log_warning`、`finalize_logs`
- `paper_claim_graph/cli.py`：`_log_artifact_writes`、`run_phase0`、`run_phase1`、`run_phase2`、`run_phase3`

### 12.2 未完成项

- 本次只修复 testing 阻塞的**最小日志字段契约**；未扩展额外日志字段或新增非计划功能。
- `error_code` 等失败路径字段未在本次 happy-path 回归中重新专项覆盖；若 testing 需要异常日志细查，应在下一轮 formal test 用非 replay 真实失败场景验证。

### 12.3 结论

1. testing 阻塞的日志契约问题已在当前 execute 修复：`provider_tier`、`artifact_path`、`run_id` 缺失问题已补齐，`index.json` 不再为空数组。
2. 文档与实现已最小闭环：`docs/logging.md` 与 `ENVIRONMENT.md` 已与当前实现和安全边界对齐。
3. 未触碰 `validators.py`，未把仓库内 `credentials/credentials.json` 改成真实 secret 源，仍以环境变量或 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向的 repo 外私有配置为准。
4. 从 execute 角度，已具备回到 testing 重新做 formal test 的条件。

## 13. 检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在
- [x] regression profile 确认章节存在
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在（本次明确无需更新）
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在（README / AGENTS 本次明确无需改正文）
- [x] 小步修改与最小相关回归章节存在
- [x] execute-report 回写章节存在
- [x] Git 提交章节存在
- [x] 执行检查清单存在
