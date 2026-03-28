# Execute Report v5 — Quality Reclaim

## 步骤 1：确认收到的计划、phase 与 card

### card 校验通过

| 项目 | 结果 |
|------|------|
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v1.md` |
| card 存在 | 是 |
| 最新性 | 是（当前目录仅 `card-v1.md`） |
| PLAN_LOCKED | `true` |
| validation-targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` 存在 |
| `.opencode/runtime/current-phase.json` | 已读取；`workflow=debug_fix`、`phase=executing`、`plan_locked=true` |

### 计划确认

| 项目 | 内容 |
|------|------|
| 当前 phase | `executing` |
| card 主题与版本 | `Quality Reclaim Debug Plan Card v1` |
| 计划意图类型 | `debug_fix / Quality Reclaim Loop` |
| 文档更新项 | `README.md`、`ENVIRONMENT.md`、`docs/api-spec.md`、`docs/validation.md`、`docs/logging.md` |
| Schema 更新项 | 无 |
| 代码修改项 | `paper_claim_graph/config.py`、`paper_claim_graph/providers/openai_compatible.py`、`paper_claim_graph/providers/gemini_native.py`、`paper_claim_graph/providers/llm_router.py`、`paper_claim_graph/providers/ocr_router.py`、`paper_claim_graph/cli.py` |
| 日志要求 | `phase0:route` / `phase1:route` / `phase0:paper` / `phase1:paper` 增补 `request_mode`、`request_path`、`config_source` |
| 校验要求 | 先验证仓内 `credentials/credentials.json` 直读 readiness，再分别做 Deepseek / OCR Gemini / gpt-5.4 最小真实调用；仅当 1~4 全 PASS 才继续 5-paper CLI |

### 本轮 executing override

1. 用户最新 override **高于** 旧 execute 边界，已覆盖 card/历史报告中“正式运行依赖 repo 外 private config / bridge”的旧边界。
2. runtime 新标准改为：**环境变量覆盖优先；若无 env，则直接读取仓内 `credentials/credentials.json`；`PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 与 `private-config-bridge` 仅保留为可选兼容入口**。
3. 本轮报告仅记录脱敏 provider / SDK / endpoint 摘要；**不**复写任何 secret 原文。若凭据曾在对话中暴露，建议后续轮换已暴露凭据。

---

## 步骤 2：确认虚拟环境

```bash
pwd && if [ -f .venv/Scripts/python.exe ]; then ls -l .venv/Scripts/python.exe; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe` 存在
- `VIRTUAL_ENV=`（未预激活；本轮真实命令全部显式使用 `.venv/Scripts/python.exe`）

---

## 步骤 3：确认 validation-targets / replay 资产 / regression profile / 数据来源卡

### 已读取

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-27-quality-reclaim/card-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v4.md`

### replay 资产检查

| 项目 | 结果 |
|------|------|
| `replay-plan-vN.md` | 当前 card 目录不存在 |
| `replay-sources-vN.md` | 当前 card 目录不存在 |
| `replay-report-vN.md` | 当前 card 目录不存在 |
| `artifacts/regression-profile.json` | 当前 card 目录不存在 |
| 结论 | 当前 debug workflow 的 execute 不依赖 replay；本轮结论全部来自真实命令，formal test 仍需后续使用非 replay 真实数据 |

---

## 步骤 4：更新 README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

### 已更新

- `README.md`
  - 把仓内 `credentials/credentials.json` 提升为正式默认 runtime 源。
  - 写明优先级：`env > repo credentials > optional private config`。
  - 写明 Deepseek=`OpenAI SDK/chat.completions`、Gemini OCR=`Gemini SDK/generateContent`、gpt-5.4=`OpenAI SDK/responses`。
- `ENVIRONMENT.md`
  - 替换旧的“repo 外 private config 才是正式源”边界。
  - 写明 Gemini OCR 固定 `apiVersion=v1beta`、自定义 `httpx` client、`http2=False`。
- `docs/api-spec.md`
  - 写明 provider route 摘要包含 `request_mode` / `request_path`。
  - 写明 gpt-5.4/newcli codex 必须走 `/responses`。
- `docs/validation.md`
  - 把 readiness/live route 验证改为默认直接验证仓内 credentials。
  - 要求输出 `config_source` / `request_mode` / `request_path`。
- `docs/logging.md`
  - 新增 `request_mode` / `request_path` / `config_source` 日志字段约定。

### 明确无需更新

- `AGENTS.md`：本轮未改变 agent / phase 控流规则。

---

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 已替换旧 repo 外配置边界并写明 provider SDK / endpoint 路由。 |
| AGENTS.md 更新 | P0 | 无需更新 | 本轮未改 agent 控流。 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 已同步仓内 credentials 标准、Gemini OCR 固定接线、gpt-5.4 responses 路径。 |
| docs/* 更新 | P0 | 完成 | 已同步 `api-spec` / `validation` / `logging`。 |
| Schema 更新 | P1 | 无需更新 | 本轮不改 schema。 |
| 代码修改 | P1 | 完成 | 已落地配置源优先级、SDK / endpoint 路由与 responses/Gemini 接线。 |

P0 结论：**已满足，允许继续执行代码修改。**

---

## 步骤 6：更新 Schema

本轮 **无需更新 Schema**。

原因：变更集中在配置读取、provider route、responses / Gemini SDK 调用与日志字段写出；现有 schema 未要求固定 route 子字段结构。

---

## 步骤 7：小步修改代码并执行最小相关回归

### Slice I — 仓内 credentials 标准化 + provider SDK / endpoint 路由修正

#### 实际修改

- `paper_claim_graph/config.py`
  - 新增仓内 `credentials/credentials.json` 正式默认读取逻辑。
  - 新增优先级：`env > repo_credentials > optional private_config`。
  - 允许 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=credentials/credentials.json` 作为兼容入口，不再触发旧 repo 内路径报错。
  - `manifest_provider_summary()` 新增 `config_source` / `request_mode` / `request_path`。
- `paper_claim_graph/providers/openai_compatible.py`
  - 按 `describe_provider_sdk()` 选择 `chat.completions` 或 `responses`。
  - 新增 OpenAI Responses stream 读取与 final/fallback JSON 提取逻辑。
- `paper_claim_graph/providers/gemini_native.py`
  - 固定 `api_version="v1beta"`。
  - 使用自定义 `httpx.Client(http2=False)`。
- `paper_claim_graph/providers/llm_router.py`
  - route 摘要增加 `config_source` / `request_mode` / `request_path`。
- `paper_claim_graph/providers/ocr_router.py`
  - OCR route 摘要增加 `config_source` / `request_mode` / `request_path`。
- `paper_claim_graph/cli.py`
  - `phase0:route` / `phase1:route` / `phase0:paper` / `phase1:paper` 真实日志写出新增 route 字段。

#### 最小相关真实回归 1：编译快检

命令：

```bash
.venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py
```

结果：**PASS**

#### 最小相关真实回归 2：readiness 直接使用仓内 credentials（无 repo 外 private config）

命令：

```bash
env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG -u L1_PROVIDER -u L1_MODEL -u L1_BASE_URL -u L1_API_KEY -u L2_PROVIDER -u L2_MODEL -u L2_BASE_URL -u L2_API_KEY -u L3_PROVIDER -u L3_MODEL -u L3_BASE_URL -u L3_API_KEY -u OCR_PROVIDER -u OCR_MODEL -u OCR_BASE_URL -u OCR_API_KEY -u EMBEDDING_PROVIDER -u EMBEDDING_MODEL -u EMBEDDING_BASE_URL -u EMBEDDING_API_KEY .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False, indent=2))"
```

结果：**PASS**

关键摘要：

- `repo_credentials_path_present=true`
- `private_config_path_present=false`
- `L1/L2/L3/OCR/EMBEDDING` 全部 `live_ready=true`
- `config_source` 全部为 `repo_credentials`
- `L2/Deepseek -> openai-compatible + chat.completions`
- `OCR/Gemini -> gemini-native + generate_content`
- `L3/gpt-5.4 -> openai-compatible + responses`

#### 最小相关真实回归 3：旧 repo 外边界已被 override 覆盖

命令：

```bash
env -u L1_PROVIDER -u L1_MODEL -u L1_BASE_URL -u L1_API_KEY -u L2_PROVIDER -u L2_MODEL -u L2_BASE_URL -u L2_API_KEY -u L3_PROVIDER -u L3_MODEL -u L3_BASE_URL -u L3_API_KEY -u OCR_PROVIDER -u OCR_MODEL -u OCR_BASE_URL -u OCR_API_KEY -u EMBEDDING_PROVIDER -u EMBEDDING_MODEL -u EMBEDDING_BASE_URL -u EMBEDDING_API_KEY PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="credentials/credentials.json" .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
```

结果：**PASS**

结论：旧的“repo 内路径必须报错”边界已被用户 override 替换；当前 runtime 会把仓内 `credentials/credentials.json` 视为合法正式源。

#### 最小相关真实回归 4：Deepseek 最小真实调用

命令：

```bash
env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG -u L1_PROVIDER -u L1_MODEL -u L1_BASE_URL -u L1_API_KEY -u L2_PROVIDER -u L2_MODEL -u L2_BASE_URL -u L2_API_KEY -u L3_PROVIDER -u L3_MODEL -u L3_BASE_URL -u L3_API_KEY -u OCR_PROVIDER -u OCR_MODEL -u OCR_BASE_URL -u OCR_API_KEY -u EMBEDDING_PROVIDER -u EMBEDDING_MODEL -u EMBEDDING_BASE_URL -u EMBEDDING_API_KEY .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, describe_provider_sdk; from paper_claim_graph.providers.openai_compatible import call_chat_json; cfg=load_config(); group=cfg['groups']['L2']; route=describe_provider_sdk(group); payload, meta = call_chat_json(group, system_prompt='Return valid JSON only.', user_content='Return {\"ping\":\"pong\",\"provider\":\"deepseek\"}.', expected_json_keys=('ping',), json_mode=True, temperature=0.0, max_tokens=64, timeout=90); print(json.dumps({'route': route, 'payload': payload, 'meta': meta}, ensure_ascii=False, indent=2))"
```

结果：**PASS**

关键摘要：

- `route.sdk_family=openai-compatible`
- `route.request_mode=chat.completions`
- 返回 `{"ping":"pong","provider":"deepseek"}`

#### 最小相关真实回归 5：OCR Gemini 最小真实调用（连续 3 次）

命令：

```bash
env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG -u L1_PROVIDER -u L1_MODEL -u L1_BASE_URL -u L1_API_KEY -u L2_PROVIDER -u L2_MODEL -u L2_BASE_URL -u L2_API_KEY -u L3_PROVIDER -u L3_MODEL -u L3_BASE_URL -u L3_API_KEY -u OCR_PROVIDER -u OCR_MODEL -u OCR_BASE_URL -u OCR_API_KEY -u EMBEDDING_PROVIDER -u EMBEDDING_MODEL -u EMBEDDING_BASE_URL -u EMBEDDING_API_KEY .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, describe_provider_sdk; from paper_claim_graph.providers.gemini_native import call_chat_json; cfg=load_config(); group=cfg['groups']['OCR']; route=describe_provider_sdk(group); runs=[]; prompt='Return exactly one JSON object: {\"ping\":\"pong\",\"provider\":\"gemini\"}';\nfor idx in range(3):\n    payload, meta = call_chat_json(group, system_prompt='Return valid JSON only.', user_content=prompt, json_mode=True, temperature=0.0, max_tokens=64, timeout=90)\n    runs.append({'attempt': idx + 1, 'payload': payload, 'meta': meta})\nprint(json.dumps({'route': route, 'runs': runs}, ensure_ascii=False, indent=2))"
```

结果：**PASS**

关键摘要：

- `route.sdk_family=gemini-native`
- `route.request_mode=generate_content`
- `meta.api_version=v1beta`
- 3 次连续返回相同 JSON：`{"ping":"pong","provider":"gemini"}`

#### 最小相关真实回归 6：gpt-5.4 最小真实调用（responses）

命令：

```bash
env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG -u L1_PROVIDER -u L1_MODEL -u L1_BASE_URL -u L1_API_KEY -u L2_PROVIDER -u L2_MODEL -u L2_BASE_URL -u L2_API_KEY -u L3_PROVIDER -u L3_MODEL -u L3_BASE_URL -u L3_API_KEY -u OCR_PROVIDER -u OCR_MODEL -u OCR_BASE_URL -u OCR_API_KEY -u EMBEDDING_PROVIDER -u EMBEDDING_MODEL -u EMBEDDING_BASE_URL -u EMBEDDING_API_KEY .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, describe_provider_sdk; from paper_claim_graph.providers.openai_compatible import call_chat_json; cfg=load_config(); group=cfg['groups']['L3']; route=describe_provider_sdk(group); payload, meta = call_chat_json(group, system_prompt='Return valid JSON only.', user_content='Return {\"ping\":\"pong\",\"provider\":\"gpt-5.4\"}.', expected_json_keys=('ping',), json_mode=True, temperature=0.0, max_tokens=64, timeout=90); print(json.dumps({'route': route, 'payload': payload, 'meta': meta}, ensure_ascii=False, indent=2))"
```

结果：**FAIL**

失败摘要：

- route 判定正确：`openai-compatible + responses`
- 真实调用未得到可用 payload；provider 返回 `ProviderCallError: Your request was blocked.`
- 后续补充检查（OpenAI SDK `responses.create` 非流式、替代 `input` 形态、`models.list`）同样被阻断

#### 本轮 execute 结论

1. **A/C-1/C-2/C-3 已通过**：runtime 已可直接使用仓内 credentials；Deepseek 保持 OpenAI-compatible；OCR Gemini 已稳定走 Gemini-native。
2. **C-4 未通过**：gpt-5.4 的 route 判定与 responses 代码路径已落地，但真实 provider 仍返回 blocked，尚不能宣告 provider 适配稳定。
3. 因为 `1~4` 未全通过，**本轮未继续 5-paper P0-G05 CLI 回归**；当前最高 blocker 先回到 provider 稳定性（L3/gpt-5.4 responses）。

---

## 步骤 8：接入日志

### 日志触点

- `phase0:route`
- `phase1:route`
- `phase0:paper`
- `phase1:paper`

### 关键字段

- `provider_tier`
- `sdk_family`
- `request_mode`
- `request_path`
- `config_source`
- `degraded`
- `artifact_path`

### 本轮说明

- 本轮未修改 `logs.py`。
- 通过 `cli.py` 让 phase0/phase1 真实日志事件携带新增 route 字段，便于后续 formal test 审核 provider 实际 SDK / endpoint 使用情况。

---

## 步骤 9：接入 Schema 校验

### 校验位置

- `cli.py::_write_validated_json()`
- `validators.validate_input(..., strict=True)`
- `validators.validate_file(..., strict=True)`

### 覆盖范围

- 本轮 provider/config 变更未引入 schema 结构变化。
- `compileall` 已通过，schema 入口保持不变。
- 由于 gpt-5.4 最小真实调用未通过，本轮未推进新的 phase0~phase3 CLI run，因此没有新增 run artifact schema 结论。

---

## 步骤 10：回写 execute-report

- 已写入：`docs/cards/2026-03-27-quality-reclaim/execute-report-v5.md`

---

## 步骤 11：Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 本轮完成仓内 credentials 标准化、provider SDK / endpoint 路由修正、Deepseek/OCR 真实验证，并暴露 L3/gpt-5.4 responses 阻断。 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行**（用户明确要求不要 git commit） |

---

## 步骤 12：输出执行报告

### 当前结论

- card 校验：PASS
- phase 确认：PASS（`executing`）
- 计划锁定状态：PASS（`PLAN_LOCKED=true`）
- replay 资产确认：当前不存在，且本轮 execute 不依赖 replay
- regression profile 确认：当前不存在
- 虚拟环境确认：PASS
- README 更新：PASS
- AGENTS 更新：无需更新
- ENVIRONMENT 更新：PASS
- docs 更新：PASS
- Schema 更新：无需更新
- 小步修改与最小相关回归：**PARTIAL PASS**（L3/gpt-5.4 仍 FAIL）
- 日志接入：PASS
- Schema 校验接入：PASS（入口未变）
- execute-report 回写：PASS
- Git 提交：未执行（按用户要求）

### provider 路由结论

| Provider / Tier | 结论 |
|-----------------|------|
| Deepseek (`L1/L2`) | **OpenAI-compatible / chat.completions**，真实最小调用 PASS |
| Gemini (`OCR`) | **Gemini-native / generateContent**，固定 `apiVersion=v1beta` + 自定义 `httpx` client + `http2=False`，3 次真实最小调用 PASS |
| gpt-5.4 (`L3`) | **OpenAI-compatible / responses** 路由已落地，但真实 provider 调用仍被 blocked，当前 FAIL |

### 当前 gate / blocker 状态

| Gate / 项目 | 状态 | 说明 |
|-------------|------|------|
| 仓内 credentials 直读 readiness | PASS | 不依赖 repo 外 private config；5 组 provider 全 live-ready 摘要已输出 |
| 旧 repo 外边界 override 生效 | PASS | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=credentials/credentials.json` 不再触发旧报错 |
| Deepseek 最小真实调用 | PASS | OpenAI-compatible 路径保持稳定 |
| OCR Gemini 最小真实调用 | PASS | Gemini-native 连续 3 次稳定 |
| gpt-5.4 responses 最小真实调用 | FAIL | provider blocked；尚未获得稳定 payload |
| 继续 5-paper P0-G05 | BLOCKED | 按用户规则，provider 适配未稳时先修 provider 稳定性 |

### 未完成项

1. `L3/gpt-5.4` 仍未拿到可用的 responses 真实成功证据。
2. 因为 provider 适配未稳，本轮未继续 5-paper `P0-G05` blocker。
3. formal testing 仍未开始；后续仍必须使用非 replay 真实数据。

### 建议

- **建议主 agent：继续 `executing`**
- 原因：当前最小真实 provider 回归只通过了 Deepseek 与 Gemini OCR；`gpt-5.4/responses` 仍是最高优先级 blocker，尚不满足转 `testing` 条件。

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
