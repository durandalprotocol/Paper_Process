# Paper Claim Graph Environment

## 环境拓扑

当前仓库默认运行环境：

- Windows PowerShell
- Python 3.11+
- 项目级 `.venv\Scripts\python.exe`
- 真实输入目录 `paper-assets/`
- 真实输出目录 `runs/`
- JSON Schema 合同目录 `schemas/`
- docs-first / card-first workflow

## 配置来源边界

### 允许的 provider 配置来源

1. 环境变量
2. 仓库内 `credentials/credentials.json`
3. repo 外本地私有 JSON 配置文件（由环境变量指定路径，兼容旧流程，可选）

默认优先级：**环境变量 > 仓库内 credentials > `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向的可选私有 JSON**。

### 禁止事项

- 禁止把明文 API key 写入 repo
- 禁止把私有 endpoint 写入 docs、cards、artifacts、runs
- 禁止把 provider 原始响应全文写入运行产物
- 禁止在 docs / report / 日志中复写任何真实 secret；若凭据曾暴露，只能提醒轮换

## 环境变量分组

| 组 | 作用 | 常见字段示例 | 允许写入 repo 吗 |
|----|------|--------------|------------------|
| `L1_*` | 一级 LLM provider | `L1_PROVIDER` `L1_MODEL` `L1_BASE_URL` `L1_API_KEY` | 否 |
| `L2_*` | 二级 LLM provider | `L2_PROVIDER` `L2_MODEL` `L2_BASE_URL` `L2_API_KEY` | 否 |
| `L3_*` | 三级 LLM provider | `L3_PROVIDER` `L3_MODEL` `L3_BASE_URL` `L3_API_KEY` | 否 |
| `OCR_*` | OCR / vision provider | `OCR_PROVIDER` `OCR_MODEL` `OCR_BASE_URL` `OCR_API_KEY` | 否 |
| `EMBEDDING_*` | embedding provider | `EMBEDDING_PROVIDER` `EMBEDDING_MODEL` `EMBEDDING_BASE_URL` `EMBEDDING_API_KEY` | 否 |
| `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` | 可选兼容私有配置路径 | 指向本地 JSON 文件 | 否 |

说明：

- 文档与代码只记录结构和字段名，不记录真实值
- 若未设置环境变量，runtime 应直接回落到仓库内 `credentials/credentials.json`
- 若 provider 未配置，CLI 必须进入安全降级或明确失败路径
- Phase0/Phase1 在未配置 live provider 时仍可运行，但只能产出 degraded 路径
- manifest / 日志只允许记录 `provider_tier`、`degraded` 与脱敏后的 provider/model 摘要，不记录真实 `api_key` 或完整私有 endpoint

## Provider SDK 路由约束

运行时 provider SDK 路由必须结合 **provider + base_url surface + model family** 决定，不能只看模型名：

| 场景 | SDK 路由 | 说明 |
|------|----------|------|
| `Foxcode/newcli + https://code.newcli.com/gemini + gemini-*` | Gemini SDK / generateContent | 固定 `apiVersion=v1beta`，使用自定义 `httpx` client，`http2=False` |
| `Deepseek + deepseek-*` | OpenAI SDK / chat.completions | 保持 OpenAI-compatible 路由 |
| `Foxcode/newcli codex + gpt-5.4` | 直连 `httpx` /responses SSE | 不依赖顶层 `instructions`；约束放进 `input[]` 的 `developer/system` message；最终结果从 `response.completed.output_text` 提取；保留 `text.format.type=json_object` |
| `OpenRouter + google/gemini-*` | OpenAI SDK | 虽然模型名含 `gemini`，但 surface 是 OpenAI-compatible，不能切到 Gemini SDK |
| 其他 `OpenAI-compatible` chat/responses provider | OpenAI SDK | 运行时可推导 SDK 所需请求基路径，但不回写用户配置 |
| 未识别 / 未就绪 provider | degraded / safe-failure | 不伪造 live 成功 |

依赖说明：当前运行时依赖 `openai` 与 `google-genai`；`requirements.txt` 必须与此保持一致。

## `credentials/credentials.json` 标准用途与边界

仓库提供 `credentials/credentials.json` 作为**正式默认 runtime 配置源**，帮助用户按当前约定准备 `L1`、`L2`、`L3`、`OCR`、`EMBEDDING` 五组 provider 字段：

- `provider`
- `model`
- `base_url`
- `api_key`

关键边界：

1. 该文件可被 runtime 直接读取，但不得把 secret 原文回写到 docs、cards、artifacts、runs、日志或测试输出。
2. `.gitignore` 已忽略 `credentials/*.json`；正式运行不再要求先桥接到 repo 外路径。
3. `paper_claim_graph/config.py` 会优先读取环境变量；若缺失则回落到仓库内 `credentials/credentials.json`；仅在上述字段仍缺失时才再读取 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向的可选私有 JSON。
4. `private-config-bridge` 仍可用于导出兼容文件，但不再是标准执行前提。
5. 若用户曾在对话或其他介质暴露 key，只能在报告中提醒“建议轮换已暴露凭据”，不得复写原值。

### 可选导出流程（非必需）

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli private-config-bridge --source credentials/credentials.json
```

## Bootstrap

```powershell
python -m pip install -r requirements.txt
if (Test-Path .venv\Scripts\python.exe) { '.venv ready' } else { 'missing .venv' }
```

## 运行前检查命令

```powershell
Get-Location
.venv\Scripts\python.exe --version
if (Test-Path paper-assets) { 'paper-assets ready' } else { 'missing paper-assets' }
if (Test-Path runs) { 'runs ready' } else { 'missing runs' }
if (Test-Path schemas) { 'schemas ready' } else { 'missing schemas' }
if (Test-Path .opencode\runtime\current-phase.json) { 'phase runtime ready' } else { 'missing current-phase.json' }
```

## Phase0 并发运行边界

- `phase0` 默认启用 paper-level 并发，默认上限为 `min(5, paper_count)`。
- 可通过 CLI 参数 `--paper-concurrency-limit <N>` 覆盖；`1` 表示显式回退到串行基线。
- `manifest.concurrency_stats.paper_max` / `paper_avg` 与 `logs/*/index.json` 中的 `phase0:paper_start` / `phase0:paper` 共同作为真实并发证据。
- 任何并发提速都不得减少 `priority>0` coverage，也不得把 full paper 冒充 abstract-only。

## 真实命令入口

| 场景 | 命令 | 期望 |
|------|------|------|
| 编译快检 | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | 通过 |
| Schema 列举 | `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | 输出非空 schema 列表 |
| 单篇 Phase0 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | 生成单 run 的 phase0 artifacts |
| 单篇 Phase0（live OCR） | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | `figures.json` / manifest / logs 出现脱敏 live OCR route |
| 单篇 Phase1（live LLM） | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id>` | `claims.json` / manifest / logs 出现脱敏 live LLM route |
| provider readiness / 脱敏摘要 | `env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG .venv\Scripts\python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"` | 输出各 tier 的 `live_ready`、`provider`、`model`、`sdk_family`、`request_mode`、`config_source` 脱敏摘要 |
| repo 内 credentials 可选导出 | `.venv\Scripts\python.exe -m paper_claim_graph.cli private-config-bridge --source credentials/credentials.json` | 输出 repo 外桥接文件路径；仅用于兼容/导出 |
| 3 篇代表集 | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3` | 生成 phase0~3 artifacts |
| 10 篇 MVP | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10` | 生成可回放的 MVP 全量运行产物 |

## 可选私有配置建议

推荐用 repo 外路径，例如：

```text
%USERPROFILE%/.paper-claim-graph/config.json
```

并通过：

```powershell
$env:PAPER_CLAIM_GRAPH_PRIVATE_CONFIG = "$env:USERPROFILE/.paper-claim-graph/config.json"
```

代码只读取，不回写；但正式默认源仍是仓库内 `credentials/credentials.json`。

## 运行约束

- `paper-assets/` 仅作为真实输入
- `runs/<run_id>/` 仅作为运行输出
- execute 可使用 replay 做高频回归
- formal test 必须使用非 replay 真实数据
- runtime 标准配置源是仓库内 `credentials/credentials.json`；环境变量可覆盖；repo 外私有配置仅作可选兼容补充
- 若 live provider / OCR 已配置，运行产物必须只记录脱敏 route/summary，不记录真实值
- 若 live provider / OCR 未配置或 live 调用失败，execute 可以保留 degraded 产物，但必须明确标记限制
