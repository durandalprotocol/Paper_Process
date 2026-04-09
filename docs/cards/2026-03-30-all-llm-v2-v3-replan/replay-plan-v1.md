# Replay Plan v1 — All-LLM v2/v3 Replan

## 0. 元信息

| 项目 | 值 |
|---|---|
| workflow | `feature_change` |
| phase | `replay_locked` |
| card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md` |
| replay role | `execute 高频回归输入` |
| formal test claim | `禁止` |
| release readiness claim | `禁止` |

## 1. replay 目标

1. 为 execute 提供 **real-source only** 的高频回归索引，而不是伪造未来 DB 结果。
2. 把新 replan 的关键 cutover 面拆成可跟踪的 replay check：docs authority reset、DB foundation/snapshot inversion、runner/resume、pgvector、Phase0、Phase1A/1B/1C/1D、Phase2、Phase3。
3. 对当前尚无真实来源支撑的目标，显式标注为 `future execute verification only`。

## 2. 高频回归路径

| replay check | 真实入口 | 当前 replay 资产 | 当前状态 | execute 期用途 | 不覆盖项 |
|---|---|---|---|---|---|
| docs-authority-reset | docs 文件面 + `.venv\\Scripts\\python.exe -m paper_claim_graph.cli provider-summary` + validators smoke | `authority-reset-surfaces.json`, `provider-surface-summary.json` | `ready_for_baseline_replay` | 先校验 docs/contract 重置没有破坏现有 CLI/validator 壳 | 不证明 docs 内容已对齐 PRD，只能做壳层连续性验证 |
| db-foundation-snapshot-inversion | repo reality (`migrations/`, `paper_claim_graph/db/`, grep) | `db-foundation-status.json` | `baseline_only_blocked_until_execute` | 作为“从无到有”的前后对照基线 | 不证明 PostgreSQL 可连通、不证明 snapshot 已从 DB 投影 |
| runner-resume-cutover | 旧 `run_manifest.py` + 历史 `manifest.json` | `historical-run-baselines.json` | `baseline_only_blocked_until_execute` | 对照 execute 后是否摆脱 file-manifest 权威 | 不证明 DB-progress resume 已实现 |
| pgvector-vector-repo | repo reality (`pgvector`, `vector_repo`, `EMBEDDING` provider summary) | `db-foundation-status.json`, `provider-surface-summary.json` | `baseline_only_blocked_until_execute` | 证明当前 embedding provider surface 存在，但 pgvector substrate 仍缺失 | 不证明 ANN recall、Top10/Top5、向量持久化 |
| phase0-db-first-decomposition | `paper-assets/*` + 历史 phase0 outputs / gate-failure runs | `current-corpus-manifest.json`, `historical-run-baselines.json` | `baseline_ready_for_migration_diff` | execute 后对照 0A/0B/0C/0D/0E 与旧 `text/visuals/prepared` 差异 | 不证明新 phase0 表、snapshot、DB SoT 已成立 |
| phase1a-1b-1c-1d | 历史 `phase1/extraction.json` 仅作旧架构诊断基线 | `historical-run-baselines.json` | `future_execute_verification_only` | execute 后对照旧单 bundle 与新 staged outputs 的结构切换 | 不证明 raw_claims / merged_claims / final_claims / review_notes 已存在 |
| phase2-final-claim-graph | 历史 `graph.json/relations.json/confidence.json` | `historical-run-baselines.json` | `baseline_only_blocked_until_execute` | execute 后验证 phase2 不再消费 `extraction.json` | 不证明 final-claim graph 已建成 |
| phase3-review-report-final-output | 历史 `clusters.json/matrix.json/controversy-report.json` | `historical-run-baselines.json` | `baseline_only_blocked_until_execute` | execute 后验证新 `review_report/final_output` 替代旧 phase3 终面 | 不证明 review_report / final_output 已真实产出 |

## 3. 覆盖边界

### 3.1 replay 覆盖

1. 真实输入 continuity：`paper-assets/*` 是否仍是最小 real-source 输入池。
2. 旧 runtime reality 基线：当前仍是 file-first manifest/runs authority。
3. provider/config/CLI smoke continuity。
4. execute 前后结构迁移的“是否切换成功”对照位。

### 3.2 replay 不覆盖

1. `quality-v3` release gate。
2. FinalClaims/Evidences/Entities 的正式质量。
3. pgvector Top10/Top5 recall 正确性。
4. cross-paper relation 误判/漏判。
5. `review_report` / `final_output` 的正式验收质量。

## 4. MCP / CLI / UI / API 判定

| 类型 | 结论 |
|---|---|
| MCP required | `false` |
| UI replay required | `false` |
| CLI replay required | `true` |
| API/config surface replay required | `true` |

当前仓库没有独立 UI 产品面；本轮 replay 以 docs / CLI / config / historical runs / corpus 为主。

## 5. 必须留给 execute/test 的内容

1. 真实 PostgreSQL schema/migrations/repositories。
2. 真实 DB-progress runner/resume。
3. 真实 pgvector/vector repo/ANN recall。
4. 真实 Phase0 DB-first 0A/0B/0C/0D/0E。
5. 真实 Phase1A/1B/1C/1D outputs。
6. 真实 Phase2 final-claim graph。
7. 真实 Phase3 `review_report/final_output`。
8. 一切 non-replay formal acceptance。

## 6. 计划结论

当前 replay 计划适合进入 **replay_locked review** 的前提是：审查者接受“当前 replay 只建立真实来源基线与 execute 对照面，而不伪造 DB/pgvector/final outputs 的 replay 数据”。
