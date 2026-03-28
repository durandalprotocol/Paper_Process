# Module Dependencies

## Dependency map

| Layer | Main files | Responsibility |
|---|---|---|
| Authority | `human_input_doc/architecturePRD.md`, `human_input_doc/20260328-quality_/20260328-quality.md`, current locked card | Product/quality rules and execute scope |
| Docs / workflow | `README.md`, `ENVIRONMENT.md`, `AGENTS.md`, `docs/*`, `docs/cards/*` | Human-readable contracts and process discipline |
| Schema / validation | `schemas/*.json`, `validators.py` | Artifact contracts, schema enumeration, file validation |
| Runtime infra | `paper_claim_graph/config.py`, `paper_claim_graph/run_manifest.py`, `logs.py` | Config loading, manifest persistence, telemetry, invalid-run visibility |
| CLI | `paper_claim_graph/cli.py` | `provider-summary`, `phase0`, `phase1`, `phase2`, `phase3`, `run-all` |
| Phase0 / L1 | `phase0/clean.py`, `phase0/sectioning.py`, `phase0/tables.py`, `phase0/figures.py` | Paragraph cleaning, structure recovery, visual extraction, prepared document assembly |
| Phase1 / L2 | `phase1/extract_claims.py`, `phase1/extract_evidence.py`, `phase1/extract_entities.py`, `phase1/dedupe.py` | Full-paper extraction bundle (`claims/evidences/entities`) |
| Phase2 / L2 | `phase2/build_graph.py`, `phase2/relation_resolution.py`, `phase2/confidence.py` | Graph build, relation reasoning, confidence propagation, invalid-run gate evidence |
| Phase3 / L2 | `phase3/cluster.py`, `phase3/matrix.py`, `phase3/report.py` | Cluster aggregation, matrix rendering, controversy reporting |
| Provider routing | `providers/llm_router.py`, `providers/ocr_router.py`, `providers/openai_compatible.py`, `providers/gemini_native.py` | L1/L2/OCR routing, explicit timeout wiring, sanitized live/degraded route summaries |

## Canonical data flow

```text
paper-assets/*
  -> phase0 text.json
  -> phase0 visuals.json
  -> phase0 prepared.md
  -> phase1 extraction.json
  -> phase2 graph/relations/confidence.json
  -> phase3 clusters/matrix/controversy-report.json
```

## Key dependency rules

1. Downstream phases must consume upstream validated artifacts, not re-read authority docs as runtime inputs.
2. `prepared.md` is the only canonical Phase1 document input.
3. `extraction.json` is the only canonical Phase2/3 extraction authority.
4. Provider routing must stay L1/L2/OCR-only and must not fall back to removed L3/compatibility semantics.
5. Manifest and logs must preserve timeout, retry, concurrency, invalid-run, and provider-summary evidence.
