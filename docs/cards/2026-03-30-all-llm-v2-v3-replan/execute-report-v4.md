# Execute Report v4 — G1 db-foundation committed boundary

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
- commit boundary: `1fa3a76762364e1665084154caaf2b638f00a0d8`
- commit message: `feat: add PostgreSQL migration and repository substrate for M2 cutover`

## 2. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 反映 G1 foundation scaffold truth boundary 与新增 DB CLI commands |
| AGENTS.md 更新 | P0 | 未修改 | workflow 纪律无需改写 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 反映 G1 scaffold 与非 cutover 边界 |
| docs/* 更新 | P0 | 完成 | index/module-dependencies/domain-models/contracts/validation/workflows 均同步到 G1 真值 |
| Schema 更新 | P1 | 完成 | 新增四个 DB foundation schemas |
| 代码修改 | P1 | 完成 | migration scaffold、db package、CLI 命令、manifest snapshot helper 已落地 |

## 3. Schema 更新

- `db-runtime-config`
- `db-migration-plan`
- `db-foundation-status`
- `db-snapshot-manifest`

对应接入点：CLI 新命令 + snapshot helper strict validation。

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

- `paper_claim_graph/cli.py`
- `paper_claim_graph/run_manifest.py`
- `README.md`
- `ENVIRONMENT.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/contracts.md`
- `docs/validation.md`
- `docs/workflows.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`

## 5. 当前阶段最优实现与最小相关回归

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

- 对齐 PRD：G1 目标的 migration scaffold、DB safety/config、repository substrate、snapshot inversion skeleton 已落地并形成真实回归 + commit。
- 最优实现：未 broaden 到 G2 runner cutover / pgvector / phase migrations。
- 诚实边界：当前仍未证明 live PostgreSQL/pgvector/runtime cutover。

## 7. 日志接入

- 未改动 `logs.py` 写入路径。
- 新增 CLI JSON 诊断面：`db-check-config`、`db-migrations`、`db-foundation-status`。
- 关键字段：脱敏 DB config、migration plan、repository surfaces、snapshot inversion policy。

## 8. Schema 校验接入

- `db-check-config` -> `db-runtime-config`
- `db-migrations` -> `db-migration-plan`
- `db-foundation-status` -> `db-foundation-status`
- snapshot helpers -> `db-snapshot-manifest`

## 9. 高频全仓 commit 摘要

- commit hash: `1fa3a76762364e1665084154caaf2b638f00a0d8`
- commit message: `feat: add PostgreSQL migration and repository substrate for M2 cutover`
- rollback point: `1fa3a76762364e1665084154caaf2b638f00a0d8`
- status: `committed`

## 10. 未完成项

1. 当前环境未配置 `DATABASE_URL`，因此 live DB connect/apply 仍未证明。
2. pgvector / ANN / vector queries 仍未实现。
3. runner/resume 仍未切到 DB progress authority。
4. Phase0~3 业务写路径和 phase tables 仍待后续组。
5. fresh post-commit execute audit 结果待回写 `artifacts/prd-audit-result.json`。
