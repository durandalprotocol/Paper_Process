# Execute Report v4 — Quality Reclaim

## 步骤 1：确认收到的计划、phase 与 card

### card 校验通过

| 项目 | 结果 |
|------|------|
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v1.md` |
| card 存在 | 是 |
| 最新性 | 是（当前目录仍仅 `card-v1.md`） |
| PLAN_LOCKED | `true` |
| validation-targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` 存在 |
| `.opencode/runtime/current-phase.json` | 已读取；`workflow=debug_fix`、`phase=executing`、`plan_locked=true` |

### 计划确认

| 项目 | 内容 |
|------|------|
| 当前 phase | `executing` |
| card 主题与版本 | `Quality Reclaim Debug Plan Card v1` |
| 计划意图类型 | `debug_fix / Quality Reclaim Loop` |
| 文档更新项 | `docs/api-spec.md`、`docs/validation.md`、`docs/logging.md` |
| Schema 更新项 | 无 |
| 代码修改项 | `paper_claim_graph/phase0/sectioning.py`、`paper_claim_graph/phase1/extract_claims.py` |
| 日志要求 | 延续 `phase0:artifact`、`phase1:route`、`phase1:paper`；补充 coverage 只统计 `priority>0` 正文 chunk 的文档语义 |
| 校验要求 | 先做 `d93e...` 单篇 live 回归，再做 same-run 3-paper 官方 CLI；若稳定则尝试更高样本 |

---

## 步骤 2：确认虚拟环境

```bash
pwd && if [ -f .venv/Scripts/python.exe ]; then ls -l .venv/Scripts/python.exe; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe` 存在
- `VIRTUAL_ENV=`（未预激活；本轮真实命令全部显式使用 `.venv\Scripts\python.exe`）

---

## 步骤 3：确认 validation-targets / replay 资产 / regression profile / 数据来源卡

### 已读取

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-27-quality-reclaim/card-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v2.md`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v3.md`

### replay 资产检查

| 项目 | 结果 |
|------|------|
| `replay-plan-vN.md` | 当前 card 目录不存在 |
| `replay-sources-vN.md` | 当前 card 目录不存在 |
| `replay-report-vN.md` | 当前 card 目录不存在 |
| `artifacts/regression-profile.json` | 当前 card 目录不存在 |
| 结论 | 本轮 execute 仍不依赖 replay；全部结论来自真实 live bridge 命令，formal test 仍需后续使用非 replay 真实数据 |

---

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

### 已更新

- `docs/api-spec.md`
  - 明确 `phase0.sectioning` 需把 `Literature Selection` / `Publication Bias` / `Funnel Plot` / PRISMA 流程性章节降为 `priority=0`。
- `docs/validation.md`
  - 明确 `phase1` coverage 只统计 `priority>0` 正文 chunk；系统综述流程性章节不再计入 live claim coverage。
- `docs/logging.md`
  - 明确 `phase1` coverage / retry 观测只针对正文 chunk，不把流程性章节算入 coverage。

### 明确无需更新

- `README.md`：本轮不改变 CLI 用户入口或桥接边界。
- `AGENTS.md`：本轮不改变 agent / phase 规则。
- `ENVIRONMENT.md`：本轮不改变 bridge / secret / provider 边界。

---

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 无需更新 | 本轮无用户入口变化。 |
| AGENTS.md 更新 | P0 | 无需更新 | 本轮无 agent 控流变化。 |
| ENVIRONMENT.md 更新 | P0 | 无需更新 | 本轮无环境边界变化。 |
| docs/* 更新 | P0 | 完成 | 已同步 sectioning / coverage / logging 语义。 |
| Schema 更新 | P1 | 无需更新 | 本轮未新增 schema 字段。 |
| 代码修改 | P1 | 完成 | 已落地系统综述流程章节过滤与 claim reject/token 收敛。 |

P0 结论：**已满足，允许继续执行代码修改。**

---

## 步骤 6：更新 Schema

本轮 **无需更新 Schema**。

原因：变更集中在 section 分类规则、claim reject 规则与 live token budget；现有 schema 无需调整。

---

## 步骤 7：小步修改代码并执行最小相关回归

### Slice H — 系统综述流程章节降噪 + Phase1 precision / 吞吐收敛

#### 实际修改

- `paper_claim_graph/phase0/sectioning.py`
  - 将 `Literature Selection`、`Publication Bias`、`Funnel Plot`、`PRISMA/flow diagram` 等系统综述流程性 heading 归入 `METHODS / priority=0`。
  - 目标：不再把筛选流程与图示说明当成 Phase1 正文 chunk。
- `paper_claim_graph/phase1/extract_claims.py`
  - 增加 `after removing duplicates`、`full text review`、`eligible for inclusion`、`funnel plot`、`forest plot` 等 reject patterns。
  - 增加 `evidence gap`、`no previous synthesis`、`clinical relevance`、`novelty` 等 background-like reject patterns。
  - 收紧 live token budget：`reasoner 1200 -> 900`，其他模型 `800 -> 700`。

#### 最小相关真实回归 1：`d93e...` 单篇 `phase0`

命令：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py && .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-id d93e9a5b-ccfd-4beb-bb50-9990b9176da3
```

结果：PASS，run_id=`88c6c66a-9b59-4179-a7fa-b3aa294a33b0`

关键摘要：

- `Literature Selection` → `METHODS / priority=0`
- `Publication Bias` → `METHODS / priority=0`
- `Funnel Plot for Weight Reduction` → `METHODS / priority=0`
- `Funnel Plot for Glycemic Endpoints` → `METHODS / priority=0`
- `priority_counts={'0':21,'1':7,'2':2}`
- `priority_section_chunks=16`（由旧 same-run 的 `19` 收敛）

#### 最小相关真实回归 2：`d93e...` 单篇 `phase1`

命令：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 88c6c66a-9b59-4179-a7fa-b3aa294a33b0
```

结果：PASS

关键摘要：

- `claim_count=24`
- `priority_chunk_count=16`
- `attempted_live_calls=16`
- `api_attempt_count=25`
- `api_failed_count=3`
- `phase1 gate=PASS`
- 结论：`d93e...` 已从旧 same-run 的 `31` 条压低到单篇真实回归 `24` 条，且未破坏 hard gate。

#### 最小相关真实回归 3：same-run 3-paper 官方 CLI

命令：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root 'C:/Users/21983/.paper-claim-graph/quality-reclaim-3paper'
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 51bf1197-8180-49ec-a429-67f5a15ce5cc
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 51bf1197-8180-49ec-a429-67f5a15ce5cc
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 51bf1197-8180-49ec-a429-67f5a15ce5cc
```

结果：**PASS（新的 same-run 3-paper 正式 execute 证据）**

阶段耗时：

- `phase0 ≈ 48.3s`
- `phase1 ≈ 1367.4s`（约 `22.8 分钟`）
- `phase2 ≈ 7.9s`
- `phase3 ≈ 1.1s`

关键摘要：

- `manifest.invalid_run=false`
- Phase1 三篇 gate 全 PASS
  - `421d... claim_count=19`, `priority_chunk_count=15`, `api_attempt_count=24`, `api_failed_count=2`
  - `6b09... claim_count=13`, `priority_chunk_count=10`, `api_attempt_count=18`, `api_failed_count=1`
  - `d93e... claim_count=22`, `priority_chunk_count=16`, `api_attempt_count=25`, `api_failed_count=2`
- Phase2 gate：PASS
  - `relation_count=2`
  - `claim_count=54`
  - `converged=true`
- Phase3 gate：PASS
  - `cluster_count=2`
  - `controversy_count=0`

与 `execute-report-v3` 对比：

- `d93e... claim_count: 31 -> 22`
- same-run 3-paper `phase1`：`1480.9s -> 1367.4s`（缩短约 `113.5s` / `1.9 分钟`）
- `d93e... api_attempt_count: 30 -> 25`

#### 最小相关真实回归 4：更高样本 `paper-limit 5` 官方 CLI 尝试

命令：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf
```

结果：**FAIL（已拿到更高样本正式瓶颈证据）**

关键摘要：

- `phase0` 成功落盘，run_id=`15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf`
- `phase1` 被阻断：`RuntimeError: Phase1 blocked because Phase0 hard gates failed: P0-G05`
- manifest：`invalid_run=true`、`blocked_after_phase='phase0'`、`gate_failures=['P0-G05']`
- 失败样本：
  - `017e...`: `section_chunk_count=233`, `short_chunks=36`, `long_chunks=1`
  - `047d...`: `section_chunk_count=54`, `short_chunks=3`, `long_chunks=0`
  - `43f2...`: `section_chunk_count=37`, `short_chunks=6`, `long_chunks=4`

结论：3-paper 代表集已稳定，但扩到 5-paper 时当前主阻塞已转为 **Phase0 chunk 长度 / 切分稳健性（P0-G05）**，而不再是 `d93e...` overclaim 或 same-run CLI 立即失败。

---

## 步骤 8：接入日志

### 日志触点

- `phase0:artifact`
- `phase1:route`
- `phase1:paper`

### 关键字段

- `provider_tier`
- `sdk_family`
- `degraded`
- `artifact_path`
- `attempted_live_calls` / `successful_live_calls`
- `api_attempt_count` / `api_failed_count`

### 本轮说明

- 本轮未新增 runtime 日志代码。
- 已通过文档明确：`phase1` coverage / retry 观测只针对 `priority>0` 正文 chunk，不再把 `Literature Selection` / `Publication Bias` / `Funnel Plot` / PRISMA 流程章节算入 coverage。

---

## 步骤 9：接入 Schema 校验

### 校验位置

- `cli.py::_write_validated_json()`
- `validators.validate_input(..., strict=True)`
- `validators.validate_file(..., strict=True)`

### 覆盖范围

- 单篇 `d93e...`：`phase0/phase1` 文件级严格校验均通过
- same-run 3-paper：`phase0~phase3` 文件级严格校验均通过
- `paper-limit 5`：`phase0` 文件落盘成功，但 hard gate 在 `P0-G05` 阶段阻断，`phase1` 未获准启动

---

## 步骤 10：回写 execute-report

- 已写入：`docs/cards/2026-03-27-quality-reclaim/execute-report-v4.md`

---

## 步骤 11：Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 本轮完成系统综述流程章节过滤、claim reject 收敛、same-run 3-paper 新正式回归，以及 `paper-limit 5` 更高样本阻断证据。 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行**（用户明确要求不要提交 git commit） |

---

## 步骤 12：输出执行报告

### 当前结论

- card 校验：PASS
- phase 确认：PASS（`executing`）
- 计划锁定状态：PASS（`PLAN_LOCKED=true`）
- replay 资产确认：当前不存在，且本轮 execute 不依赖 replay
- regression profile 确认：当前不存在
- 虚拟环境确认：PASS
- README 更新：无需更新
- AGENTS 更新：无需更新
- ENVIRONMENT 更新：无需更新
- docs 更新：PASS
- Schema 更新：无需更新
- 小步修改与最小相关回归：PASS
- 日志接入：PASS（文档语义补充）
- Schema 校验接入：PASS
- execute-report 回写：PASS
- Git 提交：未执行（按用户要求）

### 本轮新增 gate 状态

| Gate | 状态 | 说明 |
|------|------|------|
| `d93e... claim_count <= 30` | PASS | same-run 3-paper 已降到 `22`；单篇真实回归为 `24`。 |
| same-run 3-paper Phase1 hard gates | PASS | 三篇均 `gate_passed=true`。 |
| same-run 3-paper Phase2 hard gate | PASS | `relation_count=2`、`claim_count=54`、`converged=true`。 |
| same-run 3-paper Phase3 hard gate | PASS | `cluster_count=2`、`controversy_count=0`。 |
| same-run 3-paper `phase1` 吞吐改善 | WARNING | 已从 `24.7 分钟` 降到约 `22.8 分钟`，但仍偏慢。 |
| `paper-limit 5` 扩样本 | FAIL | `P0-G05` 在 3/5 论文触发，`phase1` 被阻断。 |

### 未完成项

1. `paper-limit 5` 仍未通过，当前主阻塞是 `Phase0 chunking / P0-G05`，不是 3-paper same-run gate。
2. same-run 3-paper `phase1` 虽已缩短，但 wall-clock 仍约 `22.8 分钟`。
3. 尚未拿到 `paper-limit 10` 非 replay 正式 execute 证据。

### 建议

- **建议主 agent：继续 executing**
- 原因：本轮已完成用户优先级 1~3，并额外拿到 `paper-limit 5` 的真实更高样本阻断证据；但 stop criteria 仍缺 `>3` 样本 PASS，且 `P0-G05` 成为新的最高优先级阻塞。

### 执行检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在（明确当前无 replay 资产且本轮不依赖）
- [x] regression profile 确认章节存在（明确当前无）
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在（明确无需更新）
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在
- [x] 小步修改与最小相关回归章节存在
- [x] execute-report 回写章节存在
- [x] Git 提交章节存在
- [x] 执行检查清单存在
