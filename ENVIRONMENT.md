# Paper Claim Graph Environment

## Runtime baseline

- Platform: Windows PowerShell / Python 3.11+
- Python entry: `.venv\Scripts\python.exe`
- Immutable real inputs: `paper-assets/`
- Runtime outputs today: `runs/` (legacy file-first runtime still present)
- Schema root: `schemas/`
- Active workflow discipline: docs-first, card-first, replay-aware execute

## Current authority stack

- Locked execute authority: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- Architecture authority: `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- Quality authority: `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- Storage authority: `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- Acceptance contract: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- Validation bridge: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`

## OpenCode SDK baseline

- Project config: `opencode.json` with `default_agent=python`
- Project-local runtime controls live under `.opencode/agents/`, `.opencode/plugins/`, `.opencode/runtime/`, `.opencode/skills/`
- External OpenCode plugins enabled:
  - `@tarquinen/opencode-dcp@latest`
  - `opencode-shell-strategy@latest`
  - `opencode-md-table-formatter@latest`
- `bun` is required when validating local plugin imports or refreshing `.opencode` dependencies
- Bootstrap baseline:

```powershell
python -m pip install -r requirements.txt
if (Get-Command bun -ErrorAction SilentlyContinue) { 'bun ready' } else { 'missing bun' }
Push-Location .opencode
bun install
Pop-Location
```

## Configuration authority

Current model groups still in use during migration:

- `L1_*`
- `L2_*`
- `OCR_*`
- `EMBEDDING_*`

Target architecture additionally requires DB-first storage semantics and `EMBEDDING_*` support for pgvector-backed ANN.

Resolution order:

1. Environment variables
2. `credentials/credentials.json`
3. Optional `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG`

Compatibility paths are not product/runtime authority. They may only exist as last-resort local config sources and may not reintroduce dual-path behavior.

## Storage/runtime truthfulness boundary

- Target SoT: PostgreSQL only.
- `runs/` JSON is target snapshot/debug output only, not business authority.
- This cutover is **not implemented yet** in the repository runtime.
- G0 resets docs/contracts/pointers.
- G1 now adds migration scaffolding, DB config safety helpers, repository surfaces, and snapshot-projection helpers.
- G2 adds non-interactive run-control CLI surfaces (`run-create`, `run-status`, `run-resume-plan`) and manifest metadata needed to distinguish `db_progress` from `legacy_manifest` truthfully.
- G3 adds current-scope Phase0 table writes (`phase0.*`) plus per-paper DB snapshot projection for `text.json` / `visuals.json` / `prepared.md` when DB runtime is actually available.
- If `DATABASE_URL` is absent or unreachable, G2 must report fallback-to-legacy explicitly; it may not pretend that live DB progress is authoritative.
- If `DATABASE_URL` is absent or Phase0 rows/snapshots are not proven, G3 must report legacy Phase0 file artifacts instead of falsely claiming DB-projected snapshots.

## Security boundaries

- Never commit secrets to the repository.
- Never write raw API keys, full private endpoints, or raw provider responses to logs, manifests, docs, cards, or run artifacts.
- All provider reporting must be sanitized down to tier, provider, model, sdk family, request mode/path, readiness, timeout/concurrency controls, and config-source summary.

## Timeout and concurrency policy

Required defaults from the locked plan:

- Paper concurrency target: `32`
- Network worker limit when needed: `128`
- Phase0 paragraph cleaning timeout: explicit CLI/runtime value
- Phase0 visual extraction timeout: explicit CLI/runtime value
- Phase1 full-paper extraction timeout: explicit CLI/runtime value
- Phase2 relation timeout: explicit CLI/runtime value
- Phase2 feedback timeout: explicit CLI/runtime value
- Phase3 report timeout: explicit CLI/runtime value

No live call path may rely on implicit SDK defaults.

## Runtime commands

```powershell
Get-Location
.venv\Scripts\python.exe --version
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
```

## Execute vs formal test boundary

- Execute: may use replay-backed fast regression on real-source corpora.
- Formal test: must use non-replay real runs and may not reuse replay success as final acceptance.
- If providers are not live-ready, runtime may only report safe failure or degraded behavior; it may not claim release-gate success.
- No execute/test/release claim may state that Phase1A~1D, `final_claims`, `review_report`, or `final_output` already exist unless real implementation evidence exists.
