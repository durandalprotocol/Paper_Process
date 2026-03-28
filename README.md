# Paper Claim Graph

## 项目定位

本仓库当前承载一个 **docs-first、card-first、Python-only** 的 paper claim graph MVP。

目标是在不引入 HTTP 服务的前提下，围绕真实 `paper-assets/` 输入建立统一 CLI 与 typed artifacts 流水线：

- Phase0：清洗 / 章节切分 / 表格 / 图注 / chunk 输出
- Phase1：claims / evidences / entities 抽取
- Phase2：claim graph / relations / confidence 构建
- Phase3：clusters / matrix / controversy report 聚合

本次 MVP 基线面向当前 **10 篇**真实 paper-assets，但 CLI、manifest、schema 与目录结构必须保持对 **15+ papers** 可扩展。

## 核心边界

1. `paper-assets/` 是 immutable real inputs。
2. `runs/<run_id>/` 是 canonical runtime outputs。
3. 旧的 `paper-assets/*/claims/claims.json` 只可做参考样本，不是本系统 canonical 输出。
4. 对外接口以 **CLI + 文件契约** 为主；`openapi/openapi.yaml` 维持最小 health baseline。
5. 明文 API key / 私有 endpoint 不得落盘到 repo、docs、cards、artifacts 或运行产物。

## 统一 CLI

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

说明：

- `phase0` 直接消费真实 `paper-assets/<paper_id>/content/content.json`、`parse/mineru/full.md`、`layout.json`、`images/*` 与 `parse-artifact-manifest.json`
- `phase0` 默认启用 paper-level 并发（当前默认上限为 `min(5, paper_count)`）；如需回退到串行基线，可显式传 `--paper-concurrency-limit 1`
- `phase1~3` 只消费上游 validated artifacts，不直接回读原始输入目录
- `run-all` 负责在同一 `run_id` 下串联 Phase0→3
- 若 live provider / OCR 已通过环境变量，或通过仓库内 `credentials/credentials.json`（正式默认源）启用，`phase0/figures.json` 与 `phase1/claims.json` 必须写出脱敏 route 摘要，证明 live 路径被触发
- 若 live provider / OCR 未配置，命令必须安全降级或明确失败，不能伪造 live 结论

## 仓库结构

```text
.
├── AGENTS.md
├── ENVIRONMENT.md
├── README.md
├── docs/
├── openapi/
├── paper-assets/
├── paper_claim_graph/
│   ├── cli.py
│   ├── config.py
│   ├── run_manifest.py
│   ├── phase0/
│   ├── phase1/
│   ├── phase2/
│   ├── phase3/
│   └── providers/
├── runs/
├── schemas/
├── logs.py
├── validators.py
└── requirements.txt
```

## 运行产物约定

每次运行固定写入：

```text
runs/<run_id>/
├── manifest.json
├── paper-manifest.json
├── papers/<paper_id>/phase0/{sections,chunks,tables,figures}.json
├── papers/<paper_id>/phase1/{claims,evidences,entities}.json
├── graph/phase2/{graph,relations,confidence}.json
├── reports/phase3/{clusters,matrix,controversy-report}.json
└── logs/
```

`manifest.json` 负责记录：

- run_id
- paper 集合与输入来源
- 每阶段状态
- `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats`
- provider tier 摘要
- degraded 标记
- 关键 artifact 路径

`graph/phase2/*.json` 当前合同：

- `graph.json`：显式输出 `paper` / `claim` / `evidence` / `drug` 节点，以及 `CONTAINS` / `SUPPORTS|CONTRADICTS` / `ABOUT_DRUG` / `EQUIVALENT|SIMILAR` 边。
- `relations.json`：显式输出跨论文关系、relation route 摘要、矛盾分析与 quality flags。
- `confidence.json`：显式输出 claim 级 `base_confidence` / `final_confidence`、传播收敛状态与 feedback checks。

`reports/phase3/*.json` 当前合同：

- `clusters.json`：输出 representative、global_confidence、`by_paper[]` 与 `cross_paper_stats`。
- `matrix.json`：输出 `rows=clusters`、`columns=papers`、单元格 `{stance, confidence}`。
- `controversy-report.json`：输出结构化争议两侧、原因、severity，并在降级时显式写 `degraded` 与 `quality_flag`。

## 配置与安全

所有 provider 配置按以下优先级读取：

1. 环境变量：`L1_*`、`L2_*`、`L3_*`、`OCR_*`、`EMBEDDING_*`
2. 仓库内 `credentials/credentials.json`（正式默认源）
3. 可选本地私有配置路径：由环境变量 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向 JSON 文件（兼容旧流程，不再是正式运行前提）

其中：

- 环境变量始终覆盖其他来源。
- 若未设置环境变量，runtime 会直接读取仓库内 `credentials/credentials.json`。
- `private-config-bridge` 仍可保留为可选导出/兼容工具，但正式运行不再依赖 repo 外路径。
- manifest / logs / docs / cards 仍然只允许记录脱敏 provider 摘要，不记录 secret 原文。

如需把仓库内配置导出到 repo 外临时文件，可选执行：

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli private-config-bridge --source credentials/credentials.json
```

当前 MVP 默认提供：

- 安全配置读取
- provider tier 摘要
- 基于 `provider + base_url + model family` 的 SDK / endpoint 路由判定（不是只看模型名）
- 无 secret 的 manifest / 日志 / schema 校验
- live OCR figure enrichment 与最小 live LLM claim extraction
- 未配置或 live 调用失败时的降级路径

当前已验证的 provider SDK / endpoint 路由约束：

- `Deepseek + deepseek-*` 走 **OpenAI SDK / chat.completions**
- `Foxcode/newcli codex + gpt-5.4` 走 **直连 `httpx` /responses SSE**：不要依赖顶层 `instructions`，而是把约束放进 `input[]` 内的 `developer/system` message，并从 `response.completed` 提取最终 `output_text`
- `Foxcode/newcli + https://code.newcli.com/gemini + gemini-*` 走 **Gemini SDK / generateContent**，固定 `apiVersion=v1beta`，并使用 `http2=False` 的自定义 `httpx` client
- `google/gemini-*` 若经由 `OpenRouter` 暴露，仍走 **OpenAI SDK**，不能因为模型名含 `gemini` 就强制走 Gemini SDK
- 运行时代码允许为 OpenAI-compatible SDK 推导请求基路径，但**不会回写凭据源文件内容**

当前 MVP **不**在仓库中保存任何明文 key / base URL 快照。

`credentials/credentials.json` 现为正式默认 runtime 配置源；若用户曾在对话、日志或外部渠道暴露过凭据，必须轮换已暴露凭据，但不要在 docs / report / 运行产物中复写这些值。

## 质量门禁与 invalid run 语义

- `phase0` 产物必须满足 LaTeX 清洗、断词修复、section typing / priority / filtering、chunk/table/figure contract，才能放行到 `phase1`
- `phase1` 产物必须满足 claim / evidence / entity hard gates，才能放行到 `phase2`
- `phase2` 产物必须满足图节点/边、跨论文关系、边权与置信传播 hard gates，才能放行到 `phase3`
- `phase3` 产物必须满足 cluster representative / matrix / controversy-report 合同，且不得重新引入 metadata 污染标签
- `phase2` 或更早阶段若 hard gate 失败，`phase2` / `phase3` / `run-all` 必须把当前 run 标记为 `invalid_run=true`，并记录 `blocked_after_phase` 与 `gate_failures[]`
- execute 阶段允许用 replay 做高频回归，但 replay 结论不能替代 formal test；formal test 仍必须使用非 replay 真实数据

## 文档与工作流

- `AGENTS.md`：phase / card / replay / execute / test 纪律
- `ENVIRONMENT.md`：环境与配置边界
- `docs/index.md`：文档阅读顺序
- `docs/validation.md`：schema 校验与 replay / test 边界
- `docs/cards/2026-03-27-paper-claim-graph/card-v2.md`：当前锁定计划卡

## 真实命令回归入口

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

execute 阶段可结合 replay 做高频回归；formal test 仍必须使用非 replay 真实数据重新验收。
