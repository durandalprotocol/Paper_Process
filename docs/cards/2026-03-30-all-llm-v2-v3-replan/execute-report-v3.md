# Execute Report v3 — G1 db-foundation

## 0. card 校验

- card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- latest: `true`
- `PLAN_LOCKED=true`: `true`
- validation-targets: `present`
- git-management: `present`
- prd-audit-result: `present`

## 1. 当前 phase / 计划确认

- current phase: `executing`
- current option: `Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- execute group: `G1 db-foundation`
- plan intent: 建立最小 truthful DB foundation，为后续 runner/phase cutover 提供真实 substrate
- 非目标：不声称 live PostgreSQL cutover、pgvector ready、runner cutover、Phase0~3 DB-first 业务写入、final outputs 已完成

## 2. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 补入 G1 foundation scaffold truth boundary 与新增 DB CLI commands |
| AGENTS.md 更新 | P0 | 未修改 | workflow 纪律未变化；本轮无需改写 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 补入 G1 scaffold 现状与 DB CLI commands |
| docs/* 更新 | P0 | 完成 | index/module-dependencies/domain-models/contracts/validation/workflows 均同步为 G1 truth boundary |
| Schema 更新 | P1 | 完成 | 新增 `db-runtime-config` / `db-migration-plan` / `db-foundation-status` / `db-snapshot-manifest` |
| 代码修改 | P1 | 完成 | 新增 `paper_claim_graph/db/*`、migrations scaffold、CLI entrypoints、manifest snapshot helper |

## 3. Schema 更新

已新增：

- `schemas/db-runtime-config.schema.json`
- `schemas/db-migration-plan.schema.json`
- `schemas/db-foundation-status.schema.json`
- `schemas/db-snapshot-manifest.schema.json`

用途：

1. `db-check-config` 输出做脱敏结构校验。
2. `db-migrations` migration plan 做结构校验。
3. `db-foundation-status` 对 repository surfaces / snapshot inversion status 做结构校验。
4. `paper_claim_graph.db.snapshot` helper 对 DB projection 与 legacy bridge payload 做结构校验。

## 4. 实际修改文件 / 函数

### 新增

- `migrations/README.md`
- `migrations/0001_g1_db_foundation.sql`
- `paper_claim_graph/db/__init__.py`
- `paper_claim_graph/db/base.py`
- `paper_claim_graph/db/connection.py`
- `paper_claim_graph/db/meta_repo.py`
- `paper_claim_graph/db/phase0_repo.py`
- `paper_claim_graph/db/phase1_repo.py`
- `paper_claim_graph/db/vector_repo.py`
- `paper_claim_graph/db/phase2_repo.py`
- `paper_claim_graph/db/phase3_repo.py`
- `paper_claim_graph/db/snapshot.py`
- `paper_claim_graph/db/migrations.py`
- `schemas/db-runtime-config.schema.json`
- `schemas/db-migration-plan.schema.json`
- `schemas/db-foundation-status.schema.json`
- `schemas/db-snapshot-manifest.schema.json`

### 修改

- `paper_claim_graph/cli.py`: 新增 `db-check-config` / `db-migrations` / `db-foundation-status`
- `paper_claim_graph/run_manifest.py`: 新增 legacy-vs-target snapshot role helper
- `README.md` / `ENVIRONMENT.md` / `docs/*`
- `artifacts/validation-targets.json`
- `git-management-v1.md`

## 5. 当前阶段最优实现与最小相关回归

已执行真实命令：

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
.venv\Scripts\python.exe -m paper_claim_graph.cli db-check-config
.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations
.venv\Scripts\python.exe -m paper_claim_graph.cli db-foundation-status
.venv\Scripts\python.exe -c "import json; from paper_claim_graph.db.snapshot import build_run_snapshot_projection, build_legacy_manifest_snapshot_metadata; payload={'run_id':'00000000-0000-0000-0000-000000000001','status':'created'}; print(json.dumps({'db_projection': build_run_snapshot_projection(payload, {'phase0': {'status': 'pending', 'artifact_paths': []}}), 'legacy_bridge': build_legacy_manifest_snapshot_metadata({'run_id': 'legacy-demo', 'workspace_root': 'runs/legacy-demo', 'updated_at': '2026-03-30T00:00:00Z', 'run_phases': {'phase0': {'status': 'completed', 'artifact_paths': ['runs/legacy-demo/papers/demo/phase0/text.json']}}})}, ensure_ascii=False, indent=2))"
```

结果：全部通过。

## 6. 对齐 PRD 与最优实现自审

- 对齐 PRD：G1 已把 DB foundation 变成真实仓库资产，并且把 placeholder execute commands 替换为真实非交互命令。
- 最优实现：当前仅建立 foundation substrate，不偷跑 runner cutover、pgvector、phase business writes。
- 诚实边界：当前仍未证明 live PostgreSQL/pgvector/runtime authority cutover。

## 7. 日志接入

- 本轮未新增 `logs.py` 文件写入触点。
- G1 的 operator-visible 诊断面采用 CLI JSON stdout：`db-check-config`、`db-migrations`、`db-foundation-status`。
- 关键字段：脱敏后的 DB config、migration list、repository surfaces、snapshot inversion policy。
- 预期输出：结构化 JSON，可被人工审阅或后续工具消费，且不泄露 secret-bearing connection values。

## 8. Schema 校验接入

- `db-check-config` -> `validate_input(..., 'db-runtime-config', strict=True)`
- `db-migrations` -> `validate_input(..., 'db-migration-plan', strict=True)`
- `db-foundation-status` -> `validate_input(..., 'db-foundation-status', strict=True)`
- `build_run_snapshot_projection` / `build_legacy_manifest_snapshot_metadata` -> `validate_input(..., 'db-snapshot-manifest', strict=True)`

## 9. 高频全仓 commit 摘要

- commit status: `pending final git-boundary decision`
- blocker check: 当前工作区包含同一 2026-03-30 workflow 的 formal artifact 脏改动；若形成 truthful full-tree boundary，则允许创建 G1 commit，否则需在最终报告中如实说明不提交原因。

## 10. 未完成项

1. 真实 PostgreSQL apply/connect 仍未验证，因为当前环境未配置 `DATABASE_URL`。
2. pgvector / ANN / vector queries 尚未实现。
3. runner/resume 仍未切到 DB progress authority。
4. Phase0~3 业务表与写入路径仍待后续分组实现。
5. fresh execute audit 结果待回写 `artifacts/prd-audit-result.json`。
