# execute-report-v10

## 1. 本轮输入需求 / PRD
- 用户要求：继续 quality execute，只做 execute 收尾，按自然边界提交代码与报告。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v2.md`
- 审计输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v9.md`
- 诊断主计划输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v6.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 唯一 blocker：`B5-release-gate-still-failed-by-degraded-upstream-surface`（来自 audit v9）。
- 按 diagnosis v6 `step_1 -> step_5 / execute_plan 1 -> 5` 推进：
  - 把 capacity/quota 错误升格为一等公民。
  - 去掉重试放大，按新供应商能力把 L1/L2 并发默认切到 `128/64`。
  - 扩大 Phase1 候选句路由，减少 `no_candidate_sentences` / skipped path。
  - 真实 rerun `phase1`，再 rerun `phase2/phase3` 复核 refreshed `independent-only`。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/extract_claims.py`
  - same-vendor L1 默认并发上限改为 `128`，全局 LLM 调度默认上限改为 `128`。
  - 将 `403/429/quota/capacity/pre_consume_token_quota_failed/SQLITE_BUSY` 等统一归类到 capacity/rate-limit 路径。
  - 拉长 rate-limit backoff，引入 shared cooldown，避免 provider 压力被继续放大。
  - Phase1 transport 调用显式传 `transport_retry_attempts=1`，不再叠加 provider 内层重试。
  - 扩大 candidate sentence fallback，允许高价值句在主路由过窄时补入 live extraction。
  - 修正 paper 级 `api_success_ratio` 统计口径，改为按 chunk live-call 成功率，而不是按内层 attempt 失败数放大。
  - 修正 live 成功但空结果被误记成 skipped/degraded 的问题；这类 chunk 改记为 `empty_live_claim_set`，不再把整篇 paper 错判为 degraded。
- `paper_claim_graph/providers/openai_compatible.py`
  - provider retry 次数改为可配置，支持 execute 侧把 transport retry 压到 1。
- `paper_claim_graph/providers/gemini_native.py`
  - 同步 provider retry 次数改为可配置。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 L2 cluster 并行度控制，默认 `64`。
  - 将 cluster merge/review 改为可并发执行，匹配新供应商 L2 默认并发。
  - 修正并行改造过程中暴露的 `NameError`。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git diff -- paper_claim_graph/phase1/extract_claims.py paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/providers/openai_compatible.py paper_claim_graph/providers/gemini_native.py`
- `git log --oneline -5 --decorate`
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/phase1/extract_claims.py paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/providers/openai_compatible.py paper_claim_graph/providers/gemini_native.py`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli provider-summary`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`（多次真实 rerun，直到 code/runtime 一致收敛）
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...summarize phase1 extraction telemetry..."`
- `git add -- paper_claim_graph/phase1/extract_claims.py paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/providers/openai_compatible.py paper_claim_graph/providers/gemini_native.py docs/runs/2026-03-30-quality/execute-report-v10.md`
- `git commit -m "stabilize phase1 release gate under high concurrency"`
- `git status --short`

## 5. 本轮验证结果
### Phase1 refreshed telemetry（同 run：`26aae9f0-0558-4598-920e-fcfaff352f1a`）
- `provider-summary` 实测当前活跃路径：`L1/L2` 都是 `opus5`，`openai-compatible/chat.completions`。
- refreshed `extraction.json` 汇总：
  - `degraded_paper_count=0`
  - 三篇论文全部 `route_degraded=false`
  - 三篇论文全部 `api_success_ratio=1.0`
  - 三篇论文全部 `api_attempt_success_ratio=1.0`
  - 三篇论文全部 `provider_error_count=0`
  - 三篇论文全部 `rate_limit_error_count=0`
  - 三篇论文全部 `degraded_claim_ratio=0.0`
- 真实 Phase1 结束日志：`run:telemetry` 显示 `llm_stats={attempted=33, success=33, failed=0}`，`degraded=False`。
- 本轮 execute 侧已经把 audit v9 点名的 B5 上游指标显著压低到 PRD 闸门附近并在该 run 上实际过线；不再是 `3/3 degraded paper`。

### Phase2 refreshed 摘要
- `runs/.../graph/phase2/relations.json.generated_at=2026-03-31T14:53:27Z`
- `summary={candidate_pair_count:7, relation_count:7, contradiction_count:0}`
- `route={provider_tier:L2, mode:live-llm, degraded:false, attempted_live_calls:7, successful_live_calls:7}`
- 7 条 relation 全部仍为真实 `INDEPENDENT`。

### Phase3 refreshed 摘要
- `runs/.../reports/phase3/clusters.json.generated_at=2026-03-31T14:53:27Z`
- `clusters.summary={cluster_count:28, eligible_claim_count:28, final_claim_count:28, linked_relation_count:0, independent_relation_count:13, independent_only:true, multi_paper_cluster_ratio:0.0}`
- `runs/.../reports/phase3/review-report.json.summary={paper_count:3, degraded_paper_count:0}`
- `runs/.../reports/phase3/final-output.json.summary={paper_count:3, claim_count:28, evidence_count:28, entity_count:161, dangling_evidence_count:0}`
- refreshed 后 `independent-only` 仍成立；这次已不再建立在 degraded Phase1 surface 上。

## 6. 本轮 commit hash 与回退点说明
- 本轮代码与报告提交：`<pending_commit_hash>`
- 本轮回退点：`f94f340`（进入本轮前 `HEAD`）
- 本轮提交边界只包含：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/architecture_pipeline.py`
  - `paper_claim_graph/providers/openai_compatible.py`
  - `paper_claim_graph/providers/gemini_native.py`
  - `docs/runs/2026-03-30-quality/execute-report-v10.md`
- 未把 `.opencode/runtime/current-phase.json`、`.opencode/plugins/auto-continue.ts`、`tmp/*` 等无关脏改动混入本轮提交。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1（diagnosis v6 step_1 / execute_plan 1）：capacity/quota 类错误此前被 generic provider-error churn 放大。
  - 已修：统一分类到 rate-limit/capacity 路径，增加 backoff/cooldown。
  - 已消除下游症状：`provider_error_count`、`api_success_ratio` 崩塌、`route_degraded=true`。
- root_cause_2（diagnosis v6 step_2 / execute_plan 2）：same-vendor 高并发路径叠加内外层重试，放大 provider 压力。
  - 已修：provider transport retry 改为可控，Phase1 实际走 `transport_retry_attempts=1`；默认并发切到 `L1=128`，L2 cluster 默认并发切到 `64`。
  - 已消除下游症状：旧供应商假设造成的过慢/过抖配置；高并发下的重试放大。
- root_cause_3（diagnosis v6 step_3 / execute_plan 3）：候选句过窄，部分 priority chunk 提前丢到 `no_candidate_sentences` / skipped 路径。
  - 已修：扩展 fallback candidate 选择，并把 live 成功空结果从 `skipped/degraded` 中剥离出来。
  - 已消除下游症状：paper 被 `chunk_skipped` 误判 degraded；高价值 chunk 无端掉回启发式路径。
- root_cause_4（diagnosis v6 step_5 / execute_plan 5）：需要在非 degraded Phase1 上重验 `independent-only`。
  - 已完成：真实 rerun phase2/phase3，结果仍为 honest `independent-only`。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- Phase1 虽已不再 degraded，但仍有若干 `empty_live_claim_set` quality flag。当前它们不再导致 release-gate 失败，但 audit 仍需核查这些 chunk 是否对应真实无有效 claim，而不是抽取 prompt 过保守。
- refreshed `independent-only` 仍是单篇簇：`linked_relation_count=0`、`multi_paper_cluster_ratio=0.0`。execute 侧已证明这不再由 degraded 上游造成；是否符合当前语料真实语义边界，仍需 audit 最终裁决。
- `review-report.json` 里仍有较多 `revise/reject` 与 `rejected_claim_count=62`，这不再是 B5 的 release-gate blocker，但后续 audit 可能继续检查其是否影响 PRD 的完整性/覆盖率判定。
