# Git Management v1 — All-LLM v2/v3 Replan

## 0. 状态

| 项目 | 值 |
|------|----|
| card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md` |
| scope | `locked execute authority; G0 docs reset + G1 db-foundation committed` |
| current_commit_status | `G1 db-foundation committed with full-tree boundary on top of G0 baseline` |
| truthfulness_note | `G1 仅提交当前 2026-03-30 workflow 的 docs/schema/code/artifact 变化：migration scaffold、DB safety/config、repository surfaces、snapshot helpers 与对应 formal records；未宣称 runner cutover、pgvector ready 或 final outputs ready` |

## 1. 全仓提交规则

1. 每一组强相关改动完成后，必须先做该组最小相关真实回归，再执行一次 **覆盖当前工作区全部改动** 的全仓 commit。
2. 不允许只 `git add` 不 commit。
3. 不允许连续堆积多个大组改动后再一次性提交。
4. 若工作区存在与当前组无关的脏改动，必须先整理/回滚/补充分组后再提交，避免破坏可回退性。
5. commit message 必须反映“为什么推进 M2 cutover”，而不是只列文件名。

## 2. 提交分组策略

| 组号 | 组名 | 主要目标 | 预期触点 | 最小相关真实回归 | 预期回退点 |
|---|---|---|---|---|---|
| G0 | docs-authority-reset | 把 repo authority 从旧 file-first 重置到新 PRD stack | `README.md`、`ENVIRONMENT.md`、`docs/*`、必要 schema/docs 指针 | `.venv\\Scripts\\python.exe -m compileall paper_claim_graph logs.py validators.py`；`.venv\\Scripts\\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`；`.venv\\Scripts\\python.exe -m paper_claim_graph.cli provider-summary` | 回退到 docs reset 前的旧 authority 文档基线 |
| G1 | db-foundation | 建立 migrations、DB connection、repositories、snapshot inversion 骨架 | `migrations/*`、`paper_claim_graph/db/*`、`cli.py`、`run_manifest.py`、repo-level docs | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`；`.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`；`.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-check-config`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-foundation-status`；snapshot helper smoke command | 回退到仅 docs reset、未引入 DB substrate 的状态 |
| G2 | runner-and-resume-cutover | 让 runner/cli 改为 DB progress 驱动，并作为后续所有 phase cutover 的统一控制面 | `paper_claim_graph/cli.py`、`run_manifest.py`、新 orchestrator/runner 模块 | execute 时必须补写真实 run create/resume 命令与最小 paper run 命令 | 回退到 DB substrate 已在，但 runner 仍未切换的状态 |
| G3 | phase0-db-first | 完成 0A/0B/0C/0D/0E DB-first 化 | `paper_claim_graph/phase0/*`、`paper_claim_graph/db/phase0_repo.py`、`paper_claim_graph/db/snapshot.py`、`paper_claim_graph/cli.py`、`migrations/*` | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`；`.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`；`.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary`；`.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 00000000-0000-0000-0000-0000000000a3 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`；`.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 00000000-0000-0000-0000-0000000000a3` | 回退到 runner 已切换但 phase0 尚未 DB-first 的状态 |
| G4 | phase1a-1b | 建立 raw claims、embeddings、clusters、coverage、ANN recall | `phase1a/*`、`phase1b/*`、`vector_repo.py` | execute 时必须跑真实 1A/1B 最小 run，并验证 pgvector Top10 recall | 回退到 phase0 DB-first 已稳定，但 1A/1B 未切换的状态 |
| G5 | phase1c-1d | 形成 merged claims、review flow、final claims/evidences/entities | `phase1c/*`、`phase1d/*`、phase1 schemas/repos | execute 时必须跑真实 1C/1D 最小 run，并验证 `final_claims/review_notes` 真实产出 | 回退到 1A/1B 已稳定，但尚无 final_claims 主体的状态 |
| G6 | phase2-final-claim-graph | 切换到 final-claim graph、cross-paper relations、confidence | `paper_claim_graph/phase2/*`、phase2 repo/schema | execute 时必须跑真实 phase2 最小 run，并验证不再消费旧 `extraction.json` authority | 回退到 phase1D 已稳定，但 phase2 仍未切换的状态 |
| G7 | phase3-final-output | 补齐 comparison matrix、controversy report、review_report、final_output | `paper_claim_graph/phase3/*`、phase3 repo/schema | execute 时必须跑真实 phase3 最小 run，并验证 `review_report/final_output` 真实产出 | 回退到 phase2 已稳定，但 phase3 最终输出面未切换的状态 |
| G8 | dual-write-removal-and-hard-cutover | 移除不再成立的旧 file-first authority 路径 | 清理兼容层、docs/contracts/validators | execute 时必须做端到端真实 run，并验证文件只来自 DB snapshot | 回退到 final outputs 已有，但仍保留临时兼容层的状态 |

## 3. 提交消息模板

```text
<type>: <why this migration step is necessary for M2 cutover>

Examples:
- docs: reset repository authority to DB-first all-LLM contract
- feat: add PostgreSQL migration and repository substrate for M2 cutover
- feat: switch runner resume to DB progress authority
- feat: migrate phase1 review flow to final-claim outputs
```

约束：

1. `type` 仅使用与实际变更匹配的词，如 `docs` / `feat` / `refactor` / `fix`。
2. message 必须体现 PRD 原因，如 `DB-first`, `pgvector`, `final-claim`, `review-report`, `final-output`。
3. 不允许使用无法追踪目的的笼统消息，例如 `update files`。

## 4. 每组提交后的记录模板

每次 execute commit 后必须把以下字段补回本文件：

| 字段 | 说明 |
|---|---|
| commit_hash | 实际 commit hash |
| group_id | G0~G8 |
| pre_commit_summary | 提交前摘要 |
| commands_run | 实际真实回归命令 |
| regression_result | 通过 / 失败 / 阻断 |
| rollback_point | 若后续失败，回退到哪个 commit |
| notes | 与 PRD 对齐 / 最优实现相关说明 |

## 5. 回退策略

1. 回退优先级以组为边界，不在组内拆成不可描述的小碎片。
2. 一旦某组最小相关真实回归失败，先修复再新建 commit；不要把失败状态带入下组。
3. 若 Phase1B/1D/Phase2/Phase3 需要回退，优先回退到最近一个仍保持 DB SoT 约束且 snapshot 正确的 commit。
4. 严禁通过回退重新把 file-first authority 恢复为正式路径。

## 6. 当前结论

当前正式顺序与 `card-v3.md` / `artifacts/validation-targets.json` 一致：`G2 runner-and-resume-cutover` 是 **早期基座切换**，位于 Phase0/1A~1D/2/3 各业务 cutover 之前；其作用是先把 DB-progress authority 固化下来，再让后续 phase 在统一 runner 下逐步接管。

本 Git 管理卡已满足 draft 阶段要求；真实 commit 记录将由 execute 阶段持续回写。

## 7. G0 本轮执行记录（已提交）

| 字段 | 结果 |
|---|---|
| group_id | `G0` |
| pre_commit_summary | `repo-level docs/authority pointers reset from old 2026-03-29 card to 2026-03-30 DB-first replan` |
| commands_run | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`；`.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`；`.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary` |
| regression_result | `pass` |
| commit_hash | `e37bcc11c1371f4c13d6f2e9e69b9ba0a267b98c` |
| rollback_point | `e37bcc11c1371f4c13d6f2e9e69b9ba0a267b98c (G0 safe rollback point)` |
| notes | `Used reversible isolation via stash@{0} ("temp isolate unrelated dirty paths before G0 docs-authority-reset boundary") to remove unrelated dirty paths from the G0 tree; rewired committed storage authority to human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md so no PostgreSQL password-bearing file entered the commit.` |

## 8. G1 本轮执行记录（已提交）

| 字段 | 结果 |
|---|---|
| group_id | `G1` |
| pre_commit_summary | `add truthful DB foundation scaffold for Option M2: migration entrypoint, sanitized DB config safety layer, repository surface package, snapshot inversion helpers, schema contracts, and matching repo/card docs` |
| commands_run | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`；`.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`；`.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-check-config`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-foundation-status`；`.venv\Scripts\python.exe -c "import json; from paper_claim_graph.db.snapshot import build_run_snapshot_projection, build_legacy_manifest_snapshot_metadata; payload={'run_id':'00000000-0000-0000-0000-000000000001','status':'created'}; print(json.dumps({'db_projection': build_run_snapshot_projection(payload, {'phase0': {'status': 'pending', 'artifact_paths': []}}), 'legacy_bridge': build_legacy_manifest_snapshot_metadata({'run_id': 'legacy-demo', 'workspace_root': 'runs/legacy-demo', 'updated_at': '2026-03-30T00:00:00Z', 'run_phases': {'phase0': {'status': 'completed', 'artifact_paths': ['runs/legacy-demo/papers/demo/phase0/text.json']}}})}, ensure_ascii=False, indent=2))"` |
| regression_result | `pass` |
| commit_hash | `1fa3a76762364e1665084154caaf2b638f00a0d8` |
| rollback_point | `1fa3a76762364e1665084154caaf2b638f00a0d8 (G1 db-foundation rollback point)` |
| notes | `Commit stays inside G1: migration scaffold + DB safety/config + repository substrate + snapshot inversion skeleton + matching docs/schema/card updates. It does not prove live PostgreSQL writes, pgvector ANN, runner cutover, or final outputs.` |

## 9. G2 本轮执行记录（已提交）

| 字段 | 结果 |
|---|---|
| group_id | `G2` |
| pre_commit_summary | `add truthful runner/control cutover surfaces: run-create, run-status, run-resume-plan, manifest authority-mode metadata, and DB-progress fallback semantics without faking live DB cutover` |
| commands_run | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`；`.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`；`.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-check-config`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations`；`.venv\Scripts\python.exe -m paper_claim_graph.cli db-foundation-status`；`.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 00000000-0000-0000-0000-0000000000a2 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`；`.venv\Scripts\python.exe -m paper_claim_graph.cli run-status --run-id 00000000-0000-0000-0000-0000000000a2`；`.venv\Scripts\python.exe -m paper_claim_graph.cli run-resume-plan --run-id 00000000-0000-0000-0000-0000000000a2` |
| regression_result | `pass (truthful legacy fallback path only)` |
| commit_hash | `25c90fb70897d31cbd75cfe72b60e918bb1a4898` |
| rollback_point | `25c90fb70897d31cbd75cfe72b60e918bb1a4898 (G2 run-control rollback point)` |
| notes | `This commit adds run-create/run-status/run-resume-plan, manifest authority-mode metadata, meta-table SQL for run-control sync, and schema/doc updates. Current environment still reports DATABASE_URL configured=false, so G2 remains a truthful cutover skeleton: CLI distinguishes authority modes and produces concrete next-phase resume commands, but live DB progress authority is not yet proven.` |
