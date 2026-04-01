# execute-report-v2

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/static-file-tree.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v1.md`
- latest diagnosis: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v2.md`
- 用户新增约束：`credentials.json` 已存在 MinerU api key；后续不同论文分析要保留 precise-mode 语义，但不能泄露 secret。

## 2. 本轮重点目标与对应输入来源

- 按 diagnosis `step_1~4 / action_1~4` 一次收口 `schema + contract + persistence + entrypoint`。
- 直接修 `AUDIT-001`：真实 apply `0004`，并让新上游链落 PostgreSQL，不再只写内存仓储。
- 直接修 `AUDIT-002`：让 `run_create / run_phase0` 从 DB-indexed parse authority 起跑，不再把 `discover_papers(input_root)` 当正式起跑点。
- 直接修 `AUDIT-003`：把 upstream model / repository contract 命名收口到正式对象主名。
- 顺手补 `PaperParse` 的 MinerU provider seam / settings presence / precise-mode 语义，但不打印 secret。

## 3. 本轮实际修改的代码范围

- `server/domain/models/upstream.py`
- `server/domain/models/__init__.py`
- `server/domain/contracts/upstream_repository.py`
- `server/stages/paper_intake/service.py`
- `server/stages/plugin_preprocess/service.py`
- `server/stages/paper_parse/service.py`
- `server/stages/structured_preprocess/consumer.py`
- `server/infrastructure/clients/local_retrieval.py`
- `server/infrastructure/clients/mineru_client.py`
- `server/infrastructure/db/repositories/upstream_authority.py`
- `server/infrastructure/db/repositories/__init__.py`
- `server/core/settings.py`
- `server/orchestrator/pipeline.py`
- `paper_claim_graph/cli.py`
- `docs/runs/2026-04-01-architect-addition/execute-report-v2.md`

## 4. 本轮实际运行的真实命令

- `.venv\Scripts\python.exe -c "...credentials/credentials.json key presence only..."`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations --apply`
- `.venv\Scripts\python.exe -m compileall server paper_claim_graph logs.py validators.py`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli db-foundation-status`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 22222222-2222-2222-2222-222222222222 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- `.venv\Scripts\python.exe -c "...read-only SQL query for meta.schema_migrations + 8 upstream tables + row counts..."`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 33333333-3333-3333-3333-333333333333 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- `git status --short`
- `grep discover_papers(_load_or_seed_db_indexed_phase0_papers / run_phase0)`

## 5. 本轮验证结果

- `db-migrations --apply` 成功把 `0004` 写入 live PostgreSQL。
- live SQL 查询结果真实返回：
  - `versions=['0001','0002','0003','0004']`
  - 8 张 upstream authority 表全部已存在于 `public`。
- `demo-upstream` 真实使用 `PostgresUpstreamAuthorityRepository`，并在 8 张 authority 表各写入 1 行；返回快照可直接看到 live DB 行内容。
- `phase0` 真实以 `run_id=33333333-3333-3333-3333-333333333333` 跑通，并产出 `runs/.../phase0/*` 结果；本轮正式入口已通过 `_load_or_seed_db_indexed_phase0_papers()` 从 DB-indexed parse authority 起跑。
- grep 结果显示 `paper_claim_graph/cli.py` 中 `discover_papers(` 只剩函数定义，`run_create` 与 `run_phase0` 已改走 `_load_or_seed_db_indexed_phase0_papers()`，正式起跑不再依赖目录扫描函数。
- grep 未再命中 `server/` 下的裸名 `PaperRecord / RunPaperLinkRecord / PaperParseRecord / upsert_paper / upsert_run_paper_link / upsert_paper_parse`。
- MinerU 设置只验证 presence：`api_key_present=true`、`mode=precise`，未输出 secret；当前 `base_url/model` 仍未配置，live precise upload seam 已显式保留但本轮未实现实际网络调用。

## 6. 本轮 commit hash 与回退点说明

- 本文件写入时尚未创建 commit；最终 commit hash 以本轮提交记录为准。
- 本轮自然边界：`live 0004 apply + formal naming contract + PostgreSQL upstream repository + DB-indexed phase0 cutover + MinerU precise-mode seam + execute-report-v2`。
- 回退方式：回退本轮提交即可整体撤回上述收口改动。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 修 `root_cause_1.layer_a`：真实 apply `0004`，8 张 upstream authority 表不再只存在于 SQL 文件里。
- 修 `root_cause_1.layer_b`：新上游链已具备 live PostgreSQL repository，不再停留在内存 demo。
- 修 `root_cause_2` 的正式入口切口：`run_create / run_phase0` 已从 DB-indexed parse authority 起跑，`discover_papers()` 不再是正式 StructuredPreprocess 启动路径。
- 修 `root_cause_3`：schema / domain model / repository contract 统一收口到 PRD 正式对象名。
- 顺手补 `supporting_constraint_1`：`PaperParse` 已显式暴露 `local_reuse vs live_precise_upload` provider seam，并提供 settings presence / precise-mode 语义。

## 8. 仍未解决的问题 / 风险 / 缺口

- `discover_papers()` 旧函数体仍保留在 `paper_claim_graph/cli.py` 供遗留代码使用，但本轮核查到正式入口已不再调用它；后续可继续删除遗留扫描逻辑。
- `StructuredPreprocess` 目前只完成 authority handoff 与 readiness preview；尚未把 `text_blocks_physical_splitting` 到 `cross_source_flags_cross_source_validation` 正式落库为 server 新 stage 自有对象层。
- MinerU precise 模式当前只做到配置语义与 provider seam；由于 `credentials.json` 仅有 `api_key`，`base_url/model` 未配置，本轮没有做真实 live upload / poll / download 调用。
