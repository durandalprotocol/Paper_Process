# Domain Models

## Current vs target artifact models

| Artifact | Produced by | Purpose | Required characteristics |
|---|---|---|---|
| `meta.runs` / `meta.papers` / `meta.run_papers` | target DB foundation | Runtime authority and resume state | PostgreSQL-only business authority, deterministic IDs, status-driven resume |
| `phase0.*` | target DB phase0 | 0A/0B/0C/0D/0E structured outputs | `text_blocks`, `raw_tables`, `raw_images`, `block_index`, `clean_texts`, `clean_images`, `clean_tables`, `fused_chunks` |
| `phase1.raw_claims` ... `phase1.final_entities` | target DB phase1 | 1A/1B/1C/1D staged claim pipeline | raw -> clustered -> merged -> reviewed -> final result chain |
| `vectors.*` | target pgvector layer | ANN substrate for Phase1B/1D | persistent embeddings and DB-backed recall |
| `phase2.cross_paper_relations` / `phase2.confidence_scores` | target DB phase2 | final-claim graph reasoning | relation typing, contradiction detection, confidence propagation |
| `phase3.claim_clusters` / `phase3.comparison_matrix` / `phase3.review_report` / `phase3.final_output` | target DB phase3 | final result surfaces | quality-v3-facing final outputs |
| `runs/<run_id>/*` | snapshot/debug projection | DB-projected readable artifacts | snapshot-only after migration; not business authority |

Current repo note: the live codebase still emits older file-first artifacts such as `manifest.json`, `prepared.md`, `extraction.json`, and phase2/phase3 JSON files. Those remain legacy implementation evidence, not the new target authority contract. G1 adds DB-facing model scaffolding (`meta.runs`, `meta.run_papers`, `meta.run_snapshots`, repository surfaces, snapshot helpers), and G2 adds run-control metadata plus CLI status/resume planning so authority mode can be reported truthfully before full live cutover.

## Target DB-first model notes

The new authority contract requires DB-backed stage outputs first and JSON snapshots second. Until migration lands, legacy file artifacts may still exist, but they must not be described as the target end-state.

- Phase0 must preserve source structure, ordering, bindings, and fused chunk provenance.
- Phase1 must preserve claim/evidence/entity lineage through 1A/1B/1C/1D to final outputs.
- Phase2 must preserve cross-paper relation provenance and confidence reasoning over final claims.
- Phase3 must preserve auditable final result surfaces including `review_report` and `final_output`.
- `meta.run_snapshots` + `paper_claim_graph.db.snapshot` define the future snapshot inversion boundary: write DB first, then project readable JSON.

## Truthfulness boundary

- Do not claim that PostgreSQL, pgvector, Phase1A~1D, `final_claims`, `review_report`, or `final_output` already exist unless backed by implemented runtime evidence.
- Do not treat legacy `prepared.md` / `extraction.json` as the final authority contract for the new workflow.
- Do not treat `db_progress` as active unless `meta.runs` / `meta.run_papers` are actually readable; otherwise status/resume must stay in `legacy_manifest` mode.
