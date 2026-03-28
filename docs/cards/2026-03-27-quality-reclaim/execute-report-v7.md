# Execute Report v7 — Quality Reclaim

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

### card 校验通过

| 项目 | 结果 |
|------|------|
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v3.md` |
| card 存在 | 是 |
| 最新性 | 是（`card-v1.md` / `card-v2.md` / `card-v3.md` 中最新为 `card-v3.md`） |
| PLAN_LOCKED | `true` |
| validation-targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` 存在 |
| git-management | `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md` 存在，且为当前目录最新版本 |
| `.opencode/runtime/current-phase.json` | 已读取；`workflow=debug_fix`、`phase=executing`、`card_path=docs/cards/2026-03-27-quality-reclaim/card-v3.md`、`plan_locked=true` |
| 控制面基线说明 | `card-v3.md` 中旧的 control plane baseline 行视为历史残留；本轮以 `.opencode/runtime/current-phase.json` 为唯一 source of truth |

### 计划确认

| 项目 | 内容 |
|------|------|
| 当前 phase | `executing` |
| card 主题与版本 | `Quality Reclaim Debug Plan Card v3` |
| git-management 路径与版本 | `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md` |
| 计划意图类型 | `debug_fix / Quality Reclaim Loop` |
| 文档更新项 | `docs/validation.md`、`docs/logging.md`、`docs/api-spec.md` |
| Schema 更新项 | `schemas/run-manifest.schema.json` |
| 代码修改项 | `paper_claim_graph/cli.py`、`paper_claim_graph/run_manifest.py` |
| 日志要求 | 把 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 正式落入日志索引，并为 5-paper `phase0` 增加 `phase0:paper_start` / `phase0:paper` / `run:telemetry` 证据 |
| 校验要求 | `compileall`、官方 5-paper `phase0`、对最新 run 的 `017e...` 签名/coverage 审计、manifest telemetry 字段审计 |
| 预期提交分组与关键回退点 | 按 `git-management-v1.md` 的 G1（Slice A）+ G2（Slice B）执行；当前用户要求本轮不要 git commit，因此只允许做真实修改、回归与文档回写，不执行 commit |

### 本轮计划对齐说明

1. Slice A 目标不是“把 pass 再说一遍”，而是要解释 `15ad...` / `b043...` fail 与 `d770...` / `a458...` pass 的差异，并证明当前 pass 不是 gate 漂移或 coverage 缩减。
2. Slice B 目标是把 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 正式落到 manifest/schema/logging 路径，并至少让 5-paper 真实 `phase0` run 产出这些字段。
3. 用户显式约束：**不要 git commit、不要 pytest、不要写 secret**。

---

## 步骤 2：确认虚拟环境

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
$env:VIRTUAL_ENV
```

结果：

- 工作目录：`E:\Workspace\LLM_process`
- `.venv\Scripts\python.exe` 存在
- `VIRTUAL_ENV` 未预激活；后续真实命令全部显式使用 `.venv\Scripts\python.exe`

---

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

### 已读取

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-27-quality-reclaim/card-v3.md`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v6.md`
- `README.md`
- `AGENTS.md`
- `ENVIRONMENT.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md`

### replay 资产检查

| 项目 | 结果 |
|------|------|
| `replay-plan-vN.md` | 当前 card 目录不存在 |
| `replay-sources-vN.md` | 当前 card 目录不存在 |
| `replay-report-vN.md` | 当前 card 目录不存在 |
| `artifacts/regression-profile.json` | 当前 card 目录不存在 |
| 结论 | 当前 debug_fix / executing 任务不依赖 replay；本轮结论全部来自真实命令与真实 run 产物，formal test 仍需后续使用非 replay 真实数据 |

### git-management / validation-targets 结论

1. `validation-targets.json` 已明确当前 execute 顺序：先 Slice A，再 Slice B。
2. `git-management-v1.md` 已定义 G1/G2 分组、最小真实回归与回退点；本轮已补写“用户要求不 commit”的 executing 例外记录。
3. 本轮不引入 replay 或 mock；所有结论均锚定真实 `runs/*`、真实 `paper-assets/*` 与真实 CLI 命令。

---

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

### 已更新

- `docs/validation.md`
  - 新增 `P0-G05` 签名漂移 / 反作弊审计章节。
  - 明确 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 为正式 manifest 合同。
  - 新增 5-paper `phase0` 的最小审计命令。
- `docs/logging.md`
  - 把四类 telemetry 字段纳入最小字段表。
  - 新增 `phase0:paper_start` / `phase0:paper` / `run:telemetry` 触点要求。
- `docs/api-spec.md`
  - 把 `manifest.json` 的四类 telemetry 合同写入正式文件接口说明。
  - 明确 `papers[*].phases.phase0.gate.metrics` 的 anti-cheat 审计字段用途。

### 明确无需更新

- `README.md`：本轮未改变用户入口、provider 路由或运行前提。
- `AGENTS.md`：本轮未改变 agent / phase 控流纪律。
- `ENVIRONMENT.md`：本轮未改变环境变量优先级、配置源或 secret 边界。

---

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 无需更新 | 本轮不变更 CLI 入口或环境前提。 |
| AGENTS.md 更新 | P0 | 无需更新 | 本轮不变更 workflow / phase discipline。 |
| ENVIRONMENT.md 更新 | P0 | 无需更新 | 本轮不变更 runtime config source / secret boundary。 |
| docs/* 更新 | P0 | 完成 | 已把 telemetry 合同、反作弊审计与 logging 触点回写到 `docs/validation.md` / `docs/logging.md` / `docs/api-spec.md`。 |
| Schema 更新 | P1 | 完成 | `run-manifest.schema.json` 新增四类 telemetry 正式合同。 |
| 代码修改 | P1 | 完成 | `cli.py` / `run_manifest.py` 已落地 telemetry / anti-cheat 基线。 |

P0 结论：**已满足，允许继续执行代码修改。**

---

## 步骤 6：更新 Schema

### 实际修改

- `schemas/run-manifest.schema.json`
  - 新增必填顶层字段：`phase_stats`、`concurrency_stats`、`llm_stats`、`embedding_stats`
  - 明确 `phase0` ~ `phase3` 的 `duration_sec` / `paper_count` / `papers_completed` / `papers_failed_gate` 合同
- `paper_claim_graph/run_manifest.py`
  - 新增 `ensure_manifest_telemetry(...)`
  - 新增 `merge_manifest_telemetry(...)`
  - 在 `create_manifest()` / `load_manifest()` / `save_manifest()` 中统一补齐 telemetry 缺省值，保证旧 manifest 向后兼容、新 manifest 正式落盘

### 本轮 schema 阻断与修复

1. 首次 5-paper `phase0` 回归时，`run-manifest.schema.json` 的本地 `$ref` 在当前 `jsonschema` / Windows file URI 解析下触发 `_RefResolutionError`。
2. 已将 `phase_stats.phase{0..3}` 合同从 `$ref` 改为内联 schema，消除该阻断。
3. 修复后重新执行官方 5-paper `phase0`，成功落盘最新 manifest 与 telemetry 字段。

---

## 步骤 7：按改动组执行“小步修改 -> 最小相关回归 -> 全仓 commit”

### 7.1 G1 / Slice A — `P0-G05` 失败签名对齐与 5-paper 基线重建

#### 实际修改

- `paper_claim_graph/cli.py::_evaluate_phase0_gate(...)`
  - **未放松原有通过条件**：仍要求 `section` 类型 chunk 满足 `200 <= len(text) <= 2500`，且多 section 论文仍受最小 chunk 数约束。
  - 新增诊断 / 反作弊指标：
    - `priority_section_count`
    - `covered_priority_section_count`
    - `uncovered_priority_section_count`
    - `covered_priority_char_count`
    - `total_priority_char_count`
    - `priority_char_coverage_ratio`
    - `short_chunk_count` / `long_chunk_count`
    - `uncovered_priority_headings`
- `paper_claim_graph/cli.py::run_phase0(...)`
  - 为每篇论文增加 `phase0:paper_start` / `phase0:paper` 日志事件。
  - 在 per-paper 日志中落 `duration_sec`、`section_chunk_count`、`priority_char_coverage_ratio`、`short_chunk_count`、`long_chunk_count`、`gate_failures`。

#### 历史 / 当前签名对齐结论

| run | 结果 | `017e... section_chunk_count` | `priority_section_count` | `covered_priority_chars` | `priority_char_coverage_ratio` | `short_chunk_count` | `long_chunk_count` |
|-----|------|-------------------------------|--------------------------|--------------------------|-------------------------------|--------------------|-------------------|
| `15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf` | FAIL | 233 | 287 | 286379 | 0.97975 | 36 | 1 |
| `b04378e1-19c3-4c63-b14f-958d080c14f0` | FAIL | 90 | 148 | 182613 | 0.91908 | 1 | 0 |
| `d770e084-e087-4eb9-9a0f-a6808ba43fe9` | PASS | 89 | 148 | 182891 | 0.92048 | 0 | 0 |
| `a458d4a4-080e-4ff7-b835-3990753d9e54` | PASS | 89 | 148 | 182891 | 0.92048 | 0 | 0 |
| `9f94ab67-f25f-4522-a09e-dfaf3a2df073` | PASS | 89 | 148 | 182891 | 0.92048 | 0 | 0 |

#### 差异解释（Slice A 实证结论）

1. `15ad...` 是**更早、不可直接与当前基线等价比较**的历史失败：`017e...` 被切成 233 个 `section` chunk，`priority_section_count=287`，同时存在 36 个过短 chunk 与 1 个超长 chunk。它说明“历史确实稳定 fail 过”，但其 sectioning / priority 基线明显比 `b043...` 更老。
2. `b043...` 才是与当前 pass 更可比的失败基线：`017e...` 为 90 个 `section` chunk，`priority_section_count=148`，仅剩 **1 个** 144 字符的过短 chunk，因此命中 `P0-G05`。
3. 当前 `d770...` / `a458...` / 最新 `9f94...` 的 pass 不是 gate 放水：
   - `priority_section_count` 与 `b043...` **保持相同**（148）
   - `covered_priority_char_count` **从 182613 增加到 182891**
   - `priority_char_coverage_ratio` **从 0.91908 升到 0.92048**
   - `short_chunk_count` **从 1 降到 0**，而不是靠减少 `priority>0` coverage 获得 pass
4. `b043... -> 当前 pass` 的关键变化不是“静默少处理了一批 chunk”，而是 `017e...` 的一处 144-char `objectives` 过短 chunk 不再独立存在，同时新增了一个 `primary outcomes` 覆盖项；最终 `section_chunk_count` 只从 90 变成 89，但覆盖字符数反而增加。
5. 因此，当前 pass 最接近的解释是：**chunk 边界重排消除了历史短 chunk fail，同时没有缩减 `priority>0` 语义覆盖**；这不是 gate 漂移，也不是 anti-cheat 假过关。

### 7.2 G2 / Slice B — telemetry / anti-cheat 基础设施

#### 实际修改

- `paper_claim_graph/run_manifest.py`
  - 统一在 manifest 层初始化并维护 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats`
- `schemas/run-manifest.schema.json`
  - 把四类 telemetry 字段上升为正式 schema 合同
- `paper_claim_graph/cli.py::run_phase0(...)`
  - 在 run 结束前把四类 telemetry 写回 manifest，并同步打 `run:telemetry` 结构化日志
  - 当前 `phase0` 真实 run 至少会写出：
    - `phase_stats.phase0.duration_sec`
    - `concurrency_stats.paper_max/paper_avg`
    - `llm_stats` 零值基线（本次只跑 `phase0`）
    - `embedding_stats` 零值基线（本次只跑 `phase0`）

#### telemetry 真落盘结论（最新 run=`9f94ab67-f25f-4522-a09e-dfaf3a2df073`）

| 项目 | 结果 |
|------|------|
| `manifest.phase_stats` | 存在，键为 `phase0/phase1/phase2/phase3` |
| `manifest.concurrency_stats` | 存在；`paper_max=1`、`paper_avg=1.0`、`chunk_max=0`、`chunk_avg=0.0`、`llm_peak_inflight=0` |
| `manifest.llm_stats` | 存在；当前 `phase0` run 为零值基线 |
| `manifest.embedding_stats` | 存在；当前 `phase0` run 为零值基线 |
| `logs/index.json` | 存在 `phase0:paper_start` ×5、`phase0:paper` ×5、`run:telemetry` ×1 |

### 7.3 最小相关真实回归

#### 回归 1：编译快检

命令：

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
```

结果：**PASS**

#### 回归 2：官方 5-paper `phase0`

命令：

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
```

结果：**PASS**

关键摘要：

- 最新 run：`9f94ab67-f25f-4522-a09e-dfaf3a2df073`
- `invalid_run=false`
- `gate_failures=[]`
- `017e... section_chunk_count=89`
- `017e... covered_priority_char_count=182891`
- `017e... priority_char_coverage_ratio=0.92`
- `017e... short_chunk_count=0`、`long_chunk_count=0`

#### 回归 3：最新 run 审计命令

命令：

```powershell
.venv\Scripts\python.exe -c "import json, pathlib; run_id='9f94ab67-f25f-4522-a09e-dfaf3a2df073'; paper_id='017e8499-ef4b-4594-a8b9-41f53cb4e00a'; base=pathlib.Path('runs')/run_id; manifest=json.loads((base/'manifest.json').read_text(encoding='utf-8')); paper=next(item for item in manifest['papers'] if item['paper_id']==paper_id); metrics=paper['phases']['phase0']['gate']['metrics']; print(json.dumps({'run_id':run_id,'invalid_run':manifest.get('invalid_run',False),'gate_failures':manifest.get('gate_failures',[]),'paper_gate_failures':paper['phases']['phase0']['gate']['failures'],'section_chunk_count':metrics['section_chunk_count'],'priority_section_count':metrics['priority_section_count'],'covered_priority_section_count':metrics['covered_priority_section_count'],'covered_priority_char_count':metrics['covered_priority_char_count'],'total_priority_char_count':metrics['total_priority_char_count'],'priority_char_coverage_ratio':metrics['priority_char_coverage_ratio'],'short_chunk_count':metrics['short_chunk_count'],'long_chunk_count':metrics['long_chunk_count'],'phase_stats_keys':sorted(manifest['phase_stats'].keys()),'concurrency_stats':manifest['concurrency_stats'],'llm_stats':manifest['llm_stats'],'embedding_stats':manifest['embedding_stats']}, ensure_ascii=False, indent=2))"
```

结果：**PASS**

关键摘要：

- `phase_stats_keys=['phase0','phase1','phase2','phase3']`
- telemetry 四类字段全部存在
- `017e...` 签名与 `d770...` / `a458...` 一致

### 7.4 高频全仓 commit（本轮阻断）

| 项目 | 结果 |
|------|------|
| 默认纪律 | 每组强相关改动后应立即做最小回归并执行一次全仓 commit |
| 本轮执行情况 | **未执行 commit** |
| 原因 | 用户明确要求“不要 git commit” |
| 当前处置 | 已在 `git-management-v1.md` 与本报告中双重记录该例外；本轮只保留真实修改、真实回归与文档回写 |

---

## 步骤 8：接入日志

### 日志触点

- `phase0:paper_start`
  - 记录每篇论文进入 `phase0` 的开始事件
- `phase0:paper`
  - 记录每篇论文的 `duration_sec`、`section_chunk_count`、`priority_char_coverage_ratio`、`short_chunk_count`、`long_chunk_count`、`gate_failures`
- `run:telemetry`
  - 记录 manifest 同步落盘的 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats`

### 关键字段

- `run_id`
- `paper_id`
- `phase`
- `provider_tier`
- `degraded`
- `duration_sec`
- `section_chunk_count`
- `priority_char_coverage_ratio`
- `short_chunk_count`
- `long_chunk_count`
- `phase_stats`
- `concurrency_stats`
- `llm_stats`
- `embedding_stats`

### 本轮输出验证

- `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/logs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/index.json`
  - `phase0:paper_start` × 5
  - `phase0:paper` × 5
  - `run:telemetry` × 1

---

## 步骤 9：接入 Schema 校验

### 校验位置

- `paper_claim_graph/run_manifest.py::create_manifest()`
- `paper_claim_graph/run_manifest.py::save_manifest()`
- `validators.validate_input(..., strict=True)`
- `validators.validate_file(..., strict=True)`

### 覆盖范围

1. `run-manifest.schema.json` 已把四类 telemetry 字段上升为正式 schema 合同。
2. 最新 run `9f94ab67-f25f-4522-a09e-dfaf3a2df073` 的 `manifest.json` 已按新 schema 成功校验并落盘。
3. 旧 run 在 `load_manifest()` 中会自动补齐 telemetry 缺省值，避免后续 `save_manifest()` 因缺少新字段而失败。

---

## 步骤 10：更新 git-management

- 已更新：`docs/cards/2026-03-27-quality-reclaim/git-management-v1.md`

### 本轮回写内容

1. 把当前阶段从旧的 `debug_plan` 说明修正为 `executing`（以控制面为准）。
2. 把 G1 / G2 状态更新为“执行中（用户要求本轮不 commit）”。
3. 新增本轮 executing 例外记录，说明用户约束与默认提交纪律冲突，后续若继续 executing 建议解除 commit 禁令后恢复正式节奏。

---

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-27-quality-reclaim/execute-report-v7.md`

---

## 步骤 12：输出执行报告

### 当前结论

- card 校验：PASS
- phase 确认：PASS（`executing`）
- 计划锁定状态：PASS（`PLAN_LOCKED=true`）
- replay 资产确认：当前不存在，且本轮不依赖 replay
- regression profile 确认：当前不存在
- 虚拟环境确认：PASS
- README 更新：无需更新
- AGENTS 更新：无需更新
- ENVIRONMENT 更新：无需更新
- docs 更新：PASS
- Schema 更新：PASS
- 小步修改与最小相关回归：PASS
- 高频全仓 commit：未执行（按用户要求）
- 日志接入：PASS
- Schema 校验接入：PASS
- git-management 回写：PASS
- execute-report 回写：PASS

### Slice A / Slice B 实证结论

1. `15ad...` 与 `b043...` 的 fail 证明历史 `P0-G05` blocker 真实存在；其中 `15ad...` 属于更早的粗粒度旧基线，`b043...` 才是与当前 pass 更接近的稳定失败基线。
2. `b043... -> d770.../a458.../9f94...` 的变化不是 gate 放水：当前 pass 去掉了唯一历史过短 chunk，但 `priority_section_count` 不降、`covered_priority_char_count` 反升，因此不能归类为 anti-cheat 假过关。
3. `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 已正式进入 manifest/schema/logging 路径，并已在最新 5-paper `phase0` 真实 run 落盘。

### 未完成项

1. 本轮只完成了 Slice A 的实证对齐与 Slice B 的 telemetry/anti-cheat 基线，不包含 Slice C 的 paper-level 并发实现。
2. `concurrency_stats.paper_max=1` / `paper_avg=1.0` 说明当前 `phase0` 仍是串行基线；这是真实观测，不是目标达成。
3. `llm_stats` / `embedding_stats` 在本次 `phase0` run 仍是零值基线；后续推进 `phase1` / embedding 相关执行时需要补齐非零真实统计。
4. 本轮未执行 git commit；若继续 executing，建议先解除该用户限制，以恢复 card / git-management 期望的分组提交纪律。

### 建议

- **建议继续 `executing`**
- 原因：Slice A 已完成“为什么历史 fail / 当前 pass”与“不是 gate 漂移 / coverage 缩减”的实证对齐；Slice B 已完成正式 telemetry 合同与 5-paper 落盘，但测试阶段仍缺 Slice C/D/F 与非 replay formal test。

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
- [x] Schema 更新章节存在
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在（README/AGENTS/ENVIRONMENT 明确无需更新）
- [x] 小步修改与最小相关回归章节存在
- [x] 高频全仓 commit 章节存在
- [x] 日志接入章节存在
- [x] Schema 校验接入章节存在
- [x] git-management 回写章节存在
- [x] execute-report 回写章节存在
- [x] 执行检查清单存在
