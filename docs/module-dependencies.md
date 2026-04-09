# Module Dependencies

## Dependency map

| Layer | Main files | Responsibility |
|---|---|---|
| Authority | `human_input_doc/20260328-quality_/architecturePRD-v2.md`, `human_input_doc/20260328-quality_/20260328-quality-v3.md`, `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`, current locked card | Binding architecture/quality/storage rules and execute scope |
| Docs / workflow | `README.md`, `ENVIRONMENT.md`, `AGENTS.md`, `docs/*`, `docs/cards/*` | Human-readable contracts and process discipline |
| Schema / validation | `schemas/*.json`, `validators.py` | Artifact contracts, schema enumeration, file validation |
| Runtime infra (current + G1/G2 scaffold) | `paper_claim_graph/config.py`, `paper_claim_graph/run_manifest.py`, `paper_claim_graph/db/*`, `logs.py` | Current legacy file-first config/manifest persistence plus G1 DB foundation safety layer and G2 run-control authority-mode sync / status / resume planning |
| CLI (current + G1/G2 scaffold) | `paper_claim_graph/cli.py` | Existing entrypoints plus `db-check-config`, `db-migrations`, `db-foundation-status`, `run-create`, `run-status`, `run-resume-plan` |
| Phase0 (target) | future DB-first phase0 substrate + current `phase0/*` code | Target 0A/0B/0C/0D/0E decomposition; current implementation not yet migrated |
| Phase1 (target) | future `phase1a/*`, `phase1b/*`, `phase1c/*`, `phase1d/*` plus current `phase1/*` | Target staged raw/supplement/merged/review/final outputs; current single-bundle implementation remains legacy |
| Phase2 (target) | future final-claim graph layer + current `phase2/*` | Target cross-paper reasoning over final claims, not old extraction authority |
| Phase3 (target) | future final-output layer + current `phase3/*` | Target `comparison_matrix`, `controversy_report`, `review_report`, `final_output`; current implementation is incomplete for target PRD |
| DB / vectors (G1 foundation) | `migrations/*`, `paper_claim_graph/db/*` | Migration scaffold, PostgreSQL config/connection safety, repository surface registry, snapshot inversion helpers; pgvector/runtime cutover still future work |
| Provider routing | `providers/llm_router.py`, `providers/ocr_router.py`, `providers/openai_compatible.py`, `providers/gemini_native.py` | L1/L2/OCR routing, explicit timeout wiring, sanitized live/degraded route summaries |

## Target data flow

```text
paper-assets/*
  -> PostgreSQL meta / phase0 / phase1 / vectors / phase2 / phase3
  -> DB-projected runs/* snapshots
  -> Phase0 0A/0B/0C/0D/0E outputs
  -> Phase1A/1B/1C/1D outputs
  -> Phase2 final-claim graph / cross-paper relations / confidence
  -> Phase3 comparison_matrix / controversy_report / review_report / final_output
```

## Key dependency rules

1. Downstream phases must consume upstream validated artifacts, not re-read authority docs as runtime inputs.
2. PostgreSQL is the target runtime source of truth; `runs/` JSON is snapshot-only after cutover.
3. Current repo runtime still follows the old file-first path and must not be mistaken for the new authority stack, even though G1 DB substrate files and G2 run-control scaffolding now exist.
4. Target downstream phases must consume DB-backed phase outputs, not `prepared.md` / `extraction.json` as long-term authority.
5. Provider routing must stay L1/L2/OCR/EMBEDDING-aware and must not invent unsupported compatibility semantics.
6. Manifest and logs must preserve timeout, retry, concurrency, invalid-run, provider-summary evidence, and run-control authority-mode evidence during migration.
