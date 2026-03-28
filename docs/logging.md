# 日志策略

## 目标

Paper claim graph 的日志必须同时服务：

1. execute 期小步回归
2. replay / test 前的运行定位

## 最小字段

| 字段 | 说明 |
|------|------|
| `run_id` | 所有阶段必带 |
| `paper_id` | per-paper 日志必带 |
| `phase` | `phase0` / `phase1` / `phase2` / `phase3` / `run-all` |
| `provider_tier` | 只记录 tier / provider 名称，不记录 secret |
| `sdk_family` | `gemini-native` / `openai-compatible` / `none` |
| `request_mode` | `generate_content` / `chat.completions` / `responses` / `none` |
| `request_path` | `/models/*:generateContent` / `/chat/completions` / `/responses` 等脱敏请求面 |
| `config_source` | `env` / `repo_credentials` / `private_config` / 组合值 |
| `degraded` | 标记 live provider 未配置、fallback 或安全失败 |
| `artifact_path` | 产物落盘位置 |
| `input_summary` | 脱敏输入摘要 |
| `output_summary` | 脱敏输出摘要 |
| `error_code` | 失败定位字段 |
| `phase_stats` | run 级 phase 耗时聚合摘要 |
| `concurrency_stats` | run 级 paper/chunk/LLM 并发摘要 |
| `llm_stats` | run 级 LLM 调用 / 重试 / 时延摘要 |
| `embedding_stats` | run 级 embedding 调用 / batch 摘要 |

说明：

- `flow.log` 与 `data.log` 的文本日志都必须直接出现上述字段名（例如 `run_id=...`、`provider_tier=...`、`artifact_path=...`）。
- `paper_id` 只要求出现在 per-paper 事件中；run 级聚合事件可以不带 `paper_id`。
- `index.json` 必须镜像关键日志事件的结构化索引，成功 run 也不应为空数组。

## 触点

| 场景 | 最低日志要求 |
|------|--------------|
| CLI 启动 | 记录 run_id、phase、paper_limit / run_id 参数 |
| Phase0 paper lifecycle | 记录 `phase0:paper_start` 与 `phase0:paper` 摘要，至少包含 `duration_sec`、`section_chunk_count`、`priority_char_coverage_ratio`、`short_chunk_count`、`long_chunk_count`、`active_papers`/`paper_concurrency_limit` |
| Phase0 写文件 | 记录 sections/chunks/tables/figures 产物路径 |
| Phase0 live OCR | 记录 provider_tier、sdk_family、request_mode、request_path、config_source、degraded、attempted_live_calls、successful_live_calls、reason |
| Phase1 provider 路由 | 记录 provider_tier、sdk_family、request_mode、request_path、config_source、degraded、reason |
| Phase1 live LLM | 记录 provider_tier、sdk_family、request_mode、request_path、config_source、degraded、chunk 级 `attempted_live_calls` / `successful_live_calls`，必要时补充 `api_attempt_count` / `api_failed_count`、reason；coverage 统计仅针对 `priority>0` 正文 chunk，不包含 `Literature Selection` / `Publication Bias` / `Funnel Plot` / PRISMA 流程章节 |
| Schema 校验 | 记录 schema 名称、文件路径、失败原因 |
| Phase2 relation resolution | 记录 candidate_pair_count、relation_count、provider_tier、degraded、quality_flags |
| Phase2 confidence propagation | 记录 claim_count、iterations、converged、triggered_feedback_count |
| Phase3 聚合 | 记录 cluster_count、matrix row/column count、controversy_count、quality_flag |
| Run telemetry summary | 记录 `run:telemetry`，镜像 manifest 中的 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` |

推荐最小落点：

- `flow.log`：阶段启动、provider 路由、聚合摘要、warning/failure。
- `data.log`：per-paper 摘要、artifact 写入、关键统计。
- `index.json`：至少镜像 `step` / `data` / `warning` 级事件，并保留 `run_id`、`phase`、`paper_id`（若适用）、`provider_tier`、`degraded`、`artifact_path`（若适用）；当落盘 `run:telemetry` 时，必须可回读四类 telemetry 对象。
- 当 `phase0` 开启 paper-level 并发时，`index.json` 中的 `phase0:paper_start` / `phase0:paper` 必须能回读 `active_papers`、`queued_papers` 或等价字段，用于证明真实并发发生而非仅修改 telemetry 汇总值。

## 约束

- 允许记录 provider tier、`sdk_family`、`request_mode`、`request_path`、`config_source`、模型名摘要与 token/调用次数摘要
- 禁止记录真实 API key、token、私有 endpoint 全值
- 禁止把大段原文全文写入日志
- execute-report 需要回写本次实际日志触点与字段
