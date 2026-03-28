# Execute Report v3 — Quality Reclaim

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
| 文档更新项 | `docs/api-spec.md`、`docs/validation.md`、`docs/logging.md`（仅补 Phase1 route 观测语义） |
| Schema 更新项 | 无 |
| 代码修改项 | `paper_claim_graph/phase0/sectioning.py`、`paper_claim_graph/phase1/{extract_claims,dedupe,extract_entities}.py` |
| 日志要求 | Phase1 route 继续脱敏；新增 chunk 级 coverage 与 raw API retry 观测区分 |
| 校验要求 | 真实 live bridge 环境下完成同一 `run_id` 的 3-paper 官方 CLI `phase0→phase1→phase2→phase3` |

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

### replay 资产检查

| 项目 | 结果 |
|------|------|
| `replay-plan-vN.md` | 当前 card 目录不存在 |
| `replay-sources-vN.md` | 当前 card 目录不存在 |
| `replay-report-vN.md` | 当前 card 目录不存在 |
| `artifacts/regression-profile.json` | 当前 card 目录不存在 |
| 结论 | 本轮 execute 仍不依赖 replay；全部结论来自真实 CLI / 真实 live bridge 回归 |

---

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

### 已更新

- `docs/api-spec.md`：补充 `phase1/claims.json.route` 中 chunk 级 coverage 计数与 raw API retry 计数字段语义。
- `docs/validation.md`：补充 `phase1` live route 最小验证时，对 `api_attempt_count` / `api_failed_count` 的检查说明。
- `docs/logging.md`：补充 `Phase1 live LLM` 的 chunk 级计数与 raw API retry 观测要求。

### 明确无需更新

- `README.md`：本轮不改用户命令入口或质量门禁合同。
- `AGENTS.md`：本轮不改 agent / phase 规则。
- `ENVIRONMENT.md`：本轮不改 bridge / secret 边界。

---

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 无需更新 | 本轮无用户入口或环境指令变化。 |
| AGENTS.md 更新 | P0 | 无需更新 | 本轮无 agent 控流变化。 |
| ENVIRONMENT.md 更新 | P0 | 无需更新 | 本轮无 secret / bridge 边界变化。 |
| docs/* 更新 | P0 | 完成 | 已补 `phase1` route 观测语义。 |
| Schema 更新 | P1 | 无需更新 | 本轮未新增 schema 字段要求。 |
| 代码修改 | P1 | 完成 | 已收敛 Phase1 precision，并打通 same-run 3-paper 官方 CLI。 |

P0 结论：**已满足，允许继续执行代码修改。**

---

## 步骤 6：更新 Schema

本轮 **无需更新 Schema**。

原因：修改集中在 section 过滤、claim 后处理、dedupe、entity normalize，以及 route 观测补充；现有 schema 已允许这些字段与结构。

---

## 步骤 7：小步修改代码并执行最小相关回归

### Slice G — Phase1 precision 收敛 / same-run CLI 可完成性

#### 实际修改

- `paper_claim_graph/phase0/sectioning.py`
  - 扩大 `METHODS` / `METADATA` / `RESULTS` 关键词覆盖。
  - 把 `Protocol and Reporting Guidelines`、`Search Strategy`、`Bias Assessment`、`Data Extraction`、`Resource Availability`、`Disclosure`、标题重复等 heading 收敛到 skip / metadata。
- `paper_claim_graph/phase1/extract_claims.py`
  - 增加 background / generic prior-knowledge 拒绝规则。
  - 按 section type 收紧 `max_claims`。
  - live 输出改为按 salience 排序后截断。
  - fuzzy dedupe 前先做 stronger filtering。
  - Phase1 live 调用改为 **并发 chunk 处理**，以降低 same-run 3-paper CLI 的 wall-clock。
  - `route.*live_calls` 改为 **chunk 级 coverage**；同时新增 `api_attempt_count/api_success_count/api_failed_count` 记录 raw retry 情况。
- `paper_claim_graph/phase1/dedupe.py`
  - 从 exact-text dedupe 升级为 similarity + section-priority dedupe，优先保留 `RESULTS > CONCLUSION > ABSTRACT > DISCUSSION > INTRO > OTHER`。
- `paper_claim_graph/phase1/extract_entities.py`
  - 规范剂量型药物实体（如 `liraglutide 1.8mg -> liraglutide`），消除 duplicate canonical names。

#### 最小相关真实回归 1：3-paper Phase0 过滤收敛

命令：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root 'C:/Users/21983/.paper-claim-graph/quality-reclaim-3paper'
```

结果：PASS，run_id=`9e099671-2012-44eb-b119-e404bd0624dc`

关键摘要：

- `421d...`：priority counts 从旧 `{'0':14,'1':3,'2':22}` 收敛到 `{'0':27,'1':8,'2':4}`
- `6b09...`：`2.1 Study design` / `2.2 Data collection` 后续再纳入 METHODS 规则
- `d93e...`：priority counts 从旧 `{'0':7,'1':2,'2':21}` 收敛到 `{'0':17,'1':11,'2':2}`

#### 最小相关真实回归 2：单篇代表 paper Phase1 precision

命令：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-id 6b096273-6ddd-406f-838d-753be2b99ff0
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 70d3eff4-3b0c-4ec8-806a-ac81a1d22824
```

结果：PASS

关键摘要：

- `priority_chunk_count=10`
- `claim_count=13`（从 v2 代表 paper 的 `34` 显著收敛）
- `by_section_type={'ABSTRACT':2,'INTRO':1,'RESULTS':6,'DISCUSSION':3,'CONCLUSION':1}`
- `phase1 gate=PASS`

#### 最小相关真实回归 3：同一 run_id 的 3-paper 官方 CLI 全链路

官方 CLI 路径：

```bash
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root 'C:/Users/21983/.paper-claim-graph/quality-reclaim-3paper'
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 3ff80aed-b9cc-43e5-9e12-0b13dc84d346
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 3ff80aed-b9cc-43e5-9e12-0b13dc84d346
export PAPER_CLAIM_GRAPH_PRIVATE_CONFIG='C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json' && .venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 3ff80aed-b9cc-43e5-9e12-0b13dc84d346
```

结果：**PASS（正式 same-run CLI 证据已形成）**

阶段耗时：

- `phase0 ≈ 82.2s`
- `phase1 ≈ 1480.9s`
- `phase2 ≈ 8.5s`
- `phase3 ≈ 1.1s`

关键 artifacts：

- `runs/3ff80aed-b9cc-43e5-9e12-0b13dc84d346/graph/phase2/{graph,relations,confidence}.json`
- `runs/3ff80aed-b9cc-43e5-9e12-0b13dc84d346/reports/phase3/{clusters,matrix,controversy-report}.json`

关键结论：

- `manifest.invalid_run=false`
- Phase1 三篇 gate 全 PASS
  - `421d... claim_count=22`
  - `6b09... claim_count=13`
  - `d93e... claim_count=31`
- Phase2 gate：PASS
  - `claim_count=66`
  - `relation_count=2`
  - `relation_counts={'INDEPENDENT':2}`
  - `converged=true`
- Phase3 gate：PASS
  - `cluster_count=2`
  - `multi_paper_cluster_ratio=1.0`
  - `matrix.column_count=3`
  - `controversy_count=0`

#### 本轮瓶颈

- **主瓶颈仍是 Phase1 live LLM wall-clock**：3-paper same-run `phase1` 约 `24.7 分钟`，明显高于进入 formal testing 前的实用时限。
- 具体表现：
  - `421d... api_attempt_count=24, api_failed_count=3`
  - `6b09... api_attempt_count=18, api_failed_count=1`
  - `d93e... api_attempt_count=30, api_failed_count=2`
- 说明：same-run 不再是“立即报错型”问题，已能完整到 `phase3`；但 `phase1` 仍是主要吞吐瓶颈。

---

## 步骤 8：接入日志

### 日志触点

- `phase1:route`
- `phase1:paper`
- `phase2:route`
- `phase2:summary`
- `phase3:route`
- `phase3:summary`

### 关键字段

- `provider_tier`
- `sdk_family`
- `degraded`
- `attempted_live_calls` / `successful_live_calls`（chunk 级）
- `api_attempt_count` / `api_failed_count`（raw retry）
- `artifact_path`

### 预期输出

- execute 期间可同时看见 chunk 级 coverage 与 raw API 抖动，不需要泄露 secret。

---

## 步骤 9：接入 Schema 校验

### 校验位置

- `cli.py::_write_validated_json()`
- `validators.validate_input(..., strict=True)`
- `validators.validate_file(..., strict=True)`

### 覆盖范围

- Phase0：`sections/chunks/tables/figures.json`
- Phase1：`claims/evidences/entities.json`
- Phase2：`graph/relations/confidence.json`
- Phase3：`clusters/matrix/controversy-report.json`

本轮未新增 schema 文件；仍全部走真实文件级严格校验。

---

## 步骤 10：回写 execute-report

- 已写入：`docs/cards/2026-03-27-quality-reclaim/execute-report-v3.md`

---

## 步骤 11：Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 本轮完成 Phase1 precision 收敛、Phase1 route 观测补强，并拿到 same-run 3-paper 官方 CLI 到 phase3 的正式回归证据。 |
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
- docs 更新：PASS（观测语义补充）
- Schema 更新：无需更新
- 小步修改与最小相关回归：PASS
- 日志接入：PASS
- Schema 校验接入：PASS
- execute-report 回写：PASS
- Git 提交：未执行（按用户要求）

### 本轮新增 gate 状态

| Gate | 状态 | 说明 |
|------|------|------|
| Phase1 precision 收敛（代表 paper） | PASS | 代表 paper 从 `34` claims 收敛到 `13` claims。 |
| same-run 3-paper 官方 CLI 到 phase3 | PASS | `run_id=3ff80aed-b9cc-43e5-9e12-0b13dc84d346` 已完整通过 `phase0→phase3`。 |
| same-run 3-paper Phase2 hard gate | PASS | `relation_count=2`、`claim_count=66`、`converged=true`。 |
| same-run 3-paper Phase3 hard gate | PASS | `cluster_count=2`、`multi_paper_cluster_ratio=1.0`、`controversy_count=0`。 |
| Phase1 overclaim 风险 | WARNING | `d93e... claim_count=31`，仍略高于系统综述 `>30` 预警阈值。 |
| same-run phase1 wall-clock | WARNING | 3-paper `phase1 ≈ 24.7 分钟`，仍偏慢。 |

### 未完成项

1. `d93e...` 仍有 `31` 条 claims，说明 discussion / result secondary sections 还可继续压缩。
2. same-run 3-paper 虽已 PASS，但 `phase1` wall-clock 仍偏高；扩到 `paper-limit > 3` 或 `10-paper` 前，需继续做吞吐优化。
3. 本轮未触达 card stop criteria 的更大样本（特别是 `paper-limit 10`）。

### 建议

- **建议主 agent：继续 executing**
- 原因：3-paper official same-run 已从“缺正式证据”提升为 PASS，但 `d93e... claim_count=31` 与 `phase1 ≈ 24.7 分钟` 仍不足以直接进入 formal testing。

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
