# Execute Report v1

## PRD / input docs read
- `.opencode/runtime/current-phase.json`
- `human_input_doc/2026-04-01-architect-addition/index.md`
- `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
- `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
- `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
- `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
- `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/index.md`
- `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/PluginPreprocess-asset-normalization.md`
- `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`
- `human_input_doc/2026-04-01-architect-addition/PaperParse/PaperParse-mineru-structured-extraction.md`

## This round's target
- Finish PaperParse PRD alignment for formal MinerU bundle authority.
- Make reuse depend on formal manifest completeness instead of directory existence.
- Persist truthful bundle metadata for `paper_parses_mineru_structured_extraction` and `parse_bundles_mineru_structured_extraction`.

## Code changed
- `server/domain/models/upstream.py`
- `server/infrastructure/clients/mineru_client.py`
- `server/infrastructure/db/models/upstream_authority.py`
- `server/infrastructure/db/repositories/upstream_authority.py`
- `server/infrastructure/storage/paper_assets.py`
- `server/stages/paper_parse/service.py`
- `tests/test_upstream_prd_alignment.py`
- `migrations/0010_g11_paper_parse_manifest_authority_alignment.sql`

## Real commands run
- `git status --short`
- `git diff -- ...`
- `git log -5 --oneline`
- `pytest tests/test_upstream_prd_alignment.py`
- `PYTHONPATH=. pytest tests/test_upstream_prd_alignment.py`
- `python -m py_compile server/domain/models/upstream.py server/infrastructure/clients/mineru_client.py server/infrastructure/db/models/upstream_authority.py server/infrastructure/db/repositories/upstream_authority.py server/infrastructure/storage/paper_assets.py server/stages/paper_parse/service.py tests/test_upstream_prd_alignment.py`
- `python - <<'PY' ... PY` ad hoc validation for:
  - preprocess rejecting markdown-only historical reuse
  - local reuse requiring matching formal manifest
  - live MinerU parse writing truthful formal manifest and DB rows

## Validation results
- `pytest tests/test_upstream_prd_alignment.py` failed at import time: `ModuleNotFoundError: No module named 'server'`.
- `PYTHONPATH=. pytest tests/test_upstream_prd_alignment.py` still failed at import time because `paper_claim_graph.providers.gemini_native` requires missing `google` package.
- `python -m py_compile ...` passed.
- Ad hoc Python validation passed and printed `paperparse validation ok`.
- Verified live parse path now rewrites the final manifest after post-write inspection, so stored `parse_structured_ready` and `manifest_complete` are truthful instead of stale false values.

## Root causes fixed
- Formal parse authority was still modeled around `workspace_ref`; replaced it with `bundle_root`, `result_zip_path`, `workspace_path`, `files`, and `structured_files` so DB rows can point to the full formal bundle.
- Local reuse previously trusted bundle presence plus file checks; now it requires manifest/file/index parity, including `result.zip`, `content_list_v2.json`, `*_content_list.json`, `layout.json`, `*_model.json`, and `images/`.
- Live parse wrote an intermediate manifest whose `parse_structured_ready` stayed false because the bundle was inspected before the manifest became self-consistent; now the service rewrites the manifest after re-inspection.
- Parse extraction now normalizes nested MinerU zip layouts into `paper-assets/{paper_id}/parse/mineru/` instead of assuming the archive root is already the authority root.

## Commit / rollback
- Implementation commit hash: `cef52bcbb453878cf2af3c4c79942d7193e79948` (`Align PaperParse formal MinerU authority manifest`).
- Rollback point before this round: `f5d261c67818155afe695d8ce1b63ee7708843d1`.

## Remaining risks / gaps
- Repo test module `tests/test_upstream_prd_alignment.py` cannot be executed through pytest in this environment until the missing `google` dependency (pulled in via orchestrator imports) is available or isolated.
- Unrelated dirty files under old `runs/` experiments and `.cache/paper_claim_graph/embeddings/` were intentionally left out of this round.
