# Test Report v5 — Paper Claim Graph

## 0. 测试元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| 当前 phase | `testing` |
| card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` |
| selected_option | `Artifact-First Batch Pipeline` |
| PLAN_LOCKED | `true` |
| replay_locked | `true` |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` |
| replay 参考 | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |
| execute 参考 | `execute-report-v5.md` / `execute-report-v6.md` |
| 历史 test 参考 | `test-report-v4.md` |

## 1. Card 校验

- [x] `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` 存在
- [x] 当前目录最新 card 为 `card-v2.md`
- [x] `PLAN_LOCKED=true`
- [x] `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` 存在
- [x] 已先读取 `.opencode/runtime/current-phase.json`

结论：card 校验通过，允许进入 formal testing。

## 2. phase / 执行报告确认

### 2.1 当前 phase

- `workflow=feature_change`
- `phase=testing`
- `card_dir=docs/cards/2026-03-27-paper-claim-graph`
- `card_path=docs/cards/2026-03-27-paper-claim-graph/card-v2.md`

### 2.2 execute-report 确认

- 修改文件：
  - `execute-report-v5.md` 确认了 provider/base_url-aware SDK split，覆盖 `paper_claim_graph/config.py`、`paper_claim_graph/providers/{llm_router,ocr_router,openai_compatible,gemini_native}.py`、`paper_claim_graph/phase0/figures.py`、`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py`
  - `execute-report-v6.md` 聚焦 `paper_claim_graph/providers/openai_compatible.py` 与 `paper_claim_graph/phase1/extract_claims.py`，目标是提高 `L2=Deepseek / deepseek-reasoner / openai-compatible` 的 structured-output 稳定性
- 关键函数 / 模块：
  - `paper_claim_graph/providers/openai_compatible.py`：`extract_json_payload`、`call_chat_json`
  - `paper_claim_graph/phase1/extract_claims.py`：`_live_claim_prompt`、`_claim_max_tokens`、`_claim_timeout`、`_call_live_claim_json`
  - `paper_claim_graph/cli.py`：`run_phase0`、`run_phase1`、`run_phase2`、`run_phase3`、`run_all`
- 日志接入：manifest / `flow.log` / `data.log` / `index.json` 需要证明 `provider_tier`、`sdk_family`、`degraded`、`artifact_path`
- Schema 校验接入：继续使用 `validators.py` + `schemas/*.schema.json`；本轮未改 schema 文件
- card 路径与版本：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- 本轮重点：用**非 replay 真实测试**验证 `L2=Deepseek / deepseek-reasoner / openai-compatible` 是否较 `test-report-v4.md` 有稳定改善，并覆盖 compileall、schema list、readiness、单篇 `phase0`、同 run `phase1/2/3`、`run-all --paper-limit 3`、`run-all --paper-limit 10`

## 3. 虚拟环境确认

已执行：

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
python --version
```

结果：工作目录正确；`.venv\Scripts\python.exe` 存在；`python --version` 输出 `Python 3.11.14`。

## 4. 数据来源策略

### 4.1 本次 formal test 使用的非 replay 真实数据

| 类别 | 实际来源 | 用途 |
|------|----------|------|
| 当前控制面 | `.opencode/runtime/current-phase.json` | phase / gate 校验 |
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` | 测试目标与边界 |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` | 真实命令与验收点 |
| replay 参考 | `replay-plan-v1.md`、`replay-sources-v1.md`、`replay-report-v1.md`、`artifacts/regression-profile.json` | 仅做边界参考 |
| execute 参考 | `execute-report-v5.md`、`execute-report-v6.md` | 修改文件 / 函数 / 路由 / 日志 / Schema 接入确认 |
| 真实输入 | `paper-assets/*` | 非 replay 论文输入 |
| live 配置 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向 repo 外私有配置 | live OCR / live LLM 真实调用 |
| 本次测试新生成 runs | `runs/a7278bcc-8c01-4937-8c9c-341254c844f4`、`runs/b58a2987-8208-4f4e-9456-689a83a80bd0`、`runs/44845836-5766-43a8-a869-f4ec1f8956cc` | 本轮 formal test 真实输出 |

### 4.2 明确排除项

- `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/*`
- replay build 阶段的 inventory / subset / pending snapshot 结果
- replay pass/fail 结果本身
- 历史 run 的结论继承；本轮结论仅来自本次新执行命令与新生成 runs

## 5. replay 边界确认

1. replay 结果仅作为 execute 高频反馈参考。
2. 本报告全部结论基于本次重新执行的**非 replay 真实命令**与新生成 runs。
3. `replay-report-v1.md`、`replay-plan-v1.md`、`replay-sources-v1.md` 与 `regression-profile.json` 只用于界定覆盖范围 / 不覆盖项，不直接继承为 formal test 结论。

## 6. 真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|------|------|----------|----------|
| 结构快检 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | `README.md` / `ENVIRONMENT.md` / `validation-targets.json` | 编译通过 |
| Schema 列举 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | `README.md` / `ENVIRONMENT.md` / `validation-targets.json` | 输出非空 schema 列表 |
| readiness / 脱敏摘要 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"` | `ENVIRONMENT.md` | 输出各 tier 的脱敏 `live_ready/provider/model/sdk_family` 摘要 |
| 单篇 Phase0（live OCR） | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | `README.md` / `ENVIRONMENT.md` / `docs/validation.md` | 生成单篇 live phase0 run，并在 `figures.json` / manifest / logs 证明 live OCR 触发 |
| 同 run Phase1（live LLM） | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id a7278bcc-8c01-4937-8c9c-341254c844f4` | `README.md` / `ENVIRONMENT.md` / `docs/validation.md` | 在同一 run 的 `claims.json` / manifest / logs 证明 `L2=Deepseek / deepseek-reasoner / openai-compatible` 真实成功 |
| 同 run 后续链路 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id a7278bcc-8c01-4937-8c9c-341254c844f4 && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id a7278bcc-8c01-4937-8c9c-341254c844f4` | `README.md` / `docs/api-spec.md` | phase2 / phase3 均完成 |
| 3 篇 live 代表集 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3` | `README.md` / `ENVIRONMENT.md` / `validation-targets.json` | 3 篇 live 端到端运行完成 |
| 10 篇 live formal coverage | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10` | `README.md` / `ENVIRONMENT.md` / `validation-targets.json` | 10 篇 MVP corpus 真实完成 phase0→3 |
| 异常输入 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id does-not-exist` | `docs/api-spec.md` | 非零退出并可定位缺失 run |

## 7. 真实命令测试结果

| 命令 | 退出码 | 结果摘要 | 关键产物 / 备注 |
|------|--------|----------|-----------------|
| compileall | `0` | 通过 | 结构入口存在 |
| schema list | `0` | 通过；输出 18 个 schema 名称 | Schema 入口存在 |
| 脱敏 provider readiness 快检 | `0` | 通过；确认 `L2.provider=Deepseek`、`L2.model=deepseek-reasoner`、`L2.sdk_family=openai-compatible`、`L2.live_ready=true` | 未输出 secret 值、完整私有 endpoint 或私有配置路径 |
| `phase0 --paper-limit 1` | `0` | 通过；生成单篇 live run | `run_id=a7278bcc-8c01-4937-8c9c-341254c844f4` |
| `phase1 --run-id a7278bcc-8c01-4937-8c9c-341254c844f4` | `0` | 通过；`provider_tier=L2`、`provider=Deepseek`、`model=deepseek-reasoner`、`sdk_family=openai-compatible`、`successful_live_calls=1` | `claims.json.route.usage.total_tokens=5210` |
| `phase2 && phase3 --run-id a7278bcc-8c01-4937-8c9c-341254c844f4` | `0` | 通过；phase2/phase3 全部完成 | 生成 `graph/phase2/*.json`、`reports/phase3/*.json` |
| `run-all --paper-limit 3` | `0` | 通过；3 篇 live 端到端完成，`L2=Deepseek/openai-compatible` 为 `3/3` | `run_id=b58a2987-8208-4f4e-9456-689a83a80bd0` |
| `run-all --paper-limit 10` | `0` | **通过；10 篇 live formal coverage 已真实执行完成**，`L2=Deepseek/openai-compatible` 为 `10/10` | `run_id=44845836-5766-43a8-a869-f4ec1f8956cc` |
| `phase1 --run-id does-not-exist` | `1` | 按预期失败；定位到缺失 `runs/does-not-exist/manifest.json` | 当前仍为 raw traceback |

## 8. Schema 校验结果

| 校验对象 | 实际命令 / 方法 | 结果 |
|----------|------------------|------|
| schema 定义可加载 | `validators.list_schemas()` | 通过；`SCHEMA_COUNT=18` |
| 单篇 live run | `validators.validate_file(..., strict=True)` 逐个校验 `runs/a7278bcc-8c01-4937-8c9c-341254c844f4` 中 manifest + phase0~3 产物 | 通过；`VALIDATED=15` |
| 3 篇 live run | `validators.validate_file(..., strict=True)` 逐个校验 `runs/b58a2987-8208-4f4e-9456-689a83a80bd0` 中 manifest + phase0~3 产物 | 通过；`VALIDATED=29` |
| 10 篇 live run | `validators.validate_file(..., strict=True)` 逐个校验 `runs/44845836-5766-43a8-a869-f4ec1f8956cc` 中 manifest + phase0~3 产物 | 通过；`VALIDATED=78` |
| 单篇 live OCR 合同 | 读取 `phase0/figures.json` | 通过；`route.mode=live-vision`、`route.sdk_family=openai-compatible`、`successful_live_calls=9` |
| 单篇 live L2 合同 | 读取 `phase1/claims.json` | 通过；`route.mode=live-llm`、`provider_tier=L2`、`provider=Deepseek`、`model=deepseek-reasoner`、`sdk_family=openai-compatible`、`successful_live_calls=1` |
| 3 篇 DeepSeek live 稳定性 | 读取 3 篇 run 的 `phase1/claims.json` / manifest | 通过；`3/3` papers 为 `L2 + openai-compatible` live 成功，`0` 个 `L1` fallback，`0` 个 heuristic fallback |
| 10 篇 DeepSeek live 稳定性 | 读取 10 篇 run 的 `phase1/claims.json` / manifest | **通过**；`10/10` papers 为 `L2 + openai-compatible` live 成功，`0` 个 `L1` fallback，`0` 个 heuristic fallback |
| 10 篇 OCR live 覆盖 | 读取 10 篇 run 的 `phase0/figures.json` / manifest | 通过；`10/10` papers 至少 1 次 live OCR 成功，总计 `43` 次 live OCR |
| 10 篇后续链路状态 | 读取 `runs/44845836-5766-43a8-a869-f4ec1f8956cc/manifest.json` | 通过；`phase0/1/2/3.status=completed` |

结论：本次 live formal test 生成的单篇、3 篇与 10 篇运行产物在已检查范围内全部通过 Schema 校验。

## 9. 日志验证结果

| 检查项 | 结果 | 说明 |
|--------|------|------|
| `runs/<run_id>` 目录完整性 | 通过 | 单篇 / 3 篇 / 10 篇 live run 均存在 `manifest.json`、`paper-manifest.json`、`papers/`、`graph/`、`reports/`、`logs/` |
| `flow.log` 字段契约 | 通过 | 三个 run 的 `flow.log` 均包含 `run_id`、`phase`、`provider_tier`、`artifact_path` |
| `data.log` 字段契约 | 通过 | 三个 run 的 `data.log` 均包含 `run_id`、`phase`、`provider_tier`、`artifact_path` |
| `paper_id`（per-paper） | 通过 | 三个 run 的 logs / index 均出现 `paper_id` |
| `index.json` 非空 | 通过 | 单篇 `INDEX_COUNT=31`；3 篇 `INDEX_COUNT=49`；10 篇 `INDEX_COUNT=112` |
| live OCR 证据 | 通过 | 单篇 run 为 `1/1` live paper、`9` 次 live figure；3 篇 run 为 `3/3` live papers、`21` 次 live figure；10 篇 run 为 `10/10` live papers、`43` 次 live figure |
| `L2=Deepseek/openai-compatible` 证据 | 通过 | 单篇 / 3 篇 / 10 篇 run 的 `claims.json.route` 均为 `provider_tier=L2`、`provider=Deepseek`、`model=deepseek-reasoner`、`sdk_family=openai-compatible`、`successful_live_calls=1` |
| `L1` fallback 证据 | 通过 | 本轮单篇 / 3 篇 / 10 篇 formal test 中 `L1 fallback=0` |
| heuristic fallback 证据 | 通过 | 本轮单篇 / 3 篇 / 10 篇 formal test 中 `heuristic fallback=0` |
| secret / 私有配置泄露检查（manifest/logs/index） | 通过 | 未发现 repo 外私有配置路径或 bearer；manifest 仅保留 `base_url_present` / `api_key_present` 布尔摘要 |
| 错误场景可定位 | 通过 | 异常输入返回非零并定位到缺失 manifest；但仍是 raw traceback |

结论：logs / manifest 已能证明 live path 真实触发且本轮未触发 `L1` / heuristic fallback；未发现 secret 泄露。

## 10. 文档回写表

| 文件 | 检查结果 | 是否修改 | 说明 |
|------|----------|----------|------|
| `README.md` | 与实际一致 | 否 | CLI 入口、`phase0/phase1/run-all` 与本轮真实命令一致 |
| `AGENTS.md` | 与实际一致 | 否 | replay / testing 边界未被突破 |
| `ENVIRONMENT.md` | 与实际一致 | 否 | repo 外私有配置 + `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 约束成立；provider readiness 命令与实际一致 |
| `docs/validation.md` | 与实际一致 | 否 | 单篇 live、3 篇、10 篇 formal test 入口与边界说明一致 |
| `docs/api-spec.md` | 基本一致 | 否 | CLI 入口、`run-all` 非零语义成立；异常输入仍为 traceback 形式 |
| `docs/logging.md` | 与实际一致 | 否 | `provider_tier`、`sdk_family`、`degraded`、`artifact_path`、`paper_id` 均已在 logs / manifest 看到 |
| `docs/workflows.md` | 与实际一致 | 否 | testing 阶段仍基于非 replay 真实数据，并已回写 `test-report-v5.md` |

## 11. test-report 回写

- 已写入：`docs/cards/2026-03-27-paper-claim-graph/test-report-v5.md`

## 12. 测试结论

### 12.1 replay 结果与 formal test 结论区分

- replay 文档只作为测试前背景参考。
- 本结论基于本次新执行的非 replay 真实 runs：
  - `a7278bcc-8c01-4937-8c9c-341254c844f4`
  - `b58a2987-8208-4f4e-9456-689a83a80bd0`
  - `44845836-5766-43a8-a869-f4ec1f8956cc`

### 12.2 formal test 结论

1. **`L2=Deepseek / deepseek-reasoner / openai-compatible` 已在非 replay formal test 中形成稳定改善证据**：
   - 单篇同 run：`1/1` 为 `L2` live 成功
   - `run-all --paper-limit 3`：`3/3` 为 `L2` live 成功
   - `run-all --paper-limit 10`：`10/10` 为 `L2` live 成功
2. **相对 `test-report-v4.md` 的正式基线，本轮有明确改善**：`v4` 的 10 篇 formal test 为 `L2 live 成功 7` / `L1 fallback 2` / `heuristic fallback 1`；本轮 10 篇 formal test 为 `L2 live 成功 10` / `L1 fallback 0` / `heuristic fallback 0`。
3. **OCR live 覆盖同步提升且稳定**：
   - 单篇 run：`OCR live 覆盖数=1/1 papers`，`live figure=9`
   - 3 篇 run：`OCR live 覆盖数=3/3 papers`，`live figure=21`
   - 10 篇 run：`OCR live 覆盖数=10/10 papers`，`live figure=43`
4. **phase2 / phase3 / schema / logs / manifest / docs 保持一致**：单篇 / 3 篇 / 10 篇 run 的 phase2、phase3 全为 `completed`；Schema 校验分别通过 `15 / 29 / 78` 个 JSON；logs / manifest 字段契约满足；文档入口与真实命令一致。
5. **本轮确已完成 `run-all --paper-limit 10` 的非 replay live formal coverage**，不是 replay 推断，也不是 execute 高频回归替代品。
6. **异常输入路径仍可定位但错误体验偏粗糙**：`phase1 --run-id does-not-exist` 为非零退出并明确缺失 manifest，但当前仍输出 raw traceback。

### 12.3 总结

- 当前 testing 结论：**通过**。
- 是否已完成 10 篇 live formal coverage：**是，已真实完成**。
- 是否需要因本轮结果立即回退 execute：**否**；本轮未出现语法 / 导入 / 参数级阻塞 bug。
- 剩余风险：
  1. `deepseek-reasoner` token 消耗仍偏高；本轮 1/3/10 篇样本中的 `usage.total_tokens` 约落在 `3437~6354` 区间。
  2. 本轮 full-run 证据为一次新的 10 篇正式批次；若后续要进一步证明长期稳定性，仍建议在未来批次继续观察。
  3. 错误场景当前仍是 raw traceback，虽可定位，但 CLI 可用性仍有提升空间。

## 13. 检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 执行报告确认章节存在
- [x] replay 边界确认章节存在
- [x] 真实测试命令表存在
- [x] 真实命令测试结果表存在
- [x] Schema 校验结果表存在
- [x] 日志验证结果表存在
- [x] 文档回写表存在
- [x] test-report 回写章节存在
- [x] 测试总结存在
