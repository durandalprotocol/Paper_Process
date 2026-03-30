# PRD Alignment Review v10 — G1 db-foundation self-review

## 0. Scope

- review_scope: `execute`
- execute group: `G1 db-foundation`
- card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- primary constraint: `对齐 architecturePRD-v2 + quality-v3 + StorgePRD-v1-redacted + human-acceptance-contract`

## 1. 已直接核对的 PRD / contract 条目

1. PostgreSQL 仍是目标业务 SoT，`runs/` 只能被降级为 snapshot/debug 投影。
2. G1 只允许建立 migration scaffold、DB config safety、repository substrate、snapshot inversion skeleton；不得冒充 G2 runner cutover 或 pgvector ready。
3. human acceptance contract 明确禁止：继续把 `runs/JSON` 当主权威、缺 pgvector 却声称架构完成、缺 Phase1D/final outputs 却声称 quality-v3 readiness。
4. validation-targets 要求把 G1 的真实非交互命令补回正式产物，禁止 placeholder commands。

## 2. 当前结果如何更对齐 PRD

1. 新增 `migrations/0001_g1_db_foundation.sql` 与 `paper_claim_graph.cli db-migrations`，使 DB foundation 从“只在计划里存在”变成“仓库内有真实 migration entrypoint 与 schema backbone scaffold”。
2. 新增 `paper_claim_graph/db/connection.py` 与 `db-check-config`，把 DB config 读取变成显式、可审计、脱敏的安全层，而不是散落在未来实现假设里。
3. 新增 `paper_claim_graph/db/*_repo.py` repository surfaces，把 `meta / phase0 / phase1 / vectors / phase2 / phase3` 的目标 DB substrate 正式编码成后续组可复用的 surface registry。
4. 新增 `paper_claim_graph/db/snapshot.py`、`meta.run_snapshots` 与 `build_manifest_snapshot_metadata(...)`，把 snapshot inversion 先明确为代码骨架：DB projection 才是目标，legacy manifest 只能视作 metadata bridge。
5. `README.md`、`ENVIRONMENT.md`、`docs/*`、`validation-targets.json`、`git-management-v1.md` 已同步更新为 G1 truth boundary，并补入真实命令。

## 3. 明确未声称的内容

1. 未声称 live PostgreSQL 已接管当前 runtime。
2. 未声称 pgvector 已启用或 ANN recall 已可用。
3. 未声称 runner/resume 已切到 DB progress authority。
4. 未声称 Phase0/1A/1B/1C/1D/2/3 的业务写入已切到 DB。
5. 未声称 `final_claims` / `review_report` / `final_output` 已真实实现。

## 4. 当前 PRD 对齐结论

- alignment_status: `g1_foundation_scaffold_aligned_without_false_cutover_claims`
- remaining_gap: `runner cutover, pgvector, phase tables/writes, and real DB-backed phase outputs remain future groups`
- can_advance_phase: `pending_execute_audit`
