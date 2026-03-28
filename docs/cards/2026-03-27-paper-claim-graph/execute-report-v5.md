# Execute Report v5 — Paper Claim Graph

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
| 本次 execute 目标 | 仅在锁定 card 范围内重构 provider SDK 路由：Gemini-native 走 Gemini SDK，OpenAI-compatible 走 OpenAI SDK，并保留 degraded / fallback |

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
- 计划意图类型：provider SDK 路由 rerun
- 文档更新项：`README.md`、`ENVIRONMENT.md`、`docs/module-dependencies.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md`
- Schema 更新项：本轮 **无需更新 Schema**；保持现有合同，新增信息仅落到 route/manifest 非受限 object 字段
- 代码修改项：`requirements.txt`、`paper_claim_graph/config.py`、`paper_claim_graph/providers/{llm_router,ocr_router,openai_compatible,gemini_native}.py`、`paper_claim_graph/phase0/figures.py`、`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py`
- 日志要求：manifest / logs / claims / figures 必须可证明 `sdk_family`、`provider_tier`、`degraded` 与 fallback
- 校验要求：不得泄露 secret / 完整私有 endpoint / 私有配置路径；不得修改 `validators.py`

## 3. 虚拟环境确认

已执行：

```bash
pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '%s\n' '未找到虚拟环境 Python'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：工作目录正确；`.venv/Scripts/python.exe` 存在；后续真实命令均使用 `.venv/Scripts/python.exe`。

## 4. replay / regression 输入确认

- 已读取 `artifacts/validation-targets.json`
- 已读取 `replay-plan-v1.md`
- 已读取 `replay-sources-v1.md`
- 已读取 `replay-report-v1.md`
- 已读取 `artifacts/regression-profile.json`
- 已读取 `execute-report-v4.md`
- 已读取 `test-report-v3.md`

确认结论：

1. replay 来源真实，边界仍是 `paper-assets/*`、repo 外私有配置与 execute 新 run。
2. replay 只服务 execute 高频回归；formal test 仍必须使用非 replay 真实数据。
3. 本次 execute 的关键结论是 provider SDK 路由、manifest/log/claims 证明链与 degraded/fallback 保留。

## 5. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 增加 provider/base_url/model family 路由约束与 Gemini/OpenAI SDK 说明 |
| AGENTS.md 更新 | P0 | 完成 | 已核对；本次不改 phase / replay / test 规则 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 增加 provider SDK 路由矩阵、provider readiness 快检与依赖说明 |
| docs/* 更新 | P0 | 完成 | 更新 `docs/module-dependencies.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md` |
| Schema 更新 | P1 | 完成 | 本轮明确无需更新 Schema 文件；现有 object 合同可承载新增 route 字段 |
| 代码修改 | P1 | 完成 | 落地 Gemini SDK / OpenAI SDK 分流与真实回归 |

P0 已完成，允许继续代码修改。

## 6. Schema 更新

- 本轮未修改 `schemas/*.schema.json`
- 原因：`route` / `summary` / `provider_summary` 在现有合同中均允许扩展 object 字段，`sdk_family` / `sdk_reason` 可直接落盘
- 明确未改：`validators.py`

## 7. 小步修改与最小相关真实回归

### 7.1 文档与依赖先行

实际修改：

- `requirements.txt`
- `README.md`
- `ENVIRONMENT.md`
- `docs/module-dependencies.md`
- `docs/logging.md`
- `docs/validation.md`
- `docs/api-spec.md`

### 7.2 代码改动组 A：provider summary / route 判定 / SDK client

实际修改：

- `paper_claim_graph/config.py`
  - 新增基于 `provider + base_url surface + model family` 的 `describe_provider_sdk`
  - `manifest_provider_summary` 新增脱敏 `sdk_family` / `sdk_reason`
- `paper_claim_graph/providers/llm_router.py`
  - `L2/L1/L3` 路由结果现在显式给出 `sdk_family`
- `paper_claim_graph/providers/ocr_router.py`
  - OCR 路由同样输出 `sdk_family`
- `paper_claim_graph/providers/openai_compatible.py`
  - 由 urllib 请求切到 **OpenAI SDK**
  - 对 OpenAI-compatible provider 做运行时 request base 推导，但不改写用户私有配置文件
- `paper_claim_graph/providers/gemini_native.py`
  - 新增 **Gemini SDK** 调用封装
  - 保持使用用户当前配置中的原始 `base_url`

最小相关真实回归：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -c "import validators; print(','.join(validators.list_schemas()))" && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
```

结果：通过；compile / schema list 正常；provider readiness 脱敏摘要显示：

- `L2/Bltcy gemini-3-flash-preview -> sdk_family=gemini-native`
- `L1/OpenRouter google/gemini-3.1-flash-lite-preview -> sdk_family=openai-compatible`
- `L3/Bltcy gpt-5.4 -> sdk_family=openai-compatible`

### 7.3 代码改动组 B：phase0 / phase1 接线与预算修正

实际修改：

- `paper_claim_graph/phase0/figures.py`
  - 按 `route.sdk_family` 在 OpenAI SDK 与 Gemini SDK 间分流 figure enrichment
- `paper_claim_graph/phase1/extract_claims.py`
  - 主路由按 `sdk_family` 选择 SDK
  - L2 Gemini-native claim extraction 把 token budget 提升到 `3072`
  - 保留 L1 OpenAI-compatible fallback
- `paper_claim_graph/cli.py`
  - `phase0:route` / `phase1:route` / per-paper 摘要日志加入 `sdk_family`
  - manifest phase message 加入 `sdk_family`

最小相关真实回归：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id f7e819e3-3d9e-4a0c-8042-f80479eb69fb
```

结果：通过；生成 / 复用单篇 run `f7e819e3-3d9e-4a0c-8042-f80479eb69fb`。

- `phase0/figures.json`：`route.sdk_family=openai-compatible`、`successful_live_calls=8`
- `phase1/claims.json`：`route.provider_tier=L2`、`route.sdk_family=gemini-native`、`successful_live_calls=1`、`usage.total_tokens=3066`
- 本轮先出现过 L2 截断 / 非 JSON，随后通过提高 Gemini 输出预算完成真实修复并复跑成功

### 7.4 同 run 后续链路验证

已执行：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id f7e819e3-3d9e-4a0c-8042-f80479eb69fb && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id f7e819e3-3d9e-4a0c-8042-f80479eb69fb
```

结果：通过；同一 run 成功落盘 `graph/phase2/*.json` 与 `reports/phase3/*.json`。

### 7.5 3 篇代表集端到端回归

已执行：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
```

结果：通过；生成 run `54c96abe-6c5c-413f-addb-a6b7098eb239`。

- Phase0：3/3 papers 进入 `live-vision`，manifest message 带 `sdk_family=openai-compatible`
- Phase1：2/3 papers 由 `L2 + gemini-native` 成功；1/3 paper 因 L2 返回非预期 claims payload，降级到 `L1 + openai-compatible`
- Phase2 / Phase3：3 篇 run 全部完成

## 8. 日志接入

### 8.1 实际日志触点

| 触点 | 文件 / 函数 | 结果 |
|------|-------------|------|
| provider readiness | `config.py:manifest_provider_summary` | `manifest.json` 记录 `sdk_family` / `sdk_reason` |
| OCR route | `cli.py:run_phase0` | `phase0:route` / `phase0:paper` 记录 `sdk_family` |
| LLM route | `cli.py:run_phase1` | `phase1:route` / `phase1:paper` 记录 `sdk_family` |
| Gemini live claims | `phase1/extract_claims.py` | 成功时 `claims.json.route` 记录 `sdk_family=gemini-native` |
| OpenAI-compatible fallback | `phase1/extract_claims.py` | 降级时 `claims.json.route` 记录 `provider_tier=L1`、`sdk_family=openai-compatible` |
| OCR failure path | `phase0/figures.py` | 继续保留脱敏 warning，不泄露 endpoint / secret |

### 8.2 当前日志 / manifest 证明链

- `runs/f7e819e3-3d9e-4a0c-8042-f80479eb69fb/manifest.json`：`provider_summary.groups.L2.sdk_family=gemini-native`，`provider_summary.groups.L1.sdk_family=openai-compatible`
- 单篇 `phase1` 实时日志：`phase1:route {sdk_family='gemini-native'}`
- 3 篇 run 中 fallback paper 的 `claims.json.route`：`provider_tier=L1`、`sdk_family=openai-compatible`

## 9. Schema 校验接入

- 继续沿用 `validators.validate_input(..., strict=True)` + `validate_file(..., strict=True)`
- 本轮真实命令覆盖的文件级校验：
  - `paper-manifest.json`
  - `manifest.json`
  - `phase0/{sections,chunks,tables,figures}.json`
  - `phase1/{claims,evidences,entities}.json`
  - `phase2/{graph,relations,confidence}.json`
  - `phase3/{clusters,matrix,controversy-report}.json`
- 本轮无 schema 文件变更；新增 `sdk_family` / `sdk_reason` 通过既有宽松 object 合同落盘

## 10. execute-report 回写

- 已回写：`docs/cards/2026-03-27-paper-claim-graph/execute-report-v5.md`

## 11. Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 已完成 provider SDK 路由重构、文档/依赖说明更新、真实命令回归 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行；用户明确要求禁止 git commit** |

## 12. 输出执行报告

### 12.1 实际修改文件 / 函数

- `requirements.txt`
- `README.md`
- `ENVIRONMENT.md`
- `docs/module-dependencies.md`
- `docs/logging.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `paper_claim_graph/config.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/providers/ocr_router.py`
- `paper_claim_graph/providers/openai_compatible.py`
- `paper_claim_graph/providers/gemini_native.py`
- `paper_claim_graph/phase0/figures.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/cli.py`
- `docs/cards/2026-03-27-paper-claim-graph/execute-report-v5.md`

### 12.2 未完成项 / 剩余风险

- 3 篇 run 中仍有 1 篇 paper 触发 `L2 -> L1` fallback，说明 L2 Gemini-native 在部分样本上还存在非预期 payload 风险
- OCR 当前根据实际 provider/base_url compatibility 仍走 `openai-compatible`；本次 execute 范围未把 OCR 强制改成 Gemini-native
- 本轮执行了 `run-all --paper-limit 3`，但**未执行 10 篇 live 全量**；不能把 3 篇结果外推成 10 篇正式结论

### 12.3 结论

1. `L2 / Bltcy gemini-3-flash-preview` 已在真实 `phase1` 中通过 **Gemini SDK** 成功落盘，且保持原始 `base_url` 来源不变。
2. `L1 / OpenRouter google/gemini-*` 已在真实 fallback 中通过 **OpenAI SDK** 成功落盘，证明“模型名含 gemini ≠ 一律 Gemini SDK”。
3. degraded / fallback 路径仍可用：L2 失败时可降级到 L1 OpenAI-compatible；OCR 失败时保留 layout-only / warning。
4. 所有强制 execute 回归均已完成，包括 compile/schema、provider readiness、单篇 phase0→3、3 篇 run-all。
5. 从 execute 角度，已具备重新进入 testing 的条件；testing 需继续验证 L2 在更多真实样本上的稳定性与 10 篇 live 全量表现。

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
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在（AGENTS 本次明确无需改正文）
- [x] 小步修改与最小相关回归章节存在
- [x] execute-report 回写章节存在
- [x] Git 提交章节存在
- [x] 执行检查清单存在
