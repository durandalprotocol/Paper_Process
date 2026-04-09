# Replay Sources v1 — All-LLM v2/v3 Replan

## 0. 元信息

| 项目 | 值 |
|---|---|
| workflow | `feature_change` |
| phase | `replay_locked` |
| card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md` |
| selected_option | `Option M2 — Staged hybrid migration to DB-first all-LLM architecture` |
| source_policy | `real sources only; no fake mock` |
| replay_role | `execute 高频回归输入，不是 formal test / release 结论` |

## 1. 已读取的锁定输入

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/agent-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/prd-alignment-review-v6.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/optimality-review-v6.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/prd-audit-result.json`

## 2. 真实来源登记表

| replay 资产 | 来源类型 | 真实来源位置 | 裁剪/录制方式 | 绑定的业务对象 | 覆盖范围 | 不覆盖项 |
|---|---|---|---|---|---|---|
| `artifacts/replay/authority/authority-reset-surfaces.json` | docs | `README.md`, `ENVIRONMENT.md`, `docs/index.md`, `docs/module-dependencies.md`, `docs/domain-models.md`, `docs/contracts.md`, `docs/validation.md`, `docs/workflows.md`, `artifacts/validation-targets.json` | 不复制正文；仅登记 execute 必须重置的 authority surfaces 与当前 replay 约束 | docs authority reset / validation bridge | docs reset 前后的目标面、回归关注点、formal-test 边界 | 不证明 docs 已更新，更不证明架构已切换 |
| `artifacts/replay/corpus/current-corpus-manifest.json` | corpus | `paper-assets/*` 当前 10 篇真实论文目录 | 仅登记 paper_id、真实输入根与选作 replay 的样本论文 | Phase0 / 1A~1D / 2 / 3 的未来最小 real-source 输入池 | 当前真实 corpus 存在性、样本 paper continuity | 不证明 DB-first phase outputs 已生成 |
| `artifacts/replay/runs/historical-run-baselines.json` | runs | `runs/059605c5-e5e3-4f1b-a624-22c90d17a16b/*`, `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/*` | 只登记历史 run id、phase surfaces、gate 结果与用途；不把旧 run 冒充新架构结果 | 历史 file-first 诊断基线、phase0 gate failure 基线、旧 phase2/3 surfaces | runner/resume 旧权威现状、phase0 老产物形态、旧 phase2/3 输出形态 | 不证明新 DB-first / pgvector / final output 已存在 |
| `artifacts/replay/api/provider-surface-summary.json` | api | `.venv\\Scripts\\python.exe -m paper_claim_graph.cli provider-summary`, `paper_claim_graph/config.py` | 记录当前 provider-summary 实际输出与 config surface；不写密钥值 | provider-summary/config surfaces, CLI continuity | execute 期间 docs reset / runner cutover 前后的 provider/config smoke baseline | 不证明新 DB CLI、pgvector CLI 或 final-output CLI 已实现 |
| `artifacts/replay/db/db-foundation-status.json` | db | `migrations/**/*`、`paper_claim_graph/db/**/*`、repo grep `DATABASE_URL|pgvector|postgres|vector_repo|phase1a|phase1b|phase1c|phase1d|final_claims|review_report|final_output` | 记录当前仓库“尚未实现”的真实状态 | DB foundation / snapshot inversion / pgvector / staged outputs 的现状 | 诚实标记 execute 前 blocked surfaces | 不提供任何假 DB snapshot 或假 pgvector 数据 |
| `artifacts/replay/ui/ui-surface-status.json` | ui | 当前仓库可见入口为 CLI；未发现独立前端/UI 页面 | 记录 `mcp_required=false` 与“无独立 UI surface”事实 | replay 工具边界、UI 不覆盖项 | 防止 execute/test 错把 replay 设计成 UI 证明 | 不证明未来若出现 UI/可见行为已通过真实交互 |

## 3. 关键来源判断

1. `paper-assets/*` 是当前唯一稳定的真实输入 corpus，可作为未来 DB-first phase0/phase1/phase2/phase3 的最小 real-source replay 输入池。
2. `runs/*` 中的旧 file-first runs 只能作为**历史诊断基线**，不能冒充新 replan 的最终正确结果。
3. 当前 provider/config surfaces 是真实可执行入口，适合作为 execute 早期 smoke/replay continuity 基线。
4. 当前 repo 中不存在 `migrations/`、`paper_claim_graph/db/`、`DATABASE_URL/pgvector/vector_repo/phase1a~1d/final_output` 相关实现；这本身就是 replay 必须诚实记录的真实来源结论。

## 4. human acceptance contract 约束 replay 覆盖边界

来自 `artifacts/human-acceptance-contract.json` 的硬约束：

1. replay 不得把 `runs/JSON` 当业务 SoT。
2. replay 不得声称没有 pgvector/ANN 仍符合目标架构。
3. replay 不得声称没有 Phase1D / ReviewNotes / FinalClaims 仍具备 quality-v3 验收资格。
4. replay 不得把旧 `2026-03-29` card 的历史 scope 当作本轮 binding architecture。

## 5. 来源级结论

- 当前 replay 资产已经有真实 corpus、真实历史 run、真实 provider-summary/config、真实 repo/runtime reality 四类来源。
- 当前 replay 资产**没有**真实 PostgreSQL、真实 pgvector、真实 DB-projected snapshot、真实 FinalClaims/review_report/final_output；这些只能留给 execute/test。
