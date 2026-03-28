# Test Report v3 — Paper Claim Graph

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
| execute 参考 | `execute-report-v1.md` / `execute-report-v2.md` / `execute-report-v3.md` / `execute-report-v4.md` |
| 历史 test 参考 | `test-report-v1.md` / `test-report-v2.md` |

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

- 修改文件：`README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md`、`schemas/phase0-figures.schema.json`、`paper_claim_graph/config.py`、`paper_claim_graph/providers/{llm_router,ocr_router,openai_compatible}.py`、`paper_claim_graph/phase0/{figures,chunking}.py`、`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py`
- 关键函数：`paper_claim_graph/cli.py`、`paper_claim_graph/config.py`、`paper_claim_graph/phase0/figures.py`、`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/providers/{llm_router,ocr_router,openai_compatible}.py`
- 日志接入：`logs.py` + `paper_claim_graph/cli.py`，目标字段为 `run_id`、`phase`、`paper_id`（per-paper）、`provider_tier`、`degraded`、`artifact_path`
- Schema 校验接入：`validators.py` + `schemas/*.schema.json`
- card 路径与版本：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- 本轮重点：在 **repo 外私有配置** 下重新执行真实 CLI，验证 live OCR、至少一条 live LLM 路径、phase2/phase3 链路、Schema / logs / manifest / docs 一致性

## 3. 虚拟环境确认

已执行：

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
python --version
```

结果：工作目录正确；`.venv/Scripts/python.exe` 存在；`python --version` 输出 `Python 3.11.14`。

## 4. 数据来源策略

### 4.1 本次 formal test 使用的非 replay 真实数据

| 类别 | 实际来源 | 用途 |
|------|----------|------|
| 当前控制面 | `.opencode/runtime/current-phase.json` | phase / gate 校验 |
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` | 测试目标与边界 |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` | 真实命令与验收点 |
| replay 参考 | `replay-plan-v1.md`、`replay-sources-v1.md`、`replay-report-v1.md`、`artifacts/regression-profile.json` | 仅做边界参考 |
| execute 参考 | `execute-report-v1.md`、`execute-report-v2.md`、`execute-report-v3.md`、`execute-report-v4.md` | 修改文件 / 函数 / 日志 / Schema 接入确认 |
| 真实输入 | `paper-assets/*` | 非 replay 论文输入 |
| live 配置 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向的 repo 外私有配置 | live OCR / live LLM 真实调用 |
| 本次测试新生成 runs | `runs/c8f49036-939d-4fe5-9db1-cf9adc5a9479`、`runs/c5b27bc1-d1d8-412e-b5a2-a0fbc4fea9dd` | 本轮 formal test 真实输出 |

### 4.2 明确排除项

- `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/*`
- replay build 阶段的 inventory / subset / pending snapshot 结论
- replay pass/fail 结果本身

## 5. replay 边界确认

1. replay 结果仅作为 execute 高频反馈参考。
2. 本报告全部结论基于本次重新执行的**非 replay 真实命令**与新生成 runs。
3. `replay-report-v1.md`、`replay-plan-v1.md`、`replay-sources-v1.md` 与 `regression-profile.json` 只用于界定覆盖范围 / 不覆盖项，不直接继承为 formal test 结论。

## 6. 真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|------|------|----------|----------|
| 结构快检 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | README / ENVIRONMENT / validation-targets | 编译通过 |
| Schema 列举 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | README / ENVIRONMENT / validation-targets | 输出非空 schema 列表 |
| 配置就绪快检 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -c "...manifest_provider_summary(load_config())..."` | ENVIRONMENT / execute-report-v4 | 仅输出脱敏 live readiness 摘要 |
| 单篇 Phase0（live OCR） | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | README / ENVIRONMENT / docs/validation.md | 生成单篇 live phase0 run，并在 `figures.json` / manifest / logs 证明 live OCR 触发 |
| 单篇 Phase1（live LLM） | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id c8f49036-939d-4fe5-9db1-cf9adc5a9479` | README / ENVIRONMENT / docs/validation.md | 在同一 run 的 `claims.json` / manifest / logs 证明至少一条 live LLM 路径触发 |
| 单篇后续链路 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id c8f49036-939d-4fe5-9db1-cf9adc5a9479 && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id c8f49036-939d-4fe5-9db1-cf9adc5a9479` | README / docs/api-spec.md | phase2 / phase3 均完成 |
| 3 篇 live 代表集 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3` | README / ENVIRONMENT / validation-targets | 3 篇 live 端到端运行完成 |
| 异常输入 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=<repo外私有配置> .venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id does-not-exist` | docs/api-spec.md | 非零退出并可定位缺失 run |

## 7. 真实命令测试结果

| 命令 | 退出码 | 结果摘要 | 关键产物 / 备注 |
|------|--------|----------|-----------------|
| compileall | `0` | 通过 | 结构入口存在 |
| schema list | `0` | 通过；输出 18 个 schema 名称 | Schema 入口存在 |
| 脱敏 provider readiness 快检 | `0` | 通过；确认 live 组已配置且 `live_ready` | 未输出 secret 值 |
| `phase0 --paper-limit 1` | `0` | 通过；生成单篇 live run | `run_id=c8f49036-939d-4fe5-9db1-cf9adc5a9479` |
| `phase1 --run-id c8f49036-939d-4fe5-9db1-cf9adc5a9479` | `0` | 通过；先触发 live L2，再降级到 live L1，`successful_live_calls=1` | 生成 `phase1/*.json` |
| `phase2 && phase3 --run-id c8f49036-939d-4fe5-9db1-cf9adc5a9479` | `0` | 通过；phase2/phase3 全部完成 | 生成 `graph/phase2/*.json`、`reports/phase3/*.json` |
| `run-all --paper-limit 3` | `0` | 通过；3 篇 live 端到端完成 | `run_id=c5b27bc1-d1d8-412e-b5a2-a0fbc4fea9dd` |
| `phase1 --run-id does-not-exist` | `1` | 按预期失败；定位到缺失 `runs/does-not-exist/manifest.json` | 当前仍为原始 traceback |

## 8. Schema 校验结果

| 校验对象 | 实际命令 / 方法 | 结果 |
|----------|------------------|------|
| schema 定义可加载 | `validators.list_schemas()` | 通过；`SCHEMA_COUNT=18` |
| 单篇 live run | `validators.validate_file(..., strict=True)` 逐个校验 `runs/c8f49036-939d-4fe5-9db1-cf9adc5a9479` 中 manifest + phase0~3 产物 | 通过；`VALIDATED=15` |
| 3 篇 live run | `validators.validate_file(..., strict=True)` 逐个校验 `runs/c5b27bc1-d1d8-412e-b5a2-a0fbc4fea9dd` 中 manifest + phase0~3 产物 | 通过；`VALIDATED=29` |
| 单篇 live OCR 合同 | 读取 `phase0/figures.json` | 通过；`route.mode=live-vision`、`successful_live_calls=8`、`summary.live_figure_count=8` |
| 单篇 live LLM 合同 | 读取 `phase1/claims.json` | 通过；`route.mode=live-llm`、`provider_tier=L1`、`successful_live_calls=1` |
| 3 篇后续链路状态 | 读取 `runs/c5b27bc1-d1d8-412e-b5a2-a0fbc4fea9dd/manifest.json` | 通过；`phase2.status=completed`、`phase3.status=completed` |

结论：本次 live formal test 生成的单篇与 3 篇运行产物在已检查范围内通过 Schema 校验。

## 9. 日志验证结果

| 检查项 | 结果 | 说明 |
|--------|------|------|
| `runs/<run_id>` 目录完整性 | 通过 | 单篇 / 3 篇 live run 均存在 `manifest.json`、`paper-manifest.json`、`papers/`、`graph/`、`reports/`、`logs/` |
| `flow.log` 字段契约 | 通过 | 单篇与 3 篇 run 均包含 `run_id`、`phase`、`provider_tier`、`degraded`、`artifact_path` |
| `data.log` 字段契约 | 通过 | 单篇与 3 篇 run 均包含 `run_id`、`phase`、`provider_tier`、`degraded`、`artifact_path` |
| `paper_id`（per-paper） | 通过 | 单篇与 3 篇 run 的 per-paper 事件均出现 `paper_id=` |
| `index.json` 非空 | 通过 | 单篇 `INDEX_COUNT=33`；3 篇 `INDEX_COUNT=58` |
| live OCR 证据 | 通过 | 单篇 run 的 `figures.json` / manifest / logs 均显示 `mode=live-vision`、`successful_live_calls=8` |
| live LLM 证据 | 通过 | 单篇 run 的 `claims.json` / logs 显示先试 `L2`，后以 `L1` live fallback 成功，`successful_live_calls=1` |
| 3 篇 live OCR 覆盖 | 通过 | 3/3 papers 均有 live OCR 成功：`8`、`5`、`4` |
| 3 篇 live LLM 覆盖 | **部分通过** | 3 篇中 1 篇成功触发 live LLM；其余 2 篇因 live JSON / 连接失败回退 heuristic |
| secret / 私有配置泄露检查 | 通过 | 未在 `manifest.json` 与 `logs/*.log` 中发现 `http(s)://`、原始 `api_key` / `base_url` 值、私有配置路径或明显 key 前缀；仅保留 `api_key_present` / `base_url_present` 布尔摘要 |
| 错误场景可定位 | 通过 | 异常输入返回非零并定位到缺失 manifest |

结论：logs / manifest 已能证明 live path 被触发，且未发现 secret 泄露；但 3 篇代表集中的 live LLM 覆盖仍不稳定。

## 10. 文档回写表

| 文件 | 检查结果 | 是否修改 | 说明 |
|------|----------|----------|------|
| `README.md` | 与实际一致 | 否 | CLI 入口、live route 要求与本次运行一致 |
| `AGENTS.md` | 与实际一致 | 否 | replay / testing 边界未被突破 |
| `ENVIRONMENT.md` | 与实际一致 | 否 | repo 外私有配置 + `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 约束成立 |
| `docs/validation.md` | 与实际一致 | 否 | 单篇 `phase0` / `phase1` live route 检查点已被本轮覆盖 |
| `docs/api-spec.md` | 基本一致 | 否 | CLI 入口与错误语义成立；异常输入仍是 traceback 形式 |
| `docs/logging.md` | 与实际一致 | 否 | `run_id`、`phase`、`paper_id`、`provider_tier`、`degraded`、`artifact_path`、`index.json` 均满足 |
| `docs/workflows.md` | 与实际一致 | 否 | testing 阶段仍基于非 replay 真实数据，并已回写 `test-report-v3.md` |

## 11. test-report 回写

- 已写入：`docs/cards/2026-03-27-paper-claim-graph/test-report-v3.md`

## 12. 测试结论

### 12.1 replay 结果与 formal test 结论区分

- replay 文档只作为测试前背景参考。
- 本结论基于本次新执行的非 replay 真实 runs：
  - `c8f49036-939d-4fe5-9db1-cf9adc5a9479`
  - `c5b27bc1-d1d8-412e-b5a2-a0fbc4fea9dd`

### 12.2 formal test 结论

1. **单篇 Phase0 已证明 live OCR 真正触发**：`figures.json` 显示 `route.mode=live-vision`、`successful_live_calls=8`、`summary.live_figure_count=8`，同时保留 1 次 fallback 证据。
2. **单篇 Phase1 已证明至少一条 live LLM 路径真正触发**：`claims.json` 显示先试主 live 路径，后以 `L1` live fallback 成功，`route.mode=live-llm`、`successful_live_calls=1`。
3. **phase2 / phase3 链路继续成立**：单篇与 3 篇 run 的 `phase2.status`、`phase3.status` 均为 `completed`。
4. **Schema / logs / manifest / docs 在本轮 live run 上保持一致**：单篇校验 `15` 个 JSON、3 篇校验 `29` 个 JSON，日志字段契约满足，文档入口与实际命令一致。
5. **3 篇 live `run-all --paper-limit 3` 已复测成功，但 live LLM 覆盖不稳定**：3/3 papers 有 live OCR 成功；仅 1/3 papers 取得 live LLM 成功，另外 2 篇因 live JSON / 连接问题回退 heuristic。
6. **10 篇 live 全量 formal coverage 本轮未完成**：本次没有执行 `run-all --paper-limit 10` 的 live 正式测试，因此不能声称 10 篇 live 全量已被 formal coverage。

### 12.3 总结

- 当前 testing 结论：**部分通过**。
- 是否可直接视为 10 篇 live 正式验收完成：**否**。
- 是否需要因本轮结果立即回退 execute：**否**；本轮未出现语法 / 导入 / 参数级阻塞 bug。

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
