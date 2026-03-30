# Execute Report v6 — G2 runner-and-resume-cutover committed boundary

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
- execute group: `G2 runner-and-resume-cutover`
- commit boundary: `25c90fb70897d31cbd75cfe72b60e918bb1a4898`
- commit message: `feat: add run control surface for DB-progress cutover`

## 2. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 加入 G2 run-control CLI 与 authority-mode truth boundary |
| AGENTS.md 更新 | P0 | 未修改 | workflow 纪律未变化 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 加入 G2 fallback truth boundary 与命令 |
| docs/* 更新 | P0 | 完成 | contracts/validation/index/module-dependencies/domain-models/workflows 已同步 G2 真值 |
| Schema 更新 | P1 | 完成 | 新增 `run-control-status`、`run-resume-plan` 并扩展 `run-manifest` |
| 代码修改 | P1 | 完成 | 新增 run-control module、CLI commands、manifest authority metadata、meta repo SQL |

## 3. Schema 更新

- `run-control-status`
- `run-resume-plan`
- `run-manifest`（新增 `run_control` 结构）

## 4. 实际修改文件 / 函数

### 新增

- `paper_claim_graph/db/run_control.py`
- `schemas/run-control-status.schema.json`
- `schemas/run-resume-plan.schema.json`

### 修改

- `paper_claim_graph/cli.py`
- `paper_claim_graph/db/__init__.py`
- `paper_claim_graph/db/meta_repo.py`
- `paper_claim_graph/run_manifest.py`
- `schemas/run-manifest.schema.json`
- `README.md`
- `ENVIRONMENT.md`
- `docs/contracts.md`
- `docs/validation.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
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
.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 00000000-0000-0000-0000-0000000000a2 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli run-status --run-id 00000000-0000-0000-0000-0000000000a2
.venv\Scripts\python.exe -m paper_claim_graph.cli run-resume-plan --run-id 00000000-0000-0000-0000-0000000000a2
```

结果：全部通过。

## 6. 对齐 PRD 与最优实现自审

- 对齐 PRD：G2 已新增 DB-oriented run/control/orchestration surface，CLI 能创建 run control、查询 authority mode、给出下一阶段 resume command。
- 对齐 storage PRD：当 `DATABASE_URL` 不可用时，系统不会伪造 live DB progress authority，而是明确回退到 `legacy_manifest`。
- 当前阶段最优实现：在 live DB 尚未配置的前提下，已把 runner/control 的 authority distinction、meta-table SQL、manifest metadata、schema contracts 与 CLI 真正落地；没有偷跑到 G3 业务 phase migration。
- 诚实边界：当前仍未证明 `meta.runs` / `meta.run_papers` live 可写，也未证明 phase runtime 已改为 DB-first business writes。

## 7. 日志接入

- 未新增独立 log sink。
- G2 的 operator-visible diagnostics 通过 CLI JSON surface 暴露：`authority_mode`、`authority_source`、`authority_reason`、`resume_command`、`db_runtime.*`。
- 这些字段用于后续 execute/test 判断 runner control 是否已真正切入 DB progress authority。

## 8. Schema 校验接入

- `run-create` / `run-status` -> `run-control-status`
- `run-resume-plan` -> `run-resume-plan`
- manifest persistence -> `run-manifest`

## 9. 高频全仓 commit 摘要

- commit hash: `25c90fb70897d31cbd75cfe72b60e918bb1a4898`
- commit message: `feat: add run control surface for DB-progress cutover`
- rollback point: `25c90fb70897d31cbd75cfe72b60e918bb1a4898`
- status: `committed`

## 10. 未完成项

1. 当前环境仍未配置 `DATABASE_URL`，所以 live DB progress authority 只能留作 future proof，不能宣称 cutover 完成。
2. phase0/1/2/3 业务写路径仍未迁移到 DB。
3. 需要 fresh execute audit 校验当前 commit boundary 是否足以把 G2 视为 execute-complete inside scope。
