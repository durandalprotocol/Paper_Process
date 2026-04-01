# execute-report-v4

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/PaperParse-mineru-structured-extraction.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-physical-splitting.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-table-structuring.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-image-understanding.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-cross-source-validation.md`
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v3.md`
- latest diagnosis: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v4.md`
- 用户约束：`credentials.json` 完备但不得泄露/提交；不得回退 live precise parse；验证优先高并发，并写明请求并发与有效并发。

## 2. 本轮重点目标与对应输入来源

- 按 diagnosis-report-v4 `step_1~5 / action_1~6` 修 `AUDIT-006`、`AUDIT-007`。
- 把 StructuredPreprocess 关键字段从 `payload` 提升为正式列，并同步 migration / model / repository contract。
- 新增 authority loader，真实读取 `full.md + content_list_v2.json + layout.json + *_model.json + images/`。
- 把 PhysicalSplitting 改成 structured-object-first；下游 stage writer 填满正式列。
- 把 CrossSourceValidation 改成 chunk-linked comparison，并消除 `10.1111` 这类 DOI 误报。
- 保持 MinerU precise live non-reuse 路径可执行，不泄露 secret。

## 3. 本轮实际修改的代码范围

- migration / schema
  - `migrations/0006_g7_structured_preprocess_contract_widening.sql`
- StructuredPreprocess contract / persistence
  - `server/domain/models/structured_preprocess.py`
  - `server/infrastructure/db/models/structured_preprocess.py`
  - `server/infrastructure/db/repositories/structured_preprocess.py`
- StructuredPreprocess authority loader / stage runtime
  - `server/stages/structured_preprocess/parse_authority.py`
  - `server/stages/structured_preprocess/numeric_utils.py`
  - `server/stages/structured_preprocess/consumer.py`
  - `server/stages/structured_preprocess/physical_splitting.py`
  - `server/stages/structured_preprocess/text_cleaning.py`
  - `server/stages/structured_preprocess/table_structuring.py`
  - `server/stages/structured_preprocess/image_understanding.py`
  - `server/stages/structured_preprocess/chunk_fusion.py`
  - `server/stages/structured_preprocess/cross_source_validation.py`
- report
  - `docs/runs/2026-04-01-architect-addition/execute-report-v4.md`

## 4. 本轮实际运行的真实命令

- `.venv\Scripts\python.exe -m compileall server paper_claim_graph logs.py validators.py`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations --apply`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 99999999-9999-9999-9999-999999999999 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- `.venv\Scripts\python.exe -c "... SELECT information_schema.columns / sample rows / data_point='10.1111' ..."`
- `.venv\Scripts\python.exe -c "... Counter(type) for content_list_v2.json ..."`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id a0a0a0a0-a0a0-a0a0-a0a0-a0a0a0a0a0a0 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id a0a0a0a0-a0a0-a0a0-a0a0-a0a0a0a0a0a0 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id a0a0a0a0-a0a0-a0a0-a0a0-a0a0a0a0a0a0`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id a0a0a0a0-a0a0-a0a0-a0a0-a0a0a0a0a0a0 --chunk-concurrency-limit-per-paper 128`
- `.venv\Scripts\python.exe -c "... ArchitectAdditionPipeline.parse_service.run(... parse_reuse_candidate=False) ..."`

## 5. 本轮验证结果

- `db-migrations --apply` 实际把 `0006` 应用到 live PostgreSQL。
- live DB introspection 实际确认以下正式列已存在：
  - `clean_texts_text_cleaning.table_slots / figure_slots`
  - `clean_tables_table_structuring.structured_data / key_datapoints / text_rendering`
  - `clean_images_image_understanding.structured_data / key_datapoints`
  - `fused_chunks_chunk_fusion.raw_text / analytical_value / content_nature / embedded_tables / embedded_figures / char_start / char_end`
  - `cross_source_flags_cross_source_validation.text_value / table_value / figure_value`
- `demo-upstream` 实际通过 PostgreSQL 跑完 authority loader + StructuredPreprocess；返回 row counts：
  - `text_blocks=125`
  - `raw_tables=2`
  - `raw_images=3`
  - `block_index=130`
  - `clean_texts=125`
  - `clean_tables=2`
  - `clean_images=3`
  - `fused_chunks=125`
  - `cross_source_flags=16`
- sample parse authority 真实计数：`title=41, paragraph=74, list=10, image=3, table=2`；证明本轮正式入口已直接消费 structured objects，而不是只消费 markdown。
- live sample rows 真实返回：
  - `clean_texts.table_slots/figure_slots` 已作为正式列落库
  - `clean_tables.structured_data/key_datapoints/text_rendering` 已作为正式列落库
  - `clean_images.structured_data/key_datapoints/text_rendering` 已作为正式列落库
  - `fused_chunks.raw_text/.../embedded_tables/embedded_figures/...` 已作为正式列落库
- `SELECT ... WHERE data_point='10.1111'` 实际返回空结果；本轮已消除 DOI 误报。
- `run-create` 与 `phase0` 实际接受高并发参数：
  - 请求并发：`paper_concurrency_limit=16`、`network_worker_limit=32`
  - 有效并发：样本只有 `1` 篇论文，所以有效 paper 并发仍为 `1`
  - `phase0` telemetry 实际记录：`paper_max=1`、`paper_avg=0.849`
- `phase1 --chunk-concurrency-limit-per-paper 128` 已实际尝试；但被现有 phase0 hard gates 阻断，错误为：`Phase1 blocked because Phase0 hard gates failed: P0-G01, P0-G04, P0-G05, P0-G06, P0-G07`。这证明高并发参数入口存在，但本轮未把 phase1 作为通过验证面。
- MinerU precise non-reuse live parse 复核仍成立：
  - `route=live_precise_upload`
  - `parse_batch_id_present=true`
  - `parse_markdown_ready=true`
  - `parse_structured_ready=true`
  - `structured_file_keys=['content_list_v2','full_markdown','layout','model_json']`
  - 未输出 secret，且未提交 `credentials.json`

## 6. 本轮 commit hash 与回退点说明

- 本报告写入时，上一轮 execute commit 为：`a17da972f616f246662b9542f7d361c8e9d3d534`
- 本轮自然边界：`0006 contract widening + structured authority loader + structured-object-first PhysicalSplitting + formal-column stage writers + chunk-linked cross-source validation + execute-report-v4`
- 最终 commit hash 见本轮提交记录；回退时回退本轮提交即可整体撤回上述收口。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 修 `root_cause_1`：StructuredPreprocess 关键 contract 字段不再只埋在 `payload`，而是正式列化。
- 修 `root_cause_2`：StructuredPreprocess ingress 已切到 parse authority loader，真实读取 `full.md + content_list_v2 + layout + *_model.json + images`。
- 修 `root_cause_3`：CrossSourceValidation 改成 chunk-linked comparison + token-aware datapoint extraction，不再把 DOI 片段当作数值冲突。
- 预期直接消除的下游症状：
  - “schema exists but contract still drifts”
  - “StructuredPreprocess still markdown-first heuristic”
  - “clean/fused/flag core fields only exist in payload JSONB”
  - “data_point='10.1111' mismatch false positive”

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `phase0-status` 仍带旧 `phase0_gate_failures=[P0-G01,P0-G04,P0-G05,P0-G06,P0-G07]`；这是旧 gate 对新 StructuredPreprocess debug projection 的保守阻断，本轮未重写 gate 规则。
- 高并发验证本轮已明确区分“请求并发”和“有效并发”，但由于样本只有 1 paper，仍不是多 paper 并发稳定性的充分证明。
- `phase1` 高并发命令已实际尝试，但受上游 phase0 hard gate 阻断，故本轮没有形成 `phase1/phase2` 成功验证证据。
- live precise parse 仍存在 `parse_task_id` 为空的 provider 返回现状；不阻断本轮主目标，但后续若 provider 返回 task id，建议补齐落库。
