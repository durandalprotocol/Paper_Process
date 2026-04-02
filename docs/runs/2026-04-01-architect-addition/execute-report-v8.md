# execute-report-v8

## 1. 本轮输入需求 / PRD

- runtime: `E:\Workspace\LLM_process\.opencode\runtime\current-phase.json`
- latest execute / audit / diagnosis:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v7.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v7.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v8.md`
- PRD / acceptance / schema:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-image-understanding.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-table-structuring.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-cross-source-validation.md`
- user constraints:
  - continue automatically
  - preserve MinerU precise mode path
  - keep high-concurrency verification
  - do not leak secrets
  - do not commit unrelated dirty files or credentials

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v8.md` 的 `fix_order / execute_plan`，先补一条共享 StructuredPreprocess provider gateway，再把 `TextCleaning / TableStructuring / ImageUnderstanding / CrossSourceValidation` 拉回各自模块内的 L1 / OCR+L1 路径。
- 解决 `AUDIT-016`：不再让这 4 个 PRD 明示模型模块停留在 rule-only / local processing。
- 解决 `AUDIT-017`：用一条新的 `phase0 -> phase1` lineage 重新绑定本轮证据；本报告只引用本轮 fresh rerun 与当前最终工作树对应的结果。

## 3. 本轮实际修改的代码范围

- `server/stages/structured_preprocess/provider_gateway.py`
  - 新增共享 provider gateway/context，复用 `paper_claim_graph.config`、`providers.llm_router`、`providers.ocr_router`、`openai_compatible`、`gemini_native`。
- `server/stages/structured_preprocess/consumer.py`
  - 在 StructuredPreprocess 入口接收并向 4 个模型模块透传共享 provider context。
- `paper_claim_graph/cli.py`
  - 在 phase0 入口构建共享 provider context 并传入 `StructuredPreprocessConsumer.run(...)`。
  - phase0 debug projection 现在把 `provider_tier / extraction_method / model_backed / quality_flags` 显式投影到 text/table/visual artifacts。
- `server/orchestrator/pipeline.py`
  - `demo-upstream` 路径也复用同一 StructuredPreprocess provider context。
- `server/stages/structured_preprocess/text_cleaning.py`
  - 主路径改为 L1 JSON 清洗/分类；本地规则退回 fallback / guardrail。
  - 保留 metadata family 保护，并把 heading-only block 强制降为 skip priority，避免 heading 噪声重新污染 chunk gate。
- `server/stages/structured_preprocess/table_structuring.py`
  - 主路径改为 L1 表格结构化与 summary 生成；本地 HTML 解析退回 fallback。
- `server/stages/structured_preprocess/image_understanding.py`
  - 主路径改为 OCR 读图 + L1 语义解释两段式；输出显式记录 `provider_route / ocr_route / extraction_method / model_backed`。
- `server/stages/structured_preprocess/cross_source_validation.py`
  - 主路径改为 L1 explanation-bearing flags；旧 exact-match 逻辑保留为 fallback。
- `server/stages/structured_preprocess/chunk_fusion.py`
  - 保持纯代码。
  - 只补了兼容性后处理：对 `< MIN_CHUNK_CHARS` 的相邻同 section text/mixed chunks 做纯代码合并，修复第一次 fresh rerun 暴露的 `P0-G05` 短块回归。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `.venv\Scripts\python.exe -m compileall server\stages\structured_preprocess\provider_gateway.py server\stages\structured_preprocess\consumer.py server\stages\structured_preprocess\text_cleaning.py server\stages\structured_preprocess\table_structuring.py server\stages\structured_preprocess\image_understanding.py server\stages\structured_preprocess\cross_source_validation.py server\orchestrator\pipeline.py paper_claim_graph\cli.py`
- `.venv\Scripts\python.exe -m compileall server\stages\structured_preprocess\text_cleaning.py server\stages\structured_preprocess\chunk_fusion.py`
- `$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 0f3d2ebd-2878-4288-a435-9b95430ea111 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- exploratory validation (发现短块回归后未作为最终证据使用):
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 2cfdc7eb-3269-4383-bfe2-e3edec238f7f --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 2cfdc7eb-3269-4383-bfe2-e3edec238f7f --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 2cfdc7eb-3269-4383-bfe2-e3edec238f7f`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 2cfdc7eb-3269-4383-bfe2-e3edec238f7f --chunk-concurrency-limit-per-paper 128`
- final validation lineage:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 76b09578-444e-4a72-9566-bf6f21954f95 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 76b09578-444e-4a72-9566-bf6f21954f95 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 76b09578-444e-4a72-9566-bf6f21954f95`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 76b09578-444e-4a72-9566-bf6f21954f95 --chunk-concurrency-limit-per-paper 128`

## 5. 本轮验证结果

- `demo-upstream` 真实结果：
  - `repository_kind=PostgresUpstreamAuthorityRepository`
  - MinerU 路径仍是 precise mode，`precise_mode_enabled=true`
  - StructuredPreprocess workspace 仍指向 `paper-assets/43f27450-d478-44c8-a971-ab65e99e00b4/parse/mineru`
- exploratory run `2cfdc7eb-3269-4383-bfe2-e3edec238f7f`：
  - provider 接线已工作，但 `phase0-status` 仍报 `P0-G05`
  - `short_chunk_count=2`, `min_section_chunk_length=129`
  - 暴露出 heading priority / short-chunk merge 回归；本轮随后修复 `text_cleaning.py` 与 `chunk_fusion.py`
- final run `76b09578-444e-4a72-9566-bf6f21954f95`：
  - `run_manifest.provider_summary.groups.L1/OCR` 都是 `live_ready=true`
  - `phase0.gate.passed=true`, `failures=[]`
  - `section_chunk_count=33`
  - `short_chunk_count=0`, `min_section_chunk_length=206`, `max_section_chunk_length=2123`
  - `priority_char_coverage_ratio=0.99`
  - `phase1.gate.passed=true`, `claim_count=11`, `evidence_count=11`, `entity_count=4`
  - `concurrency_stats`: `paper_max=1`, `chunk_max=12`, `llm_peak_inflight=12`
  - `phase1/extraction.json.route.telemetry`: `chunk_concurrency_limit_per_paper=12`, `global_llm_call_limit=128`, `api_success_ratio=1.0`, `retry_count_total=0`
- 直接核对 fresh artifacts：
  - `clean_texts.json` / `text.json` 已显式出现 `provider_tier=L1`, `extraction_method=l1-text-cleaning`, `model_backed=true`
  - `clean_tables.json` 已显式出现 `provider_tier=L1`, `extraction_method=l1-table-structuring`, `model_backed=true`
  - `clean_images.json` 已显式出现 `provider_tier=OCR+L1`, `extraction_method=ocr-plus-l1-image-understanding`, `model_backed=true`
  - `cross_source_flags.json` 已显式出现 `provider_tier=L1`, `model_backed=true`
  - grep `peer review|data availability statement|data sharing|orcid` 只在 clean/text projection 中作为 metadata family 存在，未重新回落为 short fused chunks

## 6. 本轮 commit hash 与回退点说明

- 本轮回退边界：`StructuredPreprocess provider gateway + 4 个 PRD 模型模块接线 + chunk_fusion short-chunk compatibility fix + execute-report-v8`
- commit hash：见本轮 execute 返回的最终提交 hash（本报告描述的 fresh rerun 只对应这一个自然边界）
- 回退时只需回退该单个 commit；不要混入当前工作区里与 `human_input_doc/...`、`.gitignore`、`paper-assets/.../parse-artifact-manifest.json` 相关的无关脏改动

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：StructuredPreprocess 入口没有共享 provider gateway/context
  - 已修：phase0 / demo-upstream 入口统一构建并注入 `StructuredPreprocessProviderContext`
  - 预期消除：各模块各自绕过 provider infra、重复自造凭证栈的问题
- 根因 2：`TextCleaning / TableStructuring / ImageUnderstanding / CrossSourceValidation` 退化成 rule-only
  - 已修：4 个模块都已有主 L1 / OCR+L1 path，本地规则只剩 fallback / guardrail
  - 预期消除：`AUDIT-016` 指向的 PRD 架构偏离
- 根因 3：fresh rerun 证据没有绑定到本轮最终实现
  - 已修：本报告只以 final lineage `76b09578-444e-4a72-9566-bf6f21954f95` 作为正式验证链
  - 预期消除：`AUDIT-017` 指向的 mixed-epoch 证据漂移
- 下游症状实证：
  - `P0-G05` 在 final lineage 中消失
  - `phase1` 在同一 lineage 中恢复通过
  - StructuredPreprocess phase0 artifacts 中已能直接看到 model-backed provenance，而不是只剩纯本地 heuristic 痕迹

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `phase1/extraction.json.route.quality_flags` 仍含多条 `empty_live_claim_set_auditable_fallback`，这在 `audit-report-v7` 已被记为 non-blocking；本轮未继续收敛这一问题。
- `clean_images.json` 中第 1 张图仍带 `ocr_live_call_failed / caption_only_extraction` 类质量标记，但模块路径已经真实走过 OCR+L1；这轮修的是 PRD-required path 与 formal provenance，不是把所有单图质量波动都清零。
- `phase0.gate.metrics.uncovered_priority_headings` 仍有 12 个 heading-level 未覆盖项，但 `priority_char_coverage_ratio=0.99`、`short_chunk_count=0`、gate 已通过；这轮没有继续把 heading coverage 追到 100%。
