# execute-report-v1

## 1. 本轮输入需求 / PRD
- runtime: `.opencode/runtime/current-phase.json`
- prior task reports:
  - `docs/runs/2026-04-09-phase0-legacy-cleanup/execute-report-v1.md`
  - `docs/runs/2026-04-09-phase0-legacy-cleanup/audit-report-v1.md`
  - `docs/runs/2026-04-09-structuredpreprocess-refactor/audit-report-v2.md`
- PRD / control docs:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`

## 2. 本轮重点目标与对应输入来源
- 处理 `phase0-legacy-cleanup` audit v1 的非阻断后续项 `NB-001`：`artifact_paths_match=true` 会把 exact / normalized / historical_partial 混成一个语义。
- 保持 PRD 边界：DB formal rows 仍是唯一正式 authority；snapshot / runs 文件仍只表示 debug projection；状态输出必须如实保留差异层级，不能靠宽松布尔值抹平。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
- `schemas/phase0-db-status.schema.json`
- `docs/runs/2026-04-09-phase0-status-semantics/execute-report-v1.md`
- `.opencode/runtime/current-phase.json`

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git diff -- paper_claim_graph/cli.py schemas/phase0-db-status.schema.json`
- `git log --oneline -5`
- `python -m compileall -q paper_claim_graph/cli.py`
- `python -m paper_claim_graph.cli phase0-status --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `python -c 'from paper_claim_graph.cli import _classify_phase0_artifact_alignment,_phase0_artifact_match_flag ...'`

## 5. 本轮验证结果
- `compileall` 通过。
- 真实 `phase0-status` 输出仍保持 authority truth：
  - run 级 `authority_mode=mixed_phase0_authority`
  - `formal_db_paper_count=1`
  - `snapshot_paper_count=10`
  - `43f27450-d478-44c8-a971-ab65e99e00b4` 仍是 `structured_preprocess_db_authority`
  - 其余 papers 仍是 `phase0_debug_snapshots_only`
- 同一 run 现在输出：
  - `artifact_path_mismatch_papers=[]`
  - `legacy_name_normalized_papers=[]`
  - `historical_debug_projection_partial_papers` 仍为 10 篇
  - 这 10 篇 paper 的 `artifact_path_alignment=historical_debug_projection_partial`
  - 这 10 篇 paper 的 `artifact_paths_match=null`，不再把 historical partial 冒充成 exact match
- 直接分类器验证结果：
  - `exact_match -> artifact_paths_match=true`
  - `legacy_name_normalized -> artifact_paths_match=null`
  - `historical_debug_projection_partial -> artifact_paths_match=null`
  - `mismatch -> artifact_paths_match=false`

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`8eb0058` — `fix: narrow phase0 artifact match semantics`
- 回退实现边界：`git checkout 8eb0058^ -- paper_claim_graph/cli.py schemas/phase0-db-status.schema.json`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因：旧布尔字段沿用了“可解释对齐也算 match”的宽语义，下游若只读布尔值，会把 normalized / historical partial 误读成 exact。
- 修复：
  - 把 `artifact_paths_match` 收紧为 exact-only tri-state：`true=exact_match`，`false=mismatch`，`null=non-exact but explained`。
  - 新增 schema-backed 顶层列表 `legacy_name_normalized_papers`，让 normalized case 也有直接聚合出口。
- 预期消除：只读旧布尔字段的消费者不再把 normalized / historical_partial 当成 exact artifact 对齐。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口
- 当前 run 的历史 snapshot payload 仍只记录 3 个主 debug 文件，所以 live run 仍全部落在 `historical_debug_projection_partial`，没有真实 run 级 `exact_match` 或 `legacy_name_normalized` 样本。
- 我用真实 CLI + 直接分类器 case 补了 exact / normalized / historical_partial / mismatch 证据，但没有回填历史 snapshot 数据。
- 本轮没有放宽 authority 语义，也没有把 snapshot/files 提升成 formal authority。
