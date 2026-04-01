# execute-report-v3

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
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v2.md`
- latest diagnosis: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v3.md`
- 用户约束：`credentials.json` 已完备但不得泄露/提交；必须支持 MinerU precise；验证优先高并发，并写明请求并发与有效并发。

## 2. 本轮重点目标与对应输入来源

- 按 diagnosis `step_1~4 / action_1~5` 落 `StructuredPreprocess` 9 张正式表、repository/write contract、真实 stage writer、runtime cutover。
- 直接修 `AUDIT-004`：正式入口不再停在 DB locator -> parse 文件读取 -> legacy/G3 projection，而是写入并以 `StructuredPreprocess` 正式表为 authority。
- 直接修 `AUDIT-005`：把 `PaperParseService` 的 `parse_reuse_candidate=False` 真实接到 MinerU precise `create_batch -> upload -> poll -> download -> extract -> write-back`。

## 3. 本轮实际修改的代码范围

- migration / schema
  - `migrations/0005_g6_structured_preprocess_authority.sql`
- structured preprocess domain / repository / db model
  - `server/domain/models/structured_preprocess.py`
  - `server/domain/contracts/structured_preprocess_repository.py`
  - `server/infrastructure/db/models/structured_preprocess.py`
  - `server/infrastructure/db/repositories/structured_preprocess.py`
- structured preprocess runtime
  - `server/stages/structured_preprocess/consumer.py`
  - `server/stages/structured_preprocess/physical_splitting.py`
  - `server/stages/structured_preprocess/text_cleaning.py`
  - `server/stages/structured_preprocess/table_structuring.py`
  - `server/stages/structured_preprocess/image_understanding.py`
  - `server/stages/structured_preprocess/chunk_fusion.py`
  - `server/stages/structured_preprocess/cross_source_validation.py`
- parse / storage / settings / orchestration
  - `server/core/settings.py`
  - `server/infrastructure/storage/paper_assets.py`
  - `server/infrastructure/clients/mineru_client.py`
  - `server/stages/paper_parse/service.py`
  - `server/orchestrator/pipeline.py`
  - `server/domain/contracts/upstream_repository.py`
  - `server/infrastructure/db/repositories/upstream_authority.py`
  - `server/infrastructure/db/models/upstream_authority.py`
- cli / snapshot cutover
  - `paper_claim_graph/cli.py`
  - `paper_claim_graph/db/snapshot.py`
- report
  - `docs/runs/2026-04-01-architect-addition/execute-report-v3.md`

## 4. 本轮实际运行的真实命令

- `.venv\Scripts\python.exe -m compileall server paper_claim_graph logs.py validators.py`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations --apply`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 77777777-7777-7777-7777-777777777777 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- `.venv\Scripts\python.exe -c "...MineruClientRouter.plan(... reuse_candidate=False)..."`
- `.venv\Scripts\python.exe -c "...pipe.parse_service.run(... parse_reuse_candidate=False)..."`
- `.venv\Scripts\python.exe -c "...intake + preprocess + parse_service.run(...False) + SELECT parse_status..."`
- `.venv\Scripts\python.exe -c "...SELECT information_schema.tables for 9 StructuredPreprocess tables..."`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 88888888-8888-8888-8888-888888888888 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id cccccccc-cccc-cccc-cccc-cccccccccccc --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id cccccccc-cccc-cccc-cccc-cccccccccccc`

## 5. 本轮验证结果

- `db-migrations --apply` 实际把 `0005` 应用到 live PostgreSQL。
- live DB 查询实际返回 9 张正式表全部存在：`text_blocks_physical_splitting` 到 `cross_source_flags_cross_source_validation`。
- `demo-upstream` 实际通过 PostgreSQL 跑完 upstream + parse + StructuredPreprocess，返回 `structured_preprocess_row_counts`：`133/2/3/138/133/2/3/133/63`。
- `MineruClientRouter.plan(reuse_candidate=False)` 实际返回 `route=live_precise_upload, ready=True`，不再是 `ready=false` seam。
- `PaperParseService.run(... parse_reuse_candidate=False)` 实际执行成功，返回 `parse_batch_id_present=True`、`parse_markdown_ready=True`、`parse_structured_ready=True`、`file_count=12`；未打印 secret。
- 在先创建 `run_paper_links_paper_retrieval` 行的真实链路中，`SELECT parse_status` 实际返回 `ready`，说明 non-reuse precise 路径已做 service write-back。
- `run-create` 与 `phase0` 实际接受高并发参数：请求并发 `paper=16 / network=32`；本次样本只有 1 paper，所以有效 paper 并发仍为 `1`。
- `phase0` 实际改走 `StructuredPreprocess` writer + DB authority；`phase0-status` 返回：
  - `group=G6 structured-preprocess-db-first`
  - `authority_mode=structured_preprocess_db_authority`
  - `artifact_path_mismatch_papers=[]`
  - `row_counts` 指向 9 张正式表而不是 legacy `phase0.*`

## 6. 本轮 commit hash 与回退点说明

- 本报告写入时，回退基线为上一轮 execute commit：`12ec1619a8ded3cbcd509774affe78529306a9d4`
- 本轮最终 commit hash 见本轮提交记录；回退时回退本轮提交即可同时撤回：`0005 + StructuredPreprocess formal writer/runtime cutover + MinerU precise live parse + execute-report-v3`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 修 `root_cause_1`：9 张 `StructuredPreprocess` 正式表、模型、repository、writer 全部落地；`StructuredPreprocess` 不再只是 preview/helper。
- 修 `root_cause_2`：`phase0` 的正式 authority 已切到 `StructuredPreprocess` 正式表；`phase0-status` 不再自称旧 `G3 phase0-db-first`，snapshot 也不再只指向 legacy `phase0_tables`。
- 修 `root_cause_3`：`PaperParseService` 的 `parse_reuse_candidate=False` 现已真实走 MinerU precise `create_batch/upload/poll/download/extract/write-back`。
- 预期直接消除的下游症状：
  - “9 formal tables missing”
  - “StructuredPreprocess only preview/build_phase0 adapter”
  - “non-reuse precise parse throws RuntimeError / ready=false seam”
  - “phase0-status still points only to legacy G3 projection authority”

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- 本轮高并发验证命令已经按用户要求使用 `--paper-concurrency-limit 16 --network-worker-limit 32`，但样本只有 1 篇论文，所以有效 paper 并发仍为 1；这不是多 paper 并发稳定性的充分证明。
- `phase0-status` 仍显示 `phase0_gate_failures=[P0-G01,P0-G04,P0-G05]`；这是沿用旧 phase0 质量门对新 StructuredPreprocess debug projection 的保守判定，本轮未重写这些 gate 规则。
- non-reuse precise live parse 实测拿到了 `parse_batch_id` 并完成写回，但返回中 `parse_task_id` 仍为空；这是远端返回内容现状，不是本地 service 再次阻断。
