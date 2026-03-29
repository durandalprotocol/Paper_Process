# Git Management v12 — 860 JSON-first quality cleanup pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v11.md` |
| latest execute-report exists before pass | pass | `execute-report-v10.md` |
| latest formal test artifact readable | pass | `test-report-v2.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| Y | completed | narrow Phase1 JSON-first cleanup for `8600173d-3f5a-454b-8a18-1616e2f83a74`; kept scope on degraded-claim rejection, sentence splitting, and entity normalization/coverage |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`

Writeback artifacts in this pass:

- `docs/cards/2026-03-28-prd-refactor/git-management-v12.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v11.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after first focused code patch |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `a5733b59-4166-461c-8da7-a89958672465` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id a5733b59-4166-461c-8da7-a89958672465 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | first proof lane; removed MMAS/follow-up boilerplate but exposed extra fragment garbage |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after sentence-split / heading rejection update |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `2a1265a3-ff78-4781-aa0e-2ff7f1da2f72` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 2a1265a3-ff78-4781-aa0e-2ff7f1da2f72 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | second proof lane; improved sentence integrity but still missed normalized dapagliflozin entity |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after dapagliflozin normalization fix |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 2a1265a3-ff78-4781-aa0e-2ff7f1da2f72 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | final single-paper proof lane; `claim_count=8`, `entity_count=8` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `06ecd34e-410a-4a35-9751-0e2846d11977`; exact non-replay three-paper rerun requested by card/user |

## 4. Quality evidence summary

### 4.1 Priority target `8600173d...`

- Earlier bad reruns: `runs/0c340d57-9026-4845-97d8-bd101d7690c5/.../phase1/extraction.json`, `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/.../phase1/extraction.json`
- Immediate proof lane after cleanup: `runs/2a1265a3-ff78-4781-aa0e-2ff7f1da2f72/.../phase1/extraction.json`
- Exact non-replay three-paper rerun: `runs/06ecd34e-410a-4a35-9751-0e2846d11977/.../phase1/extraction.json`

Observed net effect versus accepted baseline `f167d06c-5729-4c18-aae9-71f893792ff7` / earlier noisy runs:

1. removed low-value accepted MMAS instrument-description claims;
2. removed generic follow-up / future-study boilerplate acceptance;
3. removed baseline-characteristics section acceptance and inclusion-criteria spill acceptance;
4. fixed `dapagliflozin` normalization so the misspelled duplicate no longer survives as a separate entity;
5. expanded entities from `3-4` to `8`, including `genital fungal infections`, `MMAS-8`, `medication beliefs`, `medication concerns`, `external genital cleaning`, and normalized `dapagliflozin`;
6. kept result-bearing adherence, infection, and medication-belief / concern findings under degraded fallback pressure.

### 4.2 Secondary papers

- `9e4e43f4...`: exact rerun remained structurally green at `claim_count=8`, `entity_count=14`; no new scope-widen regression signal from the 860-specific filters.
- `d9d50700...`: exact rerun stayed green at `claim_count=9`, `entity_count=10`; insulin-resistance / recurrent-stroke / bleeding entities remained intact.

## 5. Working-tree / abnormal conditions

1. L2 live route was provider-failure-heavy throughout proof and rerun lanes, so the main evidence comes from degraded fallback behavior.
2. Despite degraded routing, `8600173d...` stayed schema-valid and reference-loop-closed while materially improving entity quality and reducing junk acceptance.
3. Exact three-paper rerun stayed green at manifest level (`invalid_run=false`, `gate_failures=[]`).

## 6. Rollback note

- Rollback target is the full-working-tree commit created by this pass.
- If the 860-focused reject heuristics are judged too suppressive on broader degraded corpora, revert this pass and reopen execute for another narrow Phase1 quality loop.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v12.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v11.md`

These supersede `git-management-v11.md` / `execute-report-v10.md` for the current execute history.
