# execute-report-v1

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/static-file-tree.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
- diagnosis: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v1.md`
- old reference:
  - `old/Server/Medical/backtend/backend/application/services/retrieval_service.py`
  - `old/Server/Medical/backtend/backend/application/services/content_service.py`
  - `old/Server/Medical/backtend/backend/application/services/parsing_service.py`
  - `old/Server/Medical/backtend/backend/infrastructure/clients/mineru_client.py`

## 2. 本轮重点目标与输入来源

- 按 diagnosis `fix_order.step_1~3` 先落 `server/` 骨架，停止继续把新上游逻辑塞进 `paper_claim_graph/cli.py`
- 按 diagnosis `action_2` 先落 `papers_paper_retrieval` 到 `parse_bundles_mineru_structured_extraction` 八张正式表的 schema 与模型口径
- 按 diagnosis `action_3` 吸收 old Server 的 retrieval/content/parse/mineru 职责，先做一条最小可运行上游链：`query -> PaperIntake -> PluginPreprocess -> PaperParse -> StructuredPreprocess consumer preview`

## 3. 本轮实际修改的代码范围

- 新增 `server/` 主实现根：`api/`, `orchestrator/`, `stages/`, `domain/`, `infrastructure/`, `workers/`, `core/`
- 新增上游 domain enums/models/contracts：
  - `server/domain/enums/upstream.py`
  - `server/domain/models/upstream.py`
  - `server/domain/contracts/upstream_repository.py`
- 新增 DB-first authority 定义：
  - `server/infrastructure/db/models/upstream_authority.py`
  - `server/infrastructure/db/repositories/upstream_authority.py`
  - `server/infrastructure/db/migrations/versions/0004_g5_architect_addition_upstream.sql`
  - `migrations/0004_g5_architect_addition_upstream.sql`
- 新增 old Server 职责吸收后的新主路径：
  - `server/infrastructure/clients/local_retrieval.py`
  - `server/infrastructure/clients/mineru_client.py`
  - `server/infrastructure/storage/paper_assets.py`
  - `server/stages/paper_intake/service.py`
  - `server/stages/plugin_preprocess/service.py`
  - `server/stages/paper_parse/service.py`
  - `server/stages/structured_preprocess/consumer.py`
  - `server/orchestrator/pipeline.py`
  - `server/orchestrator/entrypoint.py`

## 4. 本轮实际运行的真实命令

- `Get-Item ".venv\Scripts\python.exe"`
- `.venv\Scripts\python.exe -m compileall server paper_claim_graph logs.py validators.py`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint skeleton-status`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint schema-plan`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 11111111-1111-1111-1111-111111111111 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`

## 5. 本轮验证结果

- `compileall` 成功，`server/` 新骨架与现有仓库代码可同时编译加载
- `skeleton-status` 输出了 `api/orchestrator/stages/domain/infrastructure/workers/core` 七个根模块，证明新文件树可 import
- `schema-plan` 输出 8 张上游正式表，名称与 PRD / diagnosis 指定对象一致
- `db-migrations` 真实列出新增根 migration：`0004_g5_architect_addition_upstream.sql`
- `demo-upstream` 真实跑通一条最小上游链：
  - query 命中 `paper_id=43f27450-d478-44c8-a971-ab65e99e00b4`
  - 8 张 authority 表在内存仓储中各生成 1 行对象
  - `parse/mineru` bundle 被索引到 `paper_parses_mineru_structured_extraction` 和 `parse_bundles_mineru_structured_extraction`
  - `StructuredPreprocess` consumer preview 验证 `full.md / content_list_v2.json / layout.json` 都可见，`ready_for_structured_preprocess=true`

## 6. 本轮 commit hash 与回退点说明

- 本轮自然边界：`server/` 骨架 + 上游 8 表 schema + retrieval/content/parse/mineru 最小主链 + execute-report
- 实现提交：`4bdf509` `add server upstream authority scaffold`
- 回退点：回退到 `4bdf509^` 可整体撤回本轮上游骨架 / schema / 最小主链

## 7. 本轮修掉的根因与预期消除的下游症状

- 修 root_cause_3：新增 `server/` 主实现根和阶段目录，后续上游迁移不必继续扩张 `paper_claim_graph/cli.py`
- 修 root_cause_4 的上游部分：把 `papers_paper_retrieval` 到 `parse_bundles_mineru_structured_extraction` 的对象名、表名、模型口径先冻结下来
- 修 root_cause_1 的最小入口缺口：新增 `PaperIntake -> PluginPreprocess -> PaperParse` 主路径并能跑到 `StructuredPreprocess` 入口预览
- 预期会消除的下游症状：
  - “没有 PaperIntake / PluginPreprocess / PaperParse 正式 stage”
  - “缺上游正式表，只能从静态目录扫描起跑”
  - “parse authority 没有正式对象索引，只能直接读旧 manifest”

## 8. 仍未解决的问题 / 风险 / 缺口

- 这轮只完成了上游骨架与最小主链；`StructuredPreprocess` 还没有真正替换旧 `discover_papers -> phase0` 主入口
- 新 repository 目前是内存实现；真实 PostgreSQL 写入和旧 `meta.runs` / `meta.papers` 体系的整合还没做
- 新 migration 已落盘，但本轮没有对 live PostgreSQL 执行 apply；当前验证停留在 migration 计划可发现、schema 文件可加载
- demo-upstream 复用了现有 `paper-assets` 本地资产与 MinerU bundle，没有走真实 PubMed / PMC / live MinerU 网络调用
- claim / relation / report 后段还没迁到 `server/stages/final_claim_extract|claim_relation_build|report_assemble`
