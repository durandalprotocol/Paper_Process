# Execute Report v4 — Paper Claim Graph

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
| 本次 execute 目标 | 从仅 degraded / heuristic / layout-only 路径推进到具备 live OCR + 至少一条 live LLM 实际覆盖能力，并完成最小必要真实验证 |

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
- 计划意图类型：在锁定计划下补齐 live provider / OCR 最小可用链路，同时保持 degraded 路径可工作
- 文档更新项：`README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md`
- Schema 更新项：`schemas/phase0-figures.schema.json`
- 代码修改项：`paper_claim_graph/config.py`、`paper_claim_graph/providers/{llm_router,ocr_router,openai_compatible}.py`、`paper_claim_graph/phase0/{figures,chunking}.py`、`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py`
- 日志要求：manifest / logs 必须出现 `provider_tier`、`degraded`、`artifact_path`、live 调用计数摘要，不泄露 secret
- 校验要求：继续使用 schema-valid JSON；live 真实验证只允许读取 repo 外私有配置

## 3. 虚拟环境确认

已执行：

```bash
pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '%s\n' '未找到虚拟环境 Python'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV" && printf 'HOME=%s\n' "$HOME"
```

结果：工作目录为仓库根目录；`.venv/Scripts/python.exe` 存在；后续真实命令均直接使用 `.venv/Scripts/python.exe`。

## 4. replay / regression 输入确认

- 已读取 `artifacts/validation-targets.json`
- 已读取 `replay-plan-v1.md`
- 已读取 `replay-sources-v1.md`
- 已读取 `replay-report-v1.md`
- 已读取 `artifacts/regression-profile.json`
- 已读取 `execute-report-v1.md`、`execute-report-v2.md`、`execute-report-v3.md`
- 已读取 `test-report-v1.md`、`test-report-v2.md`
- 已读取 `human_input_doc/OCR.txt`、`human_input_doc/LLM_rules.txt`

确认结论：

1. replay 来源真实，仍以 `paper-assets/*`、repo 外私有配置结构与 execute 新 run 为边界。
2. replay 只做 execute 高频回归，formal test 仍需后续非 replay 真实验收。
3. 本次 execute 需要真正覆盖的结论是：live OCR 触发、至少一条 live LLM 路径触发、manifest/logs/schema/doc 一致。

## 5. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | 完成 | 补充 live OCR / live LLM、repo 外私有配置、仓库内 credentials 只作一次性模板输入边界 |
| AGENTS.md 更新 | P0 | 完成 | 已核对；本次不改 phase / replay / test 正文规则 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 补充 credentials 迁移流程、repo 外私有配置要求、live phase0/phase1 命令入口 |
| docs/* 更新 | P0 | 完成 | 更新 `docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md` |
| Schema 更新 | P1 | 完成 | 扩展 `phase0-figures` 合同，加入 `route`、figure enrichment 字段 |
| 代码修改 | P1 | 完成 | 落地 live OCR / live LLM 最小链路与安全回退 |

P0 已完成，允许继续代码修改。

## 6. Schema 更新

- 已更新：`schemas/phase0-figures.schema.json`
- 变化：增加 root `route`；figure item 增加 `extraction_method`、`provider_tier`、`degraded`，并允许结构化 figure enrichment 字段
- 明确未改：Phase1 claim schema 已允许 root `route`，本次只复用既有合同

## 7. 小步修改与最小相关真实回归

### 7.1 文档先行

实际修改：

- `README.md`
- `ENVIRONMENT.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/logging.md`
- `docs/validation.md`
- `docs/api-spec.md`

### 7.2 代码改动组 A：配置 / 路由 / live client

实际修改：

- `paper_claim_graph/config.py`
  - 私有配置读取增加标准化与 `live_ready`
  - 运行时保留 in-memory `runtime` 配置；manifest 仍只写脱敏摘要
- `paper_claim_graph/providers/llm_router.py`
  - 默认把 claim live 路由首选设为 `L2`
  - 未就绪时返回安全 heuristic fallback
- `paper_claim_graph/providers/ocr_router.py`
  - OCR 配置完整时返回 `live-vision` 路由
- `paper_claim_graph/providers/openai_compatible.py`
  - 新增 OpenAI-compatible chat/vision 调用封装
  - 新增 JSON 抽取、错误脱敏、图片 base64 组装逻辑

最小相关真实回归：

```bash
.venv/Scripts/python.exe -m compileall paper_claim_graph logs.py validators.py && .venv/Scripts/python.exe -c "import validators; print(','.join(validators.list_schemas()))"
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
```

结果：通过；compile / schema list 正常；私有配置只输出脱敏 `configured/live_ready/provider/model` 摘要。

### 7.3 代码改动组 B：Phase0 live OCR figure enrichment

实际修改：

- `paper_claim_graph/phase0/figures.py`
  - 从 `![](images/...) + caption` 建立 figure/image 配对
  - live OCR 成功时写入 `figure_type`、`description`、`data_points`、`conclusion`
  - live OCR 失败时记录脱敏 warning 并回退 `layout-only`
- `paper_claim_graph/phase0/chunking.py`
  - figure chunk 改为优先拼接 caption + live OCR 结构化摘要
- `paper_claim_graph/cli.py`
  - `phase0` 改为把实际 figure route 写入 artifacts / manifest / logs

最小相关真实回归：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
```

结果：通过；生成 run `4373a6d3-39cd-4dd5-88a2-f15ab61b98c3`。

- `papers/017e8499-ef4b-4594-a8b9-41f53cb4e00a/phase0/figures.json` 显示 `route.mode=live-vision`
- `route.successful_live_calls=6`
- `summary.live_figure_count=6`
- 同时保留 `failed_live_calls=3` 的 layout-only 回退证据

### 7.4 代码改动组 C：Phase1 live LLM claims + L1 降级 live fallback

实际修改：

- `paper_claim_graph/phase1/extract_claims.py`
  - Phase1 claim extraction 优先尝试 `L2` live JSON 抽取
  - 若主 live 路由失败，则记录 warning 并尝试 `L1` live fallback
  - 若 live 全部失败，再回到 heuristic fallback
- `paper_claim_graph/cli.py`
  - `phase1` 把每篇 paper 的实际 route（含 `successful_live_calls`）写入 manifest / logs

最小相关真实回归：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 4373a6d3-39cd-4dd5-88a2-f15ab61b98c3
```

结果：通过；同一 run 的 `claims.json` 显示：

- `route.mode=live-llm`
- `route.provider_tier=L1`
- `route.reason=Primary live LLM route failed; downgraded to L1 live claim extraction.`
- `route.successful_live_calls=1`
- 输出 5 条 live claim items，item 级 `extraction_method=live-llm`

### 7.5 同 run 后续链路验证

已执行：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 4373a6d3-39cd-4dd5-88a2-f15ab61b98c3 && PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 4373a6d3-39cd-4dd5-88a2-f15ab61b98c3
```

结果：通过；`phase2` 产出 `graph/relations/confidence`，`phase3` 产出 `clusters/matrix/controversy-report`。

### 7.6 3 篇代表集 live 回归

已执行：

```bash
PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="C:/Users/21983/.paper-claim-graph/config.json" .venv/Scripts/python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
```

结果：通过；生成 run `b9b04cb1-b1ed-4ec5-a93c-4645b693909e`。

- Phase0：3/3 papers 都出现 `figure_mode=live-vision`
- 代表集 live OCR 成功数：`8 + 3 + 2`
- Phase1：2/3 papers 出现 `successful_live_calls=1`，1 篇因 live 失败回退到 heuristic
- Phase2 / Phase3：3 篇代表集端到端 artifacts 全部落盘

### 7.7 未执行的高成本项

- `run-all --paper-limit 10` **本次未执行**。
- 原因：本轮 execute 已完成单篇 live 验证与 3 篇代表集 live 回归；继续做 10 篇 live 全量会显著增加 OCR / LLM 外呼成本与时延。
- 边界：不伪造 10 篇 live 全量结论；留待后续 testing / 用户批准的更高成本验证。

## 8. 日志接入

### 8.1 实际日志触点

| 触点 | 文件 / 函数 | 结果 |
|------|-------------|------|
| OCR route | `cli.py:run_phase0` | `phase0:route` 写出 `provider_tier=OCR`、`degraded` |
| live OCR 失败 | `phase0/figures.py` | `phase0:live_ocr_failed` 写出 `error_code` 与脱敏 `detail` |
| figure artifacts | `cli.py:_log_artifact_writes` | `artifact_path` 进入 `flow.log` / `data.log` / `index.json` |
| LLM route | `cli.py:run_phase1` | `phase1:route` 写出 `provider_tier`、`degraded` |
| live LLM 失败 | `phase1/extract_claims.py` | `phase1:live_claims_failed` 写出脱敏失败摘要 |
| per-paper live 摘要 | `cli.py:run_phase1` | `phase1:paper` 写出 `successful_live_calls` |

### 8.2 当前日志 happy-path / fallback 结论

- 单篇 run `4373a6d3-39cd-4dd5-88a2-f15ab61b98c3`：`flow.log` / `data.log` 明确出现 `provider_tier=OCR`、`live_figure_count=6`、`provider_tier=L1`、`successful_live_calls=1`
- 3 篇 run `b9b04cb1-b1ed-4ec5-a93c-4645b693909e`：`manifest.json` 与 logs 可看到 `live_papers=3/3`（OCR）与 `live_papers=2/3`（LLM）
- 未发现 secret、完整 provider 响应全文或私有 endpoint 全值落盘

## 9. Schema 校验接入

- 继续沿用 `validators.validate_input(..., strict=True)` + `validate_file(..., strict=True)`
- 已被本轮真实命令覆盖的 schema / 文件级校验：
  - `paper-manifest.json`
  - `manifest.json`
  - `phase0/{sections,chunks,tables,figures}.json`
  - `phase1/{claims,evidences,entities}.json`
  - `phase2/{graph,relations,confidence}.json`
  - `phase3/{clusters,matrix,controversy-report}.json`
- 新增合同重点：`phase0-figures` 现要求 root `route` 与 live figure fields 合法

## 10. execute-report 回写

- 已回写：`docs/cards/2026-03-27-paper-claim-graph/execute-report-v4.md`

## 11. Git 提交

| 项目 | 结果 |
|------|------|
| 提交前摘要 | 已完成 live OCR / live LLM 最小链路、文档与 schema 一致性更新、真实命令回归 |
| 提交消息 | 未生成 |
| 提交结果 | **未执行；用户明确要求不允许 git commit** |

## 12. 输出执行报告

### 12.1 实际修改文件 / 函数

- `README.md`
- `ENVIRONMENT.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/logging.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `schemas/phase0-figures.schema.json`
- `paper_claim_graph/config.py`
- `paper_claim_graph/providers/openai_compatible.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/providers/ocr_router.py`
- `paper_claim_graph/phase0/figures.py`
- `paper_claim_graph/phase0/chunking.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/cli.py`
- `credentials/credentials.json`（恢复为无 secret 模板）

### 12.2 未完成项

- `L2` claim extraction 仍存在真实环境下 JSON 不完整 / reasoning token 吞噬问题；当前以 `L1` live fallback 保证最小 live LLM 覆盖
- live OCR 在多图论文上仍会出现少量 remote disconnect / 非 JSON 响应；但 layout-only fallback 已保留可定位证据
- 10 篇 live 全量 run 未在本次 execute 中完成，不能把 3 篇代表集结果外推成正式 10 篇结论

### 12.3 结论

1. **live OCR 已真实触发**：单篇 run 成功写出 6 个 live figure enrichments；3 篇代表集均至少出现部分 live OCR 成功。
2. **live LLM 已真实触发**：单篇 run 中 `phase1/claims.json` 明确记录 `successful_live_calls=1`；3 篇代表集有 2 篇通过 live L1 fallback 完成 claim extraction。
3. degraded 路径仍保留：live 失败时不会中断整条 CLI，而是记录 warning 并回退到 layout-only / heuristic。
4. repo 内 secret 边界已恢复：真实配置已迁移到 repo 外私有配置；仓库内 `credentials/credentials.json` 已恢复空模板。
5. 从 execute 角度，已具备重新进入 testing 的条件；但 testing 必须如实覆盖 `L2` 失败模式与 10 篇 live 全量是否需要进一步验证。

## 13. 检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在
- [x] regression profile 确认章节存在
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在（AGENTS 本次明确无需改正文）
- [x] 小步修改与最小相关回归章节存在
- [x] execute-report 回写章节存在
- [x] Git 提交章节存在
- [x] 执行检查清单存在
