# Git Management v11 — d9 degraded-fallback cleanup pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v10.md` |
| latest execute-report exists before pass | pass | `execute-report-v9.md` |
| latest formal test artifact readable | pass | `test-report-v2.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| X | completed | narrow Phase1 degraded-fallback cleanup for `d9d50700-a37f-4efe-857a-06d0ef06ca1c`; kept scope on heuristic claim acceptance + safe entity normalization |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`

Writeback artifacts in this pass:

- `docs/cards/2026-03-28-prd-refactor/git-management-v11.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v10.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | pre-change smoke |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id d9d50700-a37f-4efe-857a-06d0ef06ca1c --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `4ca19488-e7c8-4b5a-8768-1eb6b78b231d` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 4ca19488-e7c8-4b5a-8768-1eb6b78b231d --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | degraded proof but still too noisy; used to identify remaining fallback junk |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after second filter set |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id d9d50700-a37f-4efe-857a-06d0ef06ca1c --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `1853a6a7-5adf-40b7-b3e2-414fab143222` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 1853a6a7-5adf-40b7-b3e2-414fab143222 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | degraded single-paper proof with cleaner fallback output; used as execute proof lane |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after final cleanup tweak |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id d9d50700-a37f-4efe-857a-06d0ef06ca1c --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `846b36d0-13f3-42b1-af05-4ba3227210b7` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 846b36d0-13f3-42b1-af05-4ba3227210b7 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | mixed-route sanity lane; not used as degraded proof baseline because live calls recovered |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `f167d06c-5729-4c18-aae9-71f893792ff7`; exact non-replay three-paper rerun requested by card/user |

## 4. Quality evidence summary

### 4.1 Priority target `d9d50700...`

- Baseline bad rerun: `runs/0c340d57-9026-4845-97d8-bd101d7690c5/.../phase1/extraction.json`
- Degraded single-paper proof: `runs/1853a6a7-5adf-40b7-b3e2-414fab143222/.../phase1/extraction.json`
- Exact non-replay three-paper rerun: `runs/f167d06c-5729-4c18-aae9-71f893792ff7/.../phase1/extraction.json`

Observed net effect versus bad rerun:

1. removed the accepted table-note / caption / note-spill claim;
2. removed the accepted trial-aim claim;
3. removed the accepted Schoenfeld-residual / hazard-reporting / eGDR-definition style fallback junk;
4. removed malformed numeric fragment acceptance and table-spill concatenation acceptance;
5. retained result-bearing comparative claims for recurrent stroke reduction, insulin-resistance interaction, and ticagrelor-ASA vs clopidogrel-ASA;
6. expanded entities from `4` to `11`, including `insulin resistance`, `eGDR`, `TIA`, `CYP2C19 loss-of-function`, `recurrent stroke`, and `bleeding events`.

### 4.2 Secondary papers

- `9e4e43f4...`: counts stayed stable (`claim_count=8`, `entity_count=14`) in the exact rerun; route remained degraded.
- `8600173d...`: slight shrink (`claim_count 12 -> 11`) with entity count unchanged (`3`); no new obvious regression signal beyond existing degraded-path instability.

## 5. Working-tree / abnormal conditions

1. This pass started from a clean worktree.
2. The degraded-proof lane for `d9d50700...` remained provider-failure-heavy (`successful_live_calls=0`).
3. The exact three-paper rerun stayed green at manifest level (`invalid_run=false`, `gate_failures=[]`) while preserving the d9 cleanup under the same heuristic-fallback pressure.

## 6. Rollback note

- Rollback target is the full-working-tree commit created by this pass.
- If the fallback filters are judged too suppressive on broader corpora, revert this pass and reopen execute for a wider fallback-tuning loop.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v11.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v10.md`

These supersede `git-management-v10.md` / `execute-report-v9.md` for the current execute history.
