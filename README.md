# Paper Claim Graph

## Project position

This repository implements the **PRD-aligned paper analysis pipeline** defined by:

- Product authority: `human_input_doc/architecturePRD.md`
- Quality authority: `human_input_doc/20260328-quality_/20260328-quality.md`

The active target architecture is **Option B — PRD-aligned clean-slate refactor on top of current infra**.

Hard architectural rules:

1. Only **L1** and **L2** model layers are allowed.
2. **L3 and compatibility paths are removed**; there is no compatibility layer.
3. Phase0 canonical outputs are **`text.json` + `visuals.json` -> `prepared.md`**.
4. Phase1 canonical output is **`extraction.json`**.
5. Every live call must carry an **explicit timeout**.
6. Default paper concurrency target is **32**; network worker limit may be raised to **128** when needed.
7. Replay is only for execute-phase fast regression; **formal test conclusions must be non-replay real-data only**.

## Canonical pipeline

```text
paper-assets/<paper_id>/
  ├─ content/content.json
  ├─ parse/mineru/full.md
  ├─ parse/mineru/layout.json
  ├─ parse/mineru/images/*
  └─ parse/parse-artifact-manifest.json

          │
          ▼
L0 / Phase0 (L1)
  ├─ paragraph-group cleaning
  ├─ table extraction + binding
  ├─ figure/visual extraction + caption binding
  └─ pure-code assembly => prepared.md

          │
          ▼
Phase1 (L2)
  └─ single full-paper extraction => extraction.json

          │
          ▼
Phase2 (L2)
  └─ relation resolution / graph / confidence / invalid-run gate

          │
          ▼
Phase3 (L2)
  └─ clusters / matrix / controversy report
```

## Canonical runtime outputs

Each run writes to `runs/<run_id>/` and treats that directory as the only runtime output authority.

```text
runs/<run_id>/
├── manifest.json
├── paper-manifest.json
├── papers/<paper_id>/phase0/
│   ├── text.json
│   ├── visuals.json
│   └── prepared.md
├── papers/<paper_id>/phase1/
│   └── extraction.json
├── graph/phase2/
│   ├── graph.json
│   ├── relations.json
│   └── confidence.json
├── reports/phase3/
│   ├── clusters.json
│   ├── matrix.json
│   └── controversy-report.json
└── logs/
```

## CLI contract

All execute/test commands must use explicit timeout parameters on live-path commands.

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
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
- Formal test must re-run with **non-replay real inputs** and evaluate against `20260328-quality.md`.
- Invalid runs must set `invalid_run=true`, `blocked_after_phase`, and `gate_failures[]` in `manifest.json`.

## Working docs

- `AGENTS.md`: workflow, phase, replay, execute, test discipline
- `ENVIRONMENT.md`: runtime boundaries and credential policy
- `docs/index.md`: reading order and current card pointer
- Current locked card: `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- Validation bridge: `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
