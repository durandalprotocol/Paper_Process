# Domain Models

## Canonical artifact models

| Artifact | Produced by | Purpose | Required characteristics |
|---|---|---|---|
| `paper-manifest.json` | CLI corpus discovery | Fix run input set | real-source paper ids and source paths |
| `manifest.json` | `run_manifest.py` | Run-level source/telemetry/gate summary | timeout/retry/concurrency/invalid_run/gate_failures evidence |
| `phase0/text.json` | Phase0 text path | Canonical cleaned text authority | paragraph order, section typing, table binding, source coverage |
| `phase0/visuals.json` | Phase0 visual path | Canonical visual authority | figure/table understanding, caption binding, source image traceability |
| `phase0/prepared.md` | Pure-code assembler | Canonical Phase1 input | derived only from `text.json + visuals.json` |
| `phase1/extraction.json` | Phase1 | Canonical extraction bundle | closed-loop `claims/evidences/entities` with traceability |
| `phase2/graph.json` | Phase2 | Graph structure | paper/claim/evidence/entity relation closure |
| `phase2/relations.json` | Phase2 | Cross-paper relation reasoning | L2-only relation / contradiction / refinement evidence |
| `phase2/confidence.json` | Phase2 | Confidence propagation | confidence, retry/feedback checks, gate evidence |
| `phase3/clusters.json` | Phase3 | Multi-paper aggregation | representative, by-paper mapping, auditability |
| `phase3/matrix.json` | Phase3 | Cluster × paper stance matrix | `{stance, confidence}` cells |
| `phase3/controversy-report.json` | Phase3 | Auditable controversy summary | side A/B evidence, reasons, degraded flag if needed |

## `text.json`

`text.json` is the cleaned text authority for one paper. It should preserve:

- paper metadata
- paragraph groups in source order
- normalized section typing
- section-level and paragraph-level source references
- extracted table bindings
- source coverage / repair summary

## `visuals.json`

`visuals.json` is the visual authority for one paper. It should preserve:

- figure and table identities
- caption binding
- image/file references
- visual type / description / extracted values summary
- live/degraded route summary with explicit timeout evidence

## `prepared.md`

`prepared.md` is a pure-code assembly. It is not allowed to introduce new semantic content. Its role is to:

1. render cleaned sections in order;
2. inject bound tables and visuals in-place or at section scope;
3. keep cross-object IDs traceable;
4. remain the only canonical Phase1 text input.

## `extraction.json`

`extraction.json` must close the `claims/evidences/entities` loop.

- every claim must have supporting evidence or explicit degraded/gate semantics;
- every evidence must point to claim plus section/figure/table traceability;
- every entity must be linked back to claims/evidence context;
- route and telemetry must expose explicit timeout / retry / provider summary.
