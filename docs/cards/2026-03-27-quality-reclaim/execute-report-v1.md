# Execute Report v1 — Quality Reclaim

## 步骤 1：确认收到的计划、phase 与 card

### card 校验通过

| 项目 | 结果 |
|------|------|
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v1.md` |
| card 存在 | 是 |
| 最新性 | 是（当前目录仅 `card-v1.md`） |
| PLAN_LOCKED | `true` |
| validation-targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` 存在 |
| `.opencode/runtime/current-phase.json` | 已读取；`workflow=debug_fix`、`phase=executing` |

### 计划确认

| 项目 | 内容 |
|------|------|
| 当前 phase | `executing` |
| card 主题与版本 | `Quality Reclaim Debug Plan Card v1` |
| 计划意图类型 | `debug_fix / Quality Reclaim Loop` |
| 文档更新项 | `README.md`、`ENVIRONMENT.md`、`docs/validation.md`、`docs/api-spec.md` |
| Schema 更新项 | `schemas/phase0-{sections,chunks,tables,figures}.schema.json`、`schemas/phase1-{claims,evidences,entities}.schema.json` |
| 代码修改项 | `paper_claim_graph/config.py`、`cli.py`、`phase0/*`、`phase1/*` |
| 日志要求 | 保留 `provider_tier`、`sdk_family`、`artifact_path`、invalid-run 阻断语义 |
| 校验要求 | 每组强相关改动后做真实最小回归；formal test 留给后续 `python-test` |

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

### replay 资产检查

| 项目 | 结果 |
|------|------|
| `replay-plan-vN.md` | 当前 card 目录不存在 |
| `replay-sources-vN.md` | 当前 card 目录不存在 |
| `replay-report-vN.md` | 当前 card 目录不存在 |
| `artifacts/regression-profile.json` | 当前 card 目录不存在 |
| 结论 | 本次 `debug_fix` execute 不依赖 replay；高频回归全部使用真实命令，formal test 仍保留给后续 `python-test`，且必须使用非 replay 真实数据 |

---

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

### 已更新

- `README.md`：新增 `private-config-bridge` 入口、repo 内模板到 repo 外桥接边界、invalid run 语义。
- `ENVIRONMENT.md`：将推荐迁移流程改为受控桥接命令；明确 repo 内路径直读仍被拒绝。
- `docs/validation.md`：新增桥接、invalid-run、phase gate 阻断说明。
- `docs/api-spec.md`：新增 `private-config-bridge` 命令与 `blocked_after_phase` / `gate_failures[]` 语义。

### 明确无需更新

- `AGENTS.md`：本轮不改变 agent delegation / workflow 规则，仅改变运行时代码与 CLI 契约，因此保持不变。

---

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 增补桥接入口、repo 外 secret 边界、invalid-run 语义。 |
| AGENTS.md 更新 | P0 | 无需更新 | 本轮无 agent 控流/委派规则变更。 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 用受控桥接替代手工复制示例，并保留 repo 内路径拒绝边界。 |
| docs/* 更新 | P0 | 完成 | `docs/validation.md`、`docs/api-spec.md` 已同步。 |
| Schema 更新 | P1 | 完成 | Phase0/Phase1 合同补齐 typed fields。 |
| 代码修改 | P1 | 完成（本轮范围内） | 已落地 Slice A~D；Phase2/Phase3 仍留待下一轮。 |

P0 结论：**已满足，允许继续执行代码修改。**

---

## 步骤 6：更新 Schema

### 已更新 Schema

- `schemas/phase0-sections.schema.json`
  - 新增 `heading_norm` / `section_type` / `priority` / `skip_reason`
- `schemas/phase0-chunks.schema.json`
  - 新增 `chunk_type` / `char_start` / `char_end`
- `schemas/phase0-tables.schema.json`
  - 新增 `headers[]` / `rows[][]` / `section_id` / `section_type` / `text_summary`
- `schemas/phase0-figures.schema.json`
  - 新增 `image_id` / `file` / `section_id` / `section_type` / `type`
- `schemas/phase1-claims.schema.json`
  - 对齐 `direction` / `exact_quote` / `drugs` / `stats` / `strength` / `sig_flag` / `char_start` / `char_end`
- `schemas/phase1-evidences.schema.json`
  - 对齐 `exact_quote` / `stance` / `type` / `strength` / `char_start` / `char_end`
- `schemas/phase1-entities.schema.json`
  - 新增 `entity_type`

### 本轮未更新

- `schemas/phase2-*`
- `schemas/phase3-*`

原因：本轮执行聚焦 card 明确优先级 A~D，先打通配置接线、P0、P1 与 gate 语义。

---

## 步骤 7：小步修改代码并执行最小相关回归

### Slice A — 私有配置受控桥接 / readiness 接线

#### 实际修改

- `paper_claim_graph/config.py`
  - 保留 repo 内 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 直读拒绝逻辑
  - 新增 `bridge_private_config()`
  - 新增 `load_private_config_from_path()`
- `paper_claim_graph/cli.py`
  - 新增 `private-config-bridge` CLI 子命令

#### 最小相关真实回归

1. `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` → PASS
2. `.venv\Scripts\python.exe -m paper_claim_graph.cli private-config-bridge --source credentials/credentials.json` → PASS，输出 repo 外路径 `C:/Users/21983/.paper-claim-graph/bridged-private-configs/credentials-af86ff55c179.json`
3. `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=credentials/credentials.json .venv\Scripts\python.exe -c "from paper_claim_graph.config import load_config; load_config()"` → PASS（按预期失败），仍报 repo 内私有配置路径被拒绝
4. `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<bridge> .venv\Scripts\python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"` → PASS，`L1/L2/L3/OCR/EMBEDDING` 全部 `live_ready=true`

### Slice B — Phase0 清洗 / section typing / filter / chunk-table-figure contracts

#### 实际修改

- `paper_claim_graph/phase0/clean.py`
- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase0/chunking.py`
- `paper_claim_graph/phase0/tables.py`
- `paper_claim_graph/phase0/figures.py`
- `paper_claim_graph/cli.py`（phase0 调用链适配）

#### 最小相关真实回归

1. `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<bridge> .venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-id 6b096273-6ddd-406f-838d-753be2b99ff0` → PASS，run_id=`0d52e858-37e8-46ca-966a-a3757d6601b9`
2. Phase0 gate 脚本（真实读取 `runs/0d52e858-.../papers/.../phase0/*.json`）→ PASS

#### 关键结果摘要

- `latex_hits=[]`
- `broken_hits=[]`
- `priority_zero_chunk_ids=[]`
- `section_chunk_count=13`
- `section_chunk_lengths_ok=true`
- `table_contract_ok=true`
- `figure_contract_ok=true`

### Slice C — Phase1 覆盖式抽取 / claim-evidence-entity schema 对齐 / 后处理

#### 实际修改

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_evidence.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `paper_claim_graph/cli.py`（phase1 调用链适配与 gate 写回）

#### 最小相关真实回归

1. `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<bridge> .venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 0d52e858-37e8-46ca-966a-a3757d6601b9` → PASS
2. Phase1 gate 脚本（真实读取 `runs/0d52e858-.../papers/.../phase1/*.json`）→ PASS

#### 关键结果摘要

- `attempted_live_calls=16`
- `successful_live_calls=16`
- `priority_chunk_count=13`
- `claim_count=34`
- `missing_claim_fields=[]`
- `claims_without_evidence=[]`
- `latex_in_evidence=false`
- `bad_entities=[]`
- `type_diversity=5`

说明：claim 数量已从历史代表 run 的 `2` 提升到 `34`；对当前单篇代表 paper 的 execute 目标，P1 hard gate 已打通。数量偏高（超过系统综述推荐上限 30）仍是下一轮可继续收敛项，但不构成本轮 hard-fail。

### Slice D — phase gate / invalid run 语义

#### 实际修改

- `paper_claim_graph/cli.py`
  - phase0 / phase1 gate 结果写回 `manifest.json`
  - 新增 `invalid_run` / `blocked_after_phase` / `gate_failures[]` 写回
  - `phase2` 在进入前强制验证 Phase1；旧 run / schema 不符时阻断

#### 最小相关真实回归

1. `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id 44845836-5766-43a8-a869-f4ec1f8956cc` → PASS（按预期阻断）
2. 验证 `runs/44845836-5766-43a8-a869-f4ec1f8956cc/manifest.json` → PASS，新增：
   - `"invalid_run": true`
   - `"blocked_after_phase": "phase1"`
   - `"gate_failures": ["phase1-artifacts"]`

---

## 步骤 8：接入日志

### 日志触点

- `phase0:route` / `phase1:route`
- `phase0:artifact` / `phase1:artifact`
- `phase0:paper` / `phase1:paper`
- `phase2:start` 阻断前日志

### 关键字段

- `provider_tier`
- `sdk_family`
- `artifact_path`
- `paper_id`
- `degraded`
- `run_id`

### 预期输出

- 真实 live 路径只输出脱敏 route 摘要，不输出 secret
- gate 阻断通过 manifest 字段 `invalid_run` / `blocked_after_phase` / `gate_failures[]` 闭环沉淀

---

## 步骤 9：接入 Schema 校验

### 校验位置

- `cli.py::_write_validated_json()`
- `validators.validate_input(..., strict=True)`
- `validators.validate_file(..., strict=True)`

### 覆盖范围

- Phase0：`sections.json` / `chunks.json` / `tables.json` / `figures.json`
- Phase1：`claims.json` / `evidences.json` / `entities.json`
- Phase2 gate：读取旧 run 时，如 schema 不匹配，直接阻断并标记 invalid run

---

## 步骤 10：回写 execute-report

- 已写入：`docs/cards/2026-03-27-quality-reclaim/execute-report-v1.md`

---

## 步骤 11：Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 本轮已完成桥接、P0、P1、gate 语义修复，并更新 README / ENVIRONMENT / docs。 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行**（用户明确要求不要提交 git commit） |

---

## 步骤 12：输出执行报告

### 当前结论

- card 校验：PASS
- phase 确认：PASS（`executing`）
- 计划锁定状态：PASS（`PLAN_LOCKED=true`）
- replay 资产确认：当前不存在，且本次 execute 不依赖 replay
- regression profile 确认：当前不存在，formal test 仍留给后续 `python-test`
- 虚拟环境确认：PASS
- README 更新：PASS
- AGENTS 更新：无需更新
- ENVIRONMENT 更新：PASS
- docs 更新：PASS
- Schema 更新：PASS（限 Phase0/Phase1）
- 小步修改与最小相关回归：PASS
- 日志接入：PASS
- Schema 校验接入：PASS
- execute-report 回写：PASS
- Git 提交：未执行（按用户要求）

### 未完成项

1. `paper_claim_graph/phase2/*` 仍是旧的轻量实现，尚未对齐 human authority 的图构建 / 关系 / 置信传播 hard gates。
2. `paper_claim_graph/phase3/*` 尚未对齐 cluster / matrix / controversy-report 正式合同。
3. 单篇代表 paper 的 claim 数目前为 `34`，虽已通过本轮 hard gate，但仍高于系统综述推荐上限，下一轮可继续做 precision 收敛。

### 执行检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在（明确当前无 replay 资产且本轮不依赖）
- [x] regression profile 确认章节存在（明确当前无）
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在（AGENTS 明确无需更新）
- [x] 小步修改与最小相关回归章节存在
- [x] execute-report 回写章节存在
- [x] Git 提交章节存在
- [x] 执行检查清单存在
