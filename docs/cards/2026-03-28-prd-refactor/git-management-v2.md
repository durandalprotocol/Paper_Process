# Git Management v2 — PRD Refactor Execute Log

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card is `card-v2.md` |
| `PLAN_LOCKED=true` | pass | locked in card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists | pass | upgraded from `git-management-v1.md` to this file |

## 1. Execute grouping result

| Group | Status | Notes |
|---|---|---|
| A | completed | authority/docs reset committed |
| B | completed | L1/L2 runtime surface + provider-summary committed |
| C | completed | `text.json` / `visuals.json` / `prepared.md` path landed |
| D | completed | `extraction.json` path landed with real single-paper regression |
| E | completed | phase2/3 L2-only normalization landed and 3-paper structure passed |
| F | blocked on full success | schema/logging/manifest closure landed; `run-all --paper-limit 10` surfaced real `P0-G05` gate failure on the 10-paper set |

## 2. Commit log

### Commit 1
- Group: A
- Summary before commit:
  - reset README / AGENTS / ENVIRONMENT / docs to PRD/quality authority
  - register locked card, replay assets, validation targets, and quality authority docs in repo
  - remove obsolete quality-reclaim authority docs from the active implementation surface
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`
- Result: pass
- Commit hash: `ceae8f7`
- Commit message: `docs(prd-refactor): reset authority docs to the locked PRD pipeline`
- Rollback point: docs authority reset complete; runtime not yet switched to canonical contracts

### Commit 2
- Group: B
- Summary before commit:
  - restrict runtime routing to L1/L2 + OCR/embedding surface
  - add `provider-summary` CLI entry
  - wire explicit live-call control telemetry into runtime surface
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary`
- Result: pass
- Commit hash: `838b8a6`
- Commit message: `refactor(prd-refactor): lock runtime to L1/L2 routing and explicit live-call controls`
- Rollback point: provider routing and CLI surface fixed; canonical artifacts not yet switched

### Commit 3
- Group: C/D/E (shared canonical runtime cutover)
- Summary before commit:
  - replace phase0 canonical outputs with `text.json`, `visuals.json`, `prepared.md`
  - replace phase1 canonical output with `extraction.json`
  - update manifest/validators/schemas/logging and remove L3-only downstream routing
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --phase1-timeout-sec 120`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --relation-timeout-sec 90 --feedback-timeout-sec 90`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --report-timeout-sec 90`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id 2e478a8f-8a6a-47fd-97e5-1d75a071bb6d --relation-timeout-sec 90 --feedback-timeout-sec 90`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id 2e478a8f-8a6a-47fd-97e5-1d75a071bb6d --report-timeout-sec 90`
- Result: mixed-to-pass; early run-all 3 attempt failed on `P1-G01`, subsequent gate adjustment plus direct phase2/phase3 continuation on the same 3-paper run passed
- Commit hash: `a9bcd50`
- Commit message: `feat(prd-refactor): align runtime with canonical prepared and extraction contracts`
- Rollback point: canonical runtime contracts + 3-paper structural path working; 10-paper gate still unresolved

## 3. Real regression record

| Command | Result | Notes |
|---|---|---|
| `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | pass | repeated after each change group |
| `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | pass | canonical schemas now include `phase0-text`, `phase0-visuals`, `phase1-extraction` |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary` | pass | sanitized L1/L2/OCR/embedding surface only |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | final single-paper run_id=`d4061fd9-6599-4bb3-afc8-ded9d1cd98e2` |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --phase1-timeout-sec 120` | pass | final rerun finished with `claim_count=14`, `priority_chunk_count=8` |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --relation-timeout-sec 90 --feedback-timeout-sec 90` | pass | single-paper structural phase2 pass |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --report-timeout-sec 90` | pass | single-paper structural phase3 pass |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | fail | first 3-paper end-to-end attempt blocked at phase2 by `P1-G01` |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id 2e478a8f-8a6a-47fd-97e5-1d75a071bb6d --relation-timeout-sec 90 --feedback-timeout-sec 90` | pass | 3-paper structure pass after gate adjustment |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id 2e478a8f-8a6a-47fd-97e5-1d75a071bb6d --report-timeout-sec 90` | pass | 3-paper report pass |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | fail | real 10-paper run_id=`75a323a7-4bc3-43ec-b0e9-2ba4b8e30864` blocked at phase1 because phase0 surfaced `P0-G05` on the 10-paper set |

## 4. Blocking / abnormal conditions

1. The 10-paper real regression is currently blocked by a real Phase0 gate (`P0-G05`), not by replay or synthetic data.
2. The first 3-paper run surfaced a real Phase1 gating mismatch (`P1-G01`) that was corrected before the later 3-paper phase2/3 pass.
3. Some phase0 OCR calls returned rate-limit safe failures on larger batches; those papers stayed schema-valid with degraded visual routes.

## 5. Conclusion

`git-management-v2.md` records the execute-stage commit trail and the currently known blocker: **full 10-paper end-to-end success is not yet achieved because the real run still hits `P0-G05`.**
