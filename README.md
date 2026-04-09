# Paper Claim Graph

## Project position

This repository is now governed by the **DB-first all-LLM migration authority stack** defined by:

- Architecture authority: `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- Quality authority: `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- Storage authority: `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- Locked execute card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`

The active target architecture is **Option M2 — Staged hybrid migration to DB-first all-LLM architecture**.

Hard architectural rules:

1. Runtime source of truth must migrate to **PostgreSQL only**; `runs/` JSON remains snapshot-only.
2. Target phase chain is **Phase0 -> Phase1A -> Phase1B -> Phase1C -> Phase1D -> Phase2 -> Phase3**.
3. pgvector-backed ANN is required for **Phase1B** and **Phase1D**; no fake ANN substitute is acceptable.
4. Final required result surfaces are **`final_claims` / `final_evidences` / `final_entities` / `cross_paper_relations` / `comparison_matrix` / `controversy_report` / `review_report` / `final_output`**.
5. Every live call must carry an **explicit timeout**.
6. Replay is only for execute-phase fast regression; **formal test conclusions must be non-replay real-data only**.

## Current repo reality vs target authority

- The repository runtime is **mid-migration**; large parts still remain on the older file-first implementation.
- `G0` completed the docs/authority reset, `G1` adds a **truthful DB foundation scaffold**, `G2` adds a **runner/control cutover surface**, and `G3` adds a **Phase0 DB-write + snapshot-projection path for the current scope**.
- `G2` truth boundary: if `DATABASE_URL` is absent or still unreachable, status/resume must explicitly remain in `legacy_manifest` mode instead of faking live DB cutover.
- `G3` truth boundary: `phase0` can now write the current-scope Phase0 payloads into `phase0.*` tables and project `runs/<run_id>/papers/<paper_id>/phase0/*` from those rows **when DB runtime is actually available**; if DB runtime is absent or unproven, the command must stay honest about using legacy file artifacts only.
- Do **not** read the current scaffold as proof that PostgreSQL is already the global live authority or that pgvector is enabled.
- The repo now emits current-scope `review-report.json` and `final-output.json` during Phase3 aggregation, but this still does **not** prove full Phase1D cutover or quality-v3 release readiness.

## Target canonical pipeline

```text
paper-assets/<paper_id>/
  ├─ content/content.json
  ├─ parse/mineru/full.md
  ├─ parse/mineru/layout.json
  ├─ parse/mineru/images/*
  └─ parse/parse-artifact-manifest.json

          │
          ▼
Phase0
  ├─ 0A text_blocks / raw_tables / raw_images / block_index
  ├─ 0B clean_texts
  ├─ 0C clean_images
  ├─ 0D clean_tables
  └─ 0E fused_chunks

          │
          ▼
Phase1A
  └─ raw_claims

          │
          ▼
Phase1B
  └─ embeddings / clusters / recalls / coverage_gaps

          │
          ▼
Phase1C
  └─ merged_claims / evidences / entities

          │
          ▼
Phase1D
  └─ review_notes / final_claims / final_evidences / final_entities

          │
          ▼
Phase2
  └─ final-claim graph / cross-paper relations / confidence

          │
          ▼
Phase3
  └─ claim_clusters / comparison_matrix / controversy_report / review_report / final_output
```

## Authority and snapshot policy

Target rule:

- PostgreSQL is the only business authority.
- `runs/<run_id>/` is a DB-projected snapshot/debug surface only.
- The current repository has **not** completed this cutover yet.
- G1 now includes `paper_claim_graph.db.snapshot` helpers and `meta.run_snapshots` migration scaffolding so later groups can invert `runs/` into DB projections truthfully.
- G2 now includes `run-create`, `run-status`, and `run-resume-plan` so operators can see whether run control is using `db_progress` or falling back to `legacy_manifest`.

```text
PostgreSQL (target SoT)
├── meta.*
├── phase0.*
├── phase1.*
├── vectors.*
├── phase2.*
└── phase3.*

runs/<run_id>/ (snapshot only; projected from DB after cutover)
└── phase snapshots / logs / debug surfaces
```

## CLI contract

All execute/test commands must use explicit timeout parameters on live-path commands.

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
.venv\Scripts\python.exe -m paper_claim_graph.cli db-check-config
.venv\Scripts\python.exe -m paper_claim_graph.cli db-migrations
.venv\Scripts\python.exe -m paper_claim_graph.cli db-foundation-status
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id <run_id> --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli run-status --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-resume-plan --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id> --phase1-timeout-sec 120
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <run_id> --relation-timeout-sec 90 --feedback-timeout-sec 90
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <run_id> --report-timeout-sec 90
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128
```

## Provider and security rules

- Runtime configuration sources: environment variables -> repo `credentials/credentials.json` -> optional private config path.
- Only sanitized provider summaries may be written to manifests, logs, docs, or cards.
- No secrets, raw API responses, or private endpoints may be copied into repository artifacts.
- `provider-summary` is the required fast check for L1/L2-only routing visibility.

## Validation and release boundaries

- Execute may use replay for fast structural regression.
- Replay **cannot** prove quality gates, SLA gates, three-run consistency, medical hard-sample acceptance, or release readiness.
- Formal test must re-run with **non-replay real inputs** and evaluate against `20260328-quality-v3.md`.
- No release-readiness claim is allowed until real PostgreSQL, real pgvector, Phase1D outputs, `review_report`, and `final_output` exist.

## Working docs

- `AGENTS.md`: workflow, phase, replay, execute, test discipline
- `ENVIRONMENT.md`: runtime boundaries and credential policy
- `docs/index.md`: reading order and current card pointer
- Current locked card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- Validation bridge: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- Acceptance contract: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- Git execution plan: `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`
- Replay sources: `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-sources-v1.md`
