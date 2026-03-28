# Execute Report v6 — Paper Claim Graph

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
| 本次 execute 目标 | 在不改变 provider/base_url-aware SDK 路由、不中断 fallback 的前提下，提高 `L2=Deepseek / deepseek-reasoner / openai-compatible` 的 phase1 structured-output 成功率 |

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
- 计划意图类型：DeepSeek openai-compatible phase1 structured-output 稳定性修复
- 文档更新项：评审 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` / `docs/*` 是否需改；本轮仅回写 execute-report，外部文档无需扩散
- Schema 更新项：本轮无需更新 Schema
- 代码修改项：`paper_claim_graph/providers/openai_compatible.py`、`paper_claim_graph/phase1/extract_claims.py`
- 日志要求：`claims.json` / `manifest.json` / `flow.log` 必须证明 `provider_tier=L2`、`provider=Deepseek`、`model=deepseek-reasoner`、`sdk_family=openai-compatible`、`successful_live_calls=1`
- 校验要求：不得修改 `logs.py` / `validators.py`；不得泄露 repo 外私有配置路径、api key、私有 endpoint

## 3. 虚拟环境确认

已执行：

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
Write-Output ('VIRTUAL_ENV=' + $env:VIRTUAL_ENV)
```

结果：工作目录正确；`.venv\Scripts\python.exe` 存在；`VIRTUAL_ENV` 未预激活，但所有真实命令均显式使用 `.venv\Scripts\python.exe`。

## 4. replay / regression 输入确认

- 已读取 `artifacts/validation-targets.json`
- 已读取 `replay-plan-v1.md`
- 已读取 `replay-sources-v1.md`
- 已读取 `replay-report-v1.md`
- 已读取 `artifacts/regression-profile.json`
- 已读取 `execute-report-v5.md`
- 已读取 `test-report-v4.md`

确认结论：

1. replay 来源真实，execute 可依赖 `paper-assets/*` 与新生成 `runs/<run_id>` 做高频回归。
2. replay 只服务 execute；formal test 仍需非 replay 真实数据。
3. 本轮关键修复目标是 DeepSeek reasoning 模型在 phase1 JSON 输出链路上的稳定性，而不是改动 SDK 路由家族。

## 5. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 已复核；本轮无 CLI / 配置表面变化，无需改正文 |
| AGENTS.md 更新 | P0 | 完成 | 已复核；phase / replay / test 规则不变 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 已复核；私有配置边界、`PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 用法不变 |
| docs/* 更新 | P0 | 完成 | 本轮仅新增 `execute-report-v6.md`；其余 docs 无需扩散 |
| Schema 更新 | P1 | 完成 | 本轮明确无需更新 Schema |
| 代码修改 | P1 | 完成 | 已落地 openai-compatible JSON 提取增强与 reasoner token/timeout 调整 |

P0 已完成，允许继续代码修改。

## 6. Schema 更新

- 本轮未修改 `schemas/*.schema.json`
- 本轮未修改 `validators.py`
- 原因：修复点仅涉及 live provider 调用参数与 JSON 提取鲁棒性，不涉及 artifact 合同变更

## 7. 小步修改与最小相关真实回归

### 7.1 改动组 A：OpenAI-compatible JSON 提取增强

实际修改：

- `paper_claim_graph/providers/openai_compatible.py`
  - 增加对 fenced JSON、`<think>...</think>`、balanced JSON 片段、JSON-like Python 字面量的提取尝试
  - 为 reasoning 模型引入更高的默认 timeout / token 预算下限
  - 当 `message.content` 为空时，允许回退读取 `message.reasoning_content`

最小相关回归：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id b3db2c87-6b28-44e9-beb2-b2518003a9d5
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -c "...Deepseek live claim response payload inspect..."
```

结果：结构检查通过；确认 `deepseek-reasoner` 返回中存在长 `reasoning_content`，但在当前预算下经常没有最终 JSON content，说明单纯提取增强不足以稳定通过。

### 7.2 改动组 B：phase1 reasoner prompt / token / timeout 收敛

实际修改：

- `paper_claim_graph/phase1/extract_claims.py`
  - 强化 claim prompt，明确禁止 markdown / commentary / `<think>` 包裹
  - 对 `openai-compatible + *reasoner*` 路由把 `max_tokens` 提升到 `8192`
  - 对同一路由把 timeout 提升到 `240s`
  - 保持 `expected_json_keys=("claims",)` 与现有 fallback 机制不变

最小相关回归：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id b3db2c87-6b28-44e9-beb2-b2518003a9d5
```

结果：`phase1` 在同一 run 成功从 `L2/Deepseek/deepseek-reasoner/openai-compatible` 直接返回 live JSON；`claims.json.route.successful_live_calls=1`，不再退回 L1。

### 7.3 按用户要求的真实入口验证

已执行：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -c "import validators; print(','.join(validators.list_schemas()))"
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id b3db2c87-6b28-44e9-beb2-b2518003a9d5
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id b3db2c87-6b28-44e9-beb2-b2518003a9d5 && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id b3db2c87-6b28-44e9-beb2-b2518003a9d5
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
```

结果摘要：

- readiness：`L2.provider=Deepseek`、`L2.model=deepseek-reasoner`、`L2.sdk_family=openai-compatible`、`L2.live_ready=true`
- 单篇 `phase0`：新 run `b3db2c87-6b28-44e9-beb2-b2518003a9d5`，`live_figure_count=9`
- 同 run `phase1`：成功，`provider_tier=L2`、`provider=Deepseek`、`model=deepseek-reasoner`、`sdk_family=openai-compatible`、`successful_live_calls=1`
- 同 run `phase2/phase3`：成功落盘
- `run-all --paper-limit 3`：新 run `c617fd97-1a5b-4d0c-afad-825dea68df7c`，3/3 papers 的 phase1 均为 `L2 + openai-compatible + successful_live_calls=1`

## 8. 日志接入

### 8.1 实际日志触点

| 触点 | 文件 / 函数 | 结果 |
|------|-------------|------|
| live JSON 提取 | `paper_claim_graph/providers/openai_compatible.py` | provider response 仍走脱敏错误面，未打印 raw endpoint / key |
| phase1 route | `paper_claim_graph/phase1/extract_claims.py` | 成功时 `claims.json.route` 写入 `provider_tier=L2`、`sdk_family=openai-compatible`、`usage.total_tokens` |
| phase1 flow log | `runs/*/logs/*/flow.log` | `phase1:route`、`phase1:paper` 可证明 `sdk_family=openai-compatible` 与 live 成功数 |

### 8.2 当前日志 / manifest / claims 证明链

- `runs/b3db2c87-6b28-44e9-beb2-b2518003a9d5/papers/.../phase1/claims.json`
  - `provider_tier=L2`
  - `provider=Deepseek`
  - `model=deepseek-reasoner`
  - `mode=live-llm`
  - `sdk_family=openai-compatible`
  - `successful_live_calls=1`
- `runs/b3db2c87-6b28-44e9-beb2-b2518003a9d5/manifest.json`
  - `provider_summary.groups.L2.sdk_family=openai-compatible`
  - `papers[0].phases.phase1.message=Live LLM claim extraction completed via openai-compatible.`
- `runs/c617fd97-1a5b-4d0c-afad-825dea68df7c/manifest.json`
  - `run_phases.phase1.message=Live LLM route is available via openai-compatible. live_papers=3/3`
- `runs/c617fd97-1a5b-4d0c-afad-825dea68df7c/logs/.../flow.log`
  - 三篇 `phase1:paper` 均显示 `provider_tier=L2`、`successful_live_calls=1`、`sdk_family='openai-compatible'`

## 9. Schema 校验接入

- 继续沿用现有 CLI 内部 `validators.py` 校验链路
- 本轮真实命令覆盖了 `manifest.json`、`phase0/*.json`、`phase1/*.json`、`phase2/*.json`、`phase3/*.json`
- 本轮未改 schema；修复点仅改变 live call 成功率，不改变 artifact 结构

## 10. execute-report 回写

- 已回写：`docs/cards/2026-03-27-paper-claim-graph/execute-report-v6.md`

## 11. Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 已完成 DeepSeek reasoner structured-output 修复与真实回归 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行；用户明确要求不要 git commit** |

## 12. 输出执行报告

### 12.1 实际修改文件 / 函数

- `paper_claim_graph/providers/openai_compatible.py`
  - `_extract_message_text`
  - `_strip_reasoning_wrappers`
  - `_balanced_json_candidates`
  - `_ordered_json_candidates`
  - `_parse_json_candidate`
  - `extract_json_payload`
  - `call_chat_json`
- `paper_claim_graph/phase1/extract_claims.py`
  - `_live_claim_prompt`
  - `_claim_system_prompt`
  - `_claim_max_tokens`
  - `_claim_timeout`
  - `_call_live_claim_json`
- `docs/cards/2026-03-27-paper-claim-graph/execute-report-v6.md`

### 12.2 文档无需大改说明

- 本轮没有新增 CLI、配置项、Schema、phase 或外部接口。
- 修复点是 phase1 内部 provider 调用预算与 JSON 提取鲁棒性；外部使用方式、secret 边界、provider 路由规则均未变化。
- 因此除 execute-report 回写外，不扩散修改 README / ENVIRONMENT / docs 正文。

### 12.3 未完成项 / 剩余风险

1. `deepseek-reasoner` 仍表现出长 `reasoning_content` 特征，单次调用 token 消耗显著升高；成功依赖更大的 completion budget。
2. 当前 execute 只完成了单篇链路与 `run-all --paper-limit 3`；尚未做新的 10 篇 formal test。
3. fallback 仍保留且未删除，但本轮未新制造 L2 失败样本去重新证明 fallback 分支行为。

### 12.4 结论

1. 本轮修复后，`L2=Deepseek / deepseek-reasoner / openai-compatible` 已在真实单篇 run `b3db2c87-6b28-44e9-beb2-b2518003a9d5` 的 `phase1` 中直接成功，不再退回 L1。
2. 真实 3 篇 run `c617fd97-1a5b-4d0c-afad-825dea68df7c` 中，phase1 达到 `live_papers=3/3`，均保持 `provider_tier=L2` 与 `sdk_family=openai-compatible`。
3. 本轮没有把 DeepSeek 改成 Gemini-native，也没有删除 degraded / fallback 机制。
4. 未发现 repo 外私有配置路径、api key、私有 endpoint 泄露到本轮检查的 run artifacts / logs。
5. 从 execute 角度，已具备重新进入 testing 的条件；testing 应重点覆盖更大样本与高 token 成本风险。

## 13. 检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在
- [x] regression profile 确认章节存在
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在（本轮明确无需更新）
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在（本轮明确除 execute-report 外无需改正文）
- [x] 小步修改与最小相关回归章节存在
- [x] execute-report 回写章节存在
- [x] Git 提交章节存在
- [x] 执行检查清单存在
