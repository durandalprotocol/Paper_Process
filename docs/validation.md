# Validation Strategy

## Validation authority

- Locked card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- Validation bridge: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- Quality authority: `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- Storage authority: `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`

## Current execute contract focus

- G0 proved docs/contracts/authority reset.
- G1 adds truthful DB foundation proof only: migrations scaffold, sanitized DB config checks, repository surfaces, and snapshot inversion helpers.
- G2 adds truthful runner/control proof: `run-create`, `run-status`, and `run-resume-plan` can now show whether progress authority is `db_progress` or `legacy_manifest` and emit a concrete next-phase resume command.
- G3 adds truthful Phase0 proof only: `phase0` can write current-scope Phase0 payloads into `phase0.*` and `phase0-status` can report whether per-paper snapshots are actually DB-projected or still legacy files.
- G2/G3 still do **not** prove global live PostgreSQL business cutover when `DATABASE_URL` is absent, and they do **not** prove pgvector, Phase1A~1D, final-claim graph, or final outputs.

## Schema validation entry points

- `validators.list_schemas()`
- `validators.validate_input()`
- `validators.validate_file()`
- CLI write paths in `paper_claim_graph/cli.py`

## Canonical schema set

The current schema registry still validates the legacy runtime surfaces that exist today. This is continuity evidence only, not proof that the target DB-first schema family already exists.

Current callable schema set includes:

- `paper-manifest`
- `run-manifest`
- `phase0-text`
- `phase0-visuals`
- `phase1-extraction`
- `phase2-graph`
- `phase2-relations`
- `phase2-confidence`
- `phase3-clusters`
- `phase3-matrix`
- `phase3-report`
- `db-runtime-config`
- `db-migration-plan`
- `db-foundation-status`
- `phase0-db-status`
- `db-snapshot-manifest`
- `run-control-status`
- `run-resume-plan`

Target validation authority will later expand to DB-first contracts; that migration has not landed in G0.

## Gate semantics

If a hard gate fails:

- legacy `manifest.json` must set `invalid_run=true`
- `blocked_after_phase` must name the stopping phase
- `gate_failures[]` must enumerate failing gates
- downstream phases must stop instead of silently degrading into success

## Execute vs replay vs formal test

1. Execute may run fast replay-backed regression using real-source corpora.
2. Replay success only proves structural/path/telemetry continuity.
3. Replay does **not** prove PostgreSQL readiness, pgvector readiness, Phase1D readiness, final-output readiness, release-gate success, SLA success, three-run consistency, or non-replay acceptance.
4. Formal test must use non-replay real runs.

## Required real commands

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

## Formal-test-only items

The following remain formal-test-only:

- release-gate verdicts from `20260328-quality-v3.md`
- three-run consistency
- medical hard-sample acceptance
- large-sample non-replay provider-ready acceptance
