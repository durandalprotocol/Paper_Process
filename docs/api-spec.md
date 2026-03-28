# CLI / 文件接口说明

## 接口定位

本 MVP 不扩展 HTTP 服务；对外接口以 CLI + 文件契约为主。

## CLI 命令

| 命令 | 输入 | 输出 | 错误语义 |
|------|------|------|----------|
| `private-config-bridge` | `--source` `--target?` | 输出一个 **repo 外** JSON 路径；仅作兼容导出/调试辅助，不再是正式运行前提 | source 不存在、source/target 非法、target 位于 repo 内时非零退出 |
| `phase0` | `--input-root` `--paper-limit` / `--paper-id` / `--paper-concurrency-limit?` | `runs/<run_id>/papers/<paper_id>/phase0/*.json`；`figures.json` 需带脱敏 `route`、`sdk_family`、`request_mode` 与 figure 结构化摘要 | 输入文件缺失、schema 校验失败、live OCR 调用失败时非零退出或安全降级 |
| `phase1` | `--run-id` | `runs/<run_id>/papers/<paper_id>/phase1/*.json`；`claims.json` 需带脱敏 `route`、`sdk_family`、`request_mode` | 上游 phase0 artifacts 缺失、不合法或未通过 hard gate 时非零退出；live LLM 调用失败时安全降级 |
| `phase2` | `--run-id` | `runs/<run_id>/graph/phase2/{graph,relations,confidence}.json` | phase1 artifacts 缺失、不合法或未通过 hard gate 时非零退出，并把 manifest 标记为 `invalid_run=true` |
| `phase3` | `--run-id` | `runs/<run_id>/reports/phase3/{clusters,matrix,controversy-report}.json` | phase2 artifacts 缺失、不合法或未通过 hard gate 时非零退出，并把 manifest 标记为 `invalid_run=true` |
| `run-all` | `--input-root` `--paper-limit` / `--paper-concurrency-limit?` | 同一 `run_id` 下 phase0~3 全部产物 | 任一阶段失败或 gate 阻断即非零退出；manifest 需记录 `blocked_after_phase` 与 `gate_failures[]` |

## 文件合同

- 所有产物都必须是 schema-valid JSON
- 所有产物路径都必须可从 `manifest.json` 追溯
- provider 路由只记录结构化摘要、`sdk_family`、`request_mode`、`request_path`、live 调用计数与 degraded 状态
- `phase1/claims.json.route.attempted_live_calls` / `successful_live_calls` / `failed_live_calls` 表示 **chunk 级**覆盖结果；若发生同层重试，则额外落盘 `api_attempt_count` / `api_success_count` / `api_failed_count` 作为原始调用观测
- `phase0.sectioning` 必须把 `Literature Selection` / `Publication Bias` / `Funnel Plot` / PRISMA 流程性章节降为 `priority=0`，避免把筛选流程或图示说明误当成正文 claim 输入
- Gemini SDK vs OpenAI SDK 的选择必须由 provider/base_url compatibility 决定，不能只看模型名
- `Deepseek + deepseek-*` 必须保持 `openai-compatible + chat.completions`
- `Foxcode/newcli codex + gpt-5.4` 必须固定 `openai-compatible + responses`，并由运行时代码用 `httpx` 直连 `/responses`
- responses JSON 约束不得依赖顶层 `instructions`；必须放进 `input[]` 中的 `developer/system` message
- responses SSE 必须从 `data:` 事件解析，最终以 `response.completed.output_text` 作为主结果；仅在缺少 completed 文本时才允许 delta fallback
- `Foxcode/newcli + https://code.newcli.com/gemini + gemini-*` 必须固定 `gemini-native + generateContent`，并使用 `apiVersion=v1beta`、自定义 `httpx` client、`http2=False`
- 不记录明文 secret 或私有 endpoint
- runtime 默认可直接读取仓库内 `credentials/credentials.json`；环境变量可覆盖；`PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 仅作可选兼容补充
- `manifest.json` 可额外记录 `invalid_run`、`blocked_after_phase`、`gate_failures[]` 等质量门禁状态
- `manifest.json` 现正式要求落盘 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats`
- `phase0` 默认以 `min(5, paper_count)` 启用 paper-level 并发；可通过 `--paper-concurrency-limit 1` 回退到串行基线
- `papers[*].phases.phase0.gate.metrics` 必须包含 `section_chunk_count`、`priority_section_count`、`covered_priority_section_count`、`covered_priority_char_count`、`priority_char_coverage_ratio`、`short_chunk_count`、`long_chunk_count` 等反作弊审计字段；这些字段用于解释历史 fail / 当前 pass 的差异，不改变原有 hard gate 的通过门槛

## Phase2 / Phase3 合同补充

- `graph.json`：节点 = `paper/claim/evidence/drug`；边 = `CONTAINS` / `SUPPORTS|CONTRADICTS` / `ABOUT_DRUG` / `EQUIVALENT|SIMILAR`。
- `relations.json`：`items[]` 至少包含 `edge_type`、`relation`、`similarity`、`confidence`、`explanation`；`route` 必须写明是 live 还是 heuristic。
- `confidence.json`：`items[]` 至少包含 `base_confidence` / `final_confidence`；`propagation` 必须写 `iterations` / `converged` / `max_delta`；`feedback_checks[]` 必须显式记录三类 feedback trigger 是否已检查。
- `clusters.json`：每个 cluster 至少包含 `representative`、`global_confidence`、`by_paper[]`、`cross_paper_stats`。
- `matrix.json`：行 = clusters，列 = papers，单元格必须是 `{stance, confidence}`，不能回退到不透明频次数值。
- `controversy-report.json`：必须输出 `topic` / `side_a` / `side_b` / `possible_reasons[]` / `severity`；若降级，必须显式标记 `degraded` / `quality_flag`。
