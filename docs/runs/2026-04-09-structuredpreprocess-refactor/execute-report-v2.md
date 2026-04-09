# execute-report-v2

## 1. 本轮输入需求 / PRD
- runtime: `.opencode/runtime/current-phase.json`
- PRD / control docs:
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-physical-splitting.md`
- audit input: `docs/runs/2026-04-09-structuredpreprocess-refactor/audit-report-v1.md`
- diagnosis input: `docs/runs/2026-04-09-structuredpreprocess-refactor/diagnosis-report-v1.md`

## 2. 本轮重点目标与对应输入来源
- 按 diagnosis v1 的 `fix_order` 收口四个阻断项：
  - DB-only formal transfer
  - canonical-only core contract
  - truthful phase0 authority reporting
  - PhysicalSplitting-only parse direct-read
- 本轮是 execute 收尾：核对最终 diff、清理不应提交的 run 噪音、完成自然边界 commit、补 v2 execute report。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
- `server/domain/contracts/structured_preprocess_repository.py`
- `server/domain/models/structured_preprocess.py`
- `server/infrastructure/db/models/structured_preprocess.py`
- `server/infrastructure/db/repositories/structured_preprocess.py`
- `server/stages/structured_preprocess/{parse_authority,physical_splitting,text_cleaning,table_structuring,image_understanding,chunk_fusion,cross_source_validation,consumer}.py`
- `migrations/0007_g8_structured_preprocess_contract_cutover.sql`
- `migrations/0008_g9_structured_preprocess_aux_contract_cutover.sql`

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git diff --stat`
- `git restore -- runs/142f6054-e8ac-478f-8102-25afff8c4d75/...`
- `python -m compileall server/domain/models/structured_preprocess.py server/domain/contracts/structured_preprocess_repository.py server/infrastructure/db/models/structured_preprocess.py server/infrastructure/db/repositories/structured_preprocess.py server/stages/structured_preprocess paper_claim_graph/cli.py`
- `python -m paper_claim_graph.cli phase0-status --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- 本轮之前已真实跑通并复用结论的验证：
  - `python -m paper_claim_graph.cli db-migrations --apply`
  - `python -m paper_claim_graph.cli db-foundation-status`
  - direct DB schema inspections / row-count inspections
  - single-paper Postgres-backed integration (`paper_id=43f27450-d478-44c8-a971-ab65e99e00b4`)

## 5. 本轮验证结果
- `compileall` 通过。
- 当前 `phase0-status` 结果为：
  - run 级 `authority_mode=mixed_phase0_authority`
  - `formal_db_paper_count=1`
  - `snapshot_paper_count=10`
  - 目标 paper `43f27450-d478-44c8-a971-ab65e99e00b4` 为 `structured_preprocess_db_authority`
  - 该 paper 九张 structured preprocess 表均为真实 formal rows：text 125 / table 2 / image 3 / block_index 130 / clean_text 125 / clean_table 2 / clean_image 3 / fused_chunks 21 / cross_source_flags 15
- 与 audit v1 对照：CLI 已不再把整次 run 的 snapshot-only 状态误报成 DB authority，而是把单 paper formal rows 与 snapshot debug projection 分开。
- diagnosis v1 的架构目标保持成立：
  - formal transfer 以 DB rows 为准
  - core API 只保留 canonical 主名
  - parse artifact direct-read 收口到 `PhysicalSplitting`

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`092eb93` — `fix: complete structured preprocess canonical DB cutover`
- 回退边界：`git checkout 092eb93 -- <structured preprocess files>` 可回退本轮实现面改动。

## 7. 本轮修复的根因、预期消除的下游症状
- 根因 1：live schema / repository / formal contract cutover 只做了一半。
  - 修复：补 `0007/0008` cutover migration，并让 repository/spec 对齐 canonical schema。
  - 预期消除：`fused_chunks` / `cross_source_flags` live insert 失败、formal row 一直为 0。
- 根因 2：CLI 把 snapshot debug 副本偷换成 formal authority。
  - 修复：按 paper 检查九张 formal 表覆盖率，单独暴露 snapshot 状态。
  - 预期消除：snapshot-only 被错误宣称为 DB authority。
- 根因 3：core contract 仍暴露旧 `text_blocks/raw_tables/raw_images` 主名。
  - 修复：domain / repository / phase0 projection 全部切到 canonical names。
  - 预期消除：双语义源、旧 shim 继续被主链路消费。
- 根因 4：parse 文件读取仍在 consumer 边界外泄。
  - 修复：consumer 只传 parse root，直接读取收口到 `PhysicalSplitting`。
  - 预期消除：非 PhysicalSplitting parse bypass。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口
- 当前 run 的 10 篇 paper 里只有目标 paper 已验证 formal DB rows；所以 run 级状态现在真实显示为 `mixed_phase0_authority`，不是全 run authority。
- `artifact_path_mismatch_papers` 仍存在，因为历史 manifest 里还保留旧 phase0 debug 文件名；这次没有把整批 run debug 投影重写进版本库。
- 本轮明确**不提交**下列 run 文件：
  - `runs/142f6054-e8ac-478f-8102-25afff8c4d75/logs/...`
  - `runs/142f6054-e8ac-478f-8102-25afff8c4d75/{manifest.json,paper-manifest.json,run_manifest.json}`
  - 原因：它们是本轮验证产生的 debug / manifest 噪音，不是 PRD 要求的正式实现产物；提交它们会把与代码无关的历史 run 差异混入本任务范围。
