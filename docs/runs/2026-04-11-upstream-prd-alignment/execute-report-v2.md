# Execute Report v2

## 1. 本轮输入需求 / PRD
- 任务：`upstream-prd-alignment`
- 读取：`.opencode/runtime/current-phase.json`
- 读取：`docs/runs/2026-04-11-upstream-prd-alignment/execute-report-v1.md`
- 读取：`docs/runs/2026-04-11-upstream-prd-alignment/audit-report-v1.md`
- 读取：`docs/runs/2026-04-11-upstream-prd-alignment/diagnosis-report-v1.md`
- 读取 PRD / control docs：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperIntake/PaperIntake-content-acquisition.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/PluginPreprocess-asset-normalization.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/PaperParse-mineru-structured-extraction.md`

## 2. 本轮重点目标与对应输入来源
- 主阻断：`ARCH-UPSTREAM-ABSTRACT-ONLY-BRANCH`
- 主计划输入：`diagnosis-report-v1.md`
- 按 diagnosis 修复顺序完成：
  1. 引入正式 parse skip/result 类型
  2. `PaperParseService.run()` 对 abstract-only / missing-pdf 返回正式 skip outcome，不再抛 `RuntimeError("parse_not_eligible")`
  3. orchestrator 仅在真实 parse bundle 存在时才进入 `StructuredPreprocess`
  4. 补齐本轮触达的 parse status contract
  5. 增加 abstract-only orchestration regression
  6. 跑 in-memory / PostgreSQL 两条真实 smoke

## 3. 本轮实际修改的代码范围
- `server/domain/enums/upstream.py`
- `server/domain/models/upstream.py`
- `server/stages/paper_parse/service.py`
- `server/orchestrator/pipeline.py`
- `tests/test_upstream_prd_alignment.py`

## 4. 本轮实际运行的真实命令
- `python -m unittest tests.test_upstream_prd_alignment`
- `python - <<'PY' ...`（in-memory smoke：abstract-only pipeline + live parse normalization）
- `python - <<'PY' ...`（PostgreSQL smoke：abstract-only pipeline against live repo tables, then cleanup）

## 5. 本轮验证结果
- `python -m unittest tests.test_upstream_prd_alignment`
  - 8/8 通过
  - 新覆盖：direct parse skip outcome、abstract-only orchestration skip、live parse manifest normalization
- in-memory smoke
  - abstract-only entry no exception
  - `parse_status=not_applicable`
  - parse rows `0`
  - parse bundle rows `0`
  - structured preprocess rows `0`
  - returned payload contains `parse_disposition=skipped` and `structured_preprocess_skipped=true`
  - live parse path still returns `parse_status=ready` and manifest `structured_files` retains `content_list_v2 / *_content_list / layout / *_model / images / full.md`
- PostgreSQL smoke
  - live DB config loaded from repo credentials
  - abstract-only `seed_upstream_authority(...)` returned normally
  - DB row shows `parse_status=not_applicable`
  - `parse_input_manifests_asset_normalization.manifest_payload.parse_eligible=false`
  - `paper_parses_mineru_structured_extraction` rows `0`
  - `parse_bundles_mineru_structured_extraction` rows `0`
  - all structured preprocess tables for that `(run_id, paper_id)` remained `0`

## 6. 本轮 commit hash 与回退点说明
- 实现 commit：`8bb98160a264aa40a28378af7e91e1fce80fb72a`
- 回退点：回退到 `8bb98160a264aa40a28378af7e91e1fce80fb72a^` 可完整撤销本轮 abstract-only parse routing 修复

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：`PaperParseService.run()` 把合法的 non-parseable 状态编码成异常
  - 已改为返回 `PaperParseResult(disposition="skipped")`
  - 预期消除：abstract-only / missing-pdf 正常分支再因 `parse_not_eligible` 崩溃
- 根因 2：orchestrator 把 parse bundle 当成每篇 paper 的强制产物
  - 已改为显式基于 formal parse outcome 分流
  - 预期消除：abstract-only paper 被错误送入 `StructuredPreprocess`
- 根因 3：parse status contract 在修复分支上漂移
  - 已把 `degraded / failed / skipped_missing_token` 纳入 enum，并在 repaired branches 使用 enum value 回写
  - 预期消除：本轮修复路径继续依赖裸字符串造成的状态漂移

## 8. 本轮仍未解决的问题、风险或主动承认的缺口
- `MineruClientRouter.plan()` 返回 `unavailable` 时，当前 `PaperParseService` 仍沿用异常退出；本轮未把“eligible 但缺 live config”统一收敛为 `skipped_missing_token` 正式分支。
- `.cache/paper_claim_graph/embeddings/*.json` 仍是工作区外部脏文件，本轮未纳入提交。运行态文件 `.opencode/runtime/current-phase.json` 将单独更新到本轮报告路径与最新 commit hash。 
