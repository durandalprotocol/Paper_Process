# Execute Report v8 — Quality Reclaim

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

### card 校验通过

| 项目 | 结果 |
|------|------|
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v3.md` |
| card 存在 | 是 |
| 最新性 | 是（当前目录最新 `card-v3.md`） |
| PLAN_LOCKED | `true` |
| validation-targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` 存在 |
| git-management | `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md` 存在且为最新 |
| `.opencode/runtime/current-phase.json` | 已读取；`workflow=debug_fix`、`phase=executing`、`card_path=docs/cards/2026-03-27-quality-reclaim/card-v3.md`、`plan_locked=true` |

### 计划确认

| 项目 | 内容 |
|------|------|
| 当前 phase | `executing` |
| card 主题与版本 | `Quality Reclaim Debug Plan Card v3` |
| git-management 路径与版本 | `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md` |
| 计划意图类型 | `debug_fix / Quality Reclaim Loop` |
| 文档更新项 | `README.md`、`ENVIRONMENT.md`、`docs/validation.md`、`docs/logging.md`、`docs/api-spec.md` |
| Schema 更新项 | 本轮无需新增 schema 字段；沿用 Slice B 已落地合同 |
| 代码修改项 | `paper_claim_graph/cli.py` |
| 日志要求 | 真实记录 paper-level 并发证据，不能只改 manifest 汇总值 |
| 校验要求 | `compileall`、官方 5-paper `phase0`、最新 run 审计 `invalid_run=false` / `gate_failures=[]` / `017e...` coverage 不倒退 / `paper_max>1` |
| 预期提交分组与关键回退点 | 执行 G3（Slice C）；实现提交回退点为 `3c715ce` |

---

## 步骤 2：确认虚拟环境

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
Write-Output "VIRTUAL_ENV=$env:VIRTUAL_ENV"
```

结果：

- 工作目录：`E:\Workspace\LLM_process`
- `.venv\Scripts\python.exe` 存在
- `VIRTUAL_ENV` 未预激活；后续命令均显式使用 `.venv\Scripts\python.exe`

---

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

### 已读取

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-27-quality-reclaim/card-v3.md`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v7.md`
- `README.md`
- `AGENTS.md`
- `ENVIRONMENT.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md`

### replay / regression profile 检查

| 项目 | 结果 |
|------|------|
| `replay-plan-vN.md` | 当前 card 目录不存在 |
| `replay-sources-vN.md` | 当前 card 目录不存在 |
| `replay-report-vN.md` | 当前 card 目录不存在 |
| `artifacts/regression-profile.json` | 当前 card 目录不存在 |
| 结论 | 当前 Slice C 不依赖 replay；本轮全部结论来自真实 CLI 命令与真实 `runs/*` 产物 |

### git-management / validation-targets 结论

1. `validation-targets.json` 已把 Slice C 定义为当前优先执行项。
2. 用户已明确解除 v7 中“本轮不要 commit”的例外，本轮恢复严格 `git add -A` / 全仓 commit 闭环。
3. `git-management-v1.md` 现回写 G3 的真实实现 commit、回归与回退点。

---

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

### 已更新

- `README.md`
  - 补充 `phase0` 默认启用 paper-level 并发与 `--paper-concurrency-limit 1` 串行回退方式。
  - 补充 `manifest.json` 的 telemetry 合同说明。
- `ENVIRONMENT.md`
  - 新增 Phase0 并发运行边界，明确默认并发上限、串行回退方式与反作弊边界。
- `docs/validation.md`
  - 明确 Slice C 的并发实证要求：`paper_max > 1` 且日志可证明真实并发发生。
- `docs/logging.md`
  - 明确 `phase0:paper_start` / `phase0:paper` 必须带 `active_papers` / `paper_concurrency_limit` 等并发证据字段。
- `docs/api-spec.md`
  - 把 `--paper-concurrency-limit` 纳入 `phase0` / `run-all` CLI 合同。

### 明确无需更新

- `AGENTS.md`：本轮未改变 workflow / phase discipline。

---

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 已补充 phase0 并发默认行为与串行回退入口。 |
| AGENTS.md 更新 | P0 | 无需更新 | 未改变 agent / phase 控流纪律。 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 已补充 paper-level 并发边界与并发证据要求。 |
| docs/* 更新 | P0 | 完成 | 已补充 validation/logging/api-spec 的 Slice C 合同。 |
| Schema 更新 | P1 | 无需更新 | Slice C 沿用 Slice B 已落地的 telemetry schema。 |
| 代码修改 | P1 | 完成 | `paper_claim_graph/cli.py` 已从串行迁移到真实 paper-level 并发执行。 |

P0 结论：**已满足，允许执行代码修改。**

---

## 步骤 6：更新 Schema

本轮 **无需新增或修改 schema**。

说明：

1. Slice B 已把 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 上升为正式合同。
2. Slice C 只需要把这些现有字段写成真实并发值，而不是再发明新字段。

---

## 步骤 7：按改动组执行“小步修改 -> 最小相关回归 -> 全仓 commit”

### 7.1 G3 / Slice C — phase0 paper-level concurrency

#### 实际修改

- `paper_claim_graph/cli.py`
  - 将 `run_phase0(...)` 从串行 `for paper in papers` 重构为受限 `ThreadPoolExecutor` paper-level 调度。
  - 新增 `--paper-concurrency-limit` CLI 参数，并默认以 `min(5, paper_count)` 启用真实并发。
  - 保留 `--paper-concurrency-limit 1` 作为串行回退路径，满足“容易回退”。
  - 为每篇论文记录 `phase0:paper_start` 的 `active_papers` / `queued_papers` / `paper_concurrency_limit`。
  - 为每篇论文记录 `phase0:paper` 的 `active_papers_at_start` / `active_papers_after_finish` / coverage 指标。
  - 将 `manifest.concurrency_stats.paper_max` / `paper_avg` 从硬编码串行基线改为真实时间窗统计值。

#### 最小相关真实回归

1. 编译快检

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
```

结果：**PASS**

2. 官方 5-paper `phase0`

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
```

结果：**PASS**

最新 run：`bf503d9a-d102-446d-8297-83fe4fa5e399`

3. 最新 run 审计

审计结论：**PASS**

| 检查项 | 结果 |
|--------|------|
| `invalid_run` | `false` |
| `gate_failures` | `[]` |
| `017e... section_chunk_count` | `89` |
| `017e... priority_section_count` | `148` |
| `017e... covered_priority_char_count` | `182891` |
| `017e... priority_char_coverage_ratio` | `0.92` |
| `017e... short_chunk_count / long_chunk_count` | `0 / 0` |
| `manifest.concurrency_stats.paper_max` | `5` |
| `manifest.concurrency_stats.paper_avg` | `3.612` |
| 日志并发证据 | `phase0:paper_start` 连续出现 `active_papers=1..5`，证明真实并发发生 |

#### coverage / anti-cheat 结论

对比基线 run `9f94ab67-f25f-4522-a09e-dfaf3a2df073`：

- `017e... section_chunk_count`：`89 -> 89`（无倒退）
- `priority_section_count`：`148 -> 148`（无倒退）
- `covered_priority_char_count`：`182891 -> 182891`（无倒退）
- `priority_char_coverage_ratio`：`0.92 -> 0.92`（无倒退）
- `short_chunk_count` / `long_chunk_count`：保持 `0 / 0`

结论：本轮提升来自**真实 paper-level concurrency**，不是通过缩减 `priority>0` coverage、静默 degraded、跳 paper 或跳 chunk 获得。

### 7.2 高频全仓 commit

| 项目 | 结果 |
|------|------|
| 实现提交 | `17b123f` |
| 提交消息 | `debug(quality-reclaim): unlock real phase0 paper concurrency without weakening coverage` |
| 提交前摘要 | 让 Slice C 的性能提升来自真实 paper-level concurrency，而不是 coverage 缩减或 telemetry 造假 |
| 已执行回归 | `compileall` + 官方 5-paper `phase0` + 最新 run 审计 |
| 回退点说明 | 若 Slice C 出现并发结果漂移或 coverage 倒退，回退到 `3c715ce` |

---

## 步骤 8：接入日志

### 日志触点

- `phase0:start`
  - 新增 `paper_concurrency_limit`
- `phase0:paper_start`
  - 新增 `active_papers`、`queued_papers`、`paper_concurrency_limit`
- `phase0:paper`
  - 新增 `active_papers_at_start`、`active_papers_after_finish`、`queued_papers_after_finish`
  - 保留 `section_chunk_count`、`priority_char_coverage_ratio`、`short_chunk_count`、`long_chunk_count`、`gate_failures`
- `run:telemetry`
  - 真实落盘 `concurrency_stats.paper_max=5`、`paper_avg=3.612`

### 关键结论

本轮日志不仅有汇总 telemetry，还能在 `index.json` 中直接看到 5 篇论文同秒进入调度并把 `active_papers` 拉到 5，满足“日志/manifest 能证明真实并发发生”的要求。

---

## 步骤 9：接入 Schema 校验

### 校验位置

- `validators.validate_input(..., strict=True)`
- `validators.validate_file(..., strict=True)`
- `paper_claim_graph/run_manifest.py::create_manifest()`
- `paper_claim_graph/run_manifest.py::save_manifest()`

### 本轮结论

1. Slice C 未改 schema，但所有 phase0 artifacts 与 `manifest.json` 仍经过严格校验。
2. 最新 run `bf503d9a-d102-446d-8297-83fe4fa5e399` 已按现有 schema 成功落盘。

---

## 步骤 10：更新 git-management

- 已更新：`docs/cards/2026-03-27-quality-reclaim/git-management-v1.md`

### 本轮回写内容

1. 移除 v7 中“本轮不要 commit”的执行例外。
2. 记录 G3 的真实实现提交 `17b123f`、真实回归和回退点 `3c715ce`。
3. 明确后续 G4+ 继续沿用高频 `git add -A` / 全仓 commit 节奏。

---

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-27-quality-reclaim/execute-report-v8.md`

---

## 步骤 12：输出执行报告

### 当前结论

- card 校验：PASS
- phase 确认：PASS（`executing`）
- 计划锁定状态：PASS（`PLAN_LOCKED=true`）
- replay 资产确认：当前不存在，且本轮不依赖 replay
- regression profile 确认：当前不存在
- 虚拟环境确认：PASS
- README 更新：PASS
- AGENTS 更新：无需更新
- ENVIRONMENT 更新：PASS
- docs 更新：PASS
- Schema 更新：无需更新
- 小步修改与最小相关回归：PASS
- 高频全仓 commit：PASS（实现提交 `17b123f`）
- 日志接入：PASS
- Schema 校验接入：PASS
- git-management 回写：PASS
- execute-report 回写：PASS

### 未完成项

1. G4（Slice D）phase1 chunk-level concurrency 仍未开始。
2. G6 的 10-paper / real 15-paper acceptance ladder 仍未执行。
3. formal testing 仍需在后续 `testing` 阶段使用非 replay 真实数据完成。

### 建议

- **建议继续 `executing`**
- 原因：Slice C 已完成，但 G4/G6 与 formal test 尚未完成，当前不应提前进入 `testing`。

### 执行检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在（明确当前无 replay 资产且本轮不依赖）
- [x] git 管理卡确认章节存在
- [x] regression profile 确认章节存在（明确当前无）
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在（明确本轮无需更新）
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在
- [x] 小步修改与最小相关回归章节存在
- [x] 高频全仓 commit 章节存在
- [x] 日志接入章节存在
- [x] Schema 校验接入章节存在
- [x] git-management 回写章节存在
- [x] execute-report 回写章节存在
- [x] 执行检查清单存在
