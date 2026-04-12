# Paper Process

## Formal implementation root

The formal PRD-aligned implementation root is `server/`.

- Formal stage chain: `PaperIntake -> PluginPreprocess -> PaperParse -> StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`
- Formal CLI entry: `python -m server.orchestrator.entrypoint`
- Formal topic verification should run through `run-topic`

## Commands

```bash
python -m server.orchestrator.entrypoint skeleton-status
python -m server.orchestrator.entrypoint schema-plan
python -m server.orchestrator.entrypoint run-topic --run-id <run_id> --query "<topic>" --paper-limit 10
```

`run-topic` performs PubMed-backed retrieval, materializes abstract-backed parse bundles when full text is unavailable, runs the full server stage chain, writes debug snapshots under `runs/<run_id>/debug/`, and renders `runs/<run_id>/reports/final_report.txt` from `final_reports_final_report_assembly`.

## Legacy code

`paper_claim_graph/` still exists in the repository as legacy code and utilities, but it is not the formal business entry for the architect-addition server pipeline.

## Output boundaries

- Database is the formal transfer target when configured.
- `runs/` and `docs/runs/` are debug / rendered output surfaces only.
- Final report text files are projections of structured report objects, not a parallel authority surface.
