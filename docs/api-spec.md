# CLI / File API Specification

## Interface position

The repository exposes a **CLI + file contract** pipeline. There is no product HTTP surface for this workflow.

## CLI commands

| Command | Required inputs | Canonical outputs | Notes |
|---|---|---|---|
| `provider-summary` | none | stdout JSON summary | sanitized L1/L2/OCR readiness only |
| `phase0` | `--input-root`, optional paper selection, `--paper-concurrency-limit`, `--l1-timeout-sec`, `--visual-timeout-sec`, `--network-worker-limit` | `phase0/text.json`, `phase0/visuals.json`, `phase0/prepared.md` | all live calls must use explicit timeout |
| `phase1` | `--run-id`, `--phase1-timeout-sec` | `phase1/extraction.json` | full-paper L2 extraction bundle |
| `phase2` | `--run-id`, `--relation-timeout-sec`, `--feedback-timeout-sec` | `phase2/graph.json`, `phase2/relations.json`, `phase2/confidence.json` | L2-only reasoning; invalid-run on gate failure |
| `phase3` | `--run-id`, `--report-timeout-sec` | `phase3/clusters.json`, `phase3/matrix.json`, `phase3/controversy-report.json` | L2-only controversy/report generation |
| `run-all` | union of phase args | all canonical artifacts under one `run_id` | stops on invalid-run gate failure |

## File contract rules

1. `prepared.md` must be assembled from `text.json + visuals.json` only.
2. `extraction.json` must hold the closed-loop `claims/evidences/entities` bundle.
3. `manifest.json` must expose explicit timeout, retry, concurrency, invalid-run, and quality-gate evidence.
4. Provider summaries must be sanitized.
5. No compatibility artifact path may be treated as canonical authority.

## Timeout contract

- `phase0`: `--l1-timeout-sec`, `--visual-timeout-sec`
- `phase1`: `--phase1-timeout-sec`
- `phase2`: `--relation-timeout-sec`, `--feedback-timeout-sec`
- `phase3`: `--report-timeout-sec`
- `run-all`: all of the above

## Concurrency contract

- default paper concurrency target: `32`
- network worker limit may be explicitly raised to `128`
- manifests/logs must record the actual values used
