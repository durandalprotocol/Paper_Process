# Git Management v4 — PRD Refactor Fresh Execute Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | locked in card §12-13 |
| validation targets exists | pass | `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json` |
| latest git-management exists | pass | upgraded from `git-management-v3.md` to this file |
| replay assets bound to current card | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` were re-read before execution |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| I | completed | locked-scope Phase1 blocker pass for medication-adherence stats coverage, combined-CVD/limitation coverage, and entity/structure cleanup |
| J | pending immediate writeback commit | this file and `execute-report-v3.md` record the fresh pass and are intended to be committed as the next full-repo writeback step |

## 2. Group I — blocker-targeted code pass

### Summary before commit

- reclassified results-adjacent headings so Phase1 can score `validated survey measures` / `objective measures` / combined-CVD / evidence-quality sections inside the locked PRD pipeline
- expanded Phase1 post-processing so outcome-level medication-adherence statistics, combined CVD events, low-income-country absence, and `>12 month` follow-up limits become structured claims/evidence
- cleaned entity extraction and dedupe so `usual care` and `RCT` survive while low-value metric entity `OR` is removed and duplicate outcome summaries collapse more aggressively

### Exact changed files

- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `paper_claim_graph/phase1/dedupe.py`

### Minimal real regression run for Group I

| Command | Result | Notes |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | compile/import closure after the targeted code changes |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | fresh target phase0 run_id=`383a3aa7-dd93-4275-a63c-fc25b1140764` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 383a3aa7-dd93-4275-a63c-fc25b1140764 --chunk-concurrency-limit-per-paper 2 --global-llm-call-limit 2 --phase1-timeout-sec 120` | pass with retry | fresh target phase1 run_id=`383a3aa7-dd93-4275-a63c-fc25b1140764`; output now contains the blocker stats/entity/coverage evidence, though one live chunk retried after timeout and paper duration exceeded the nominal 120-second target |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | fresh 10-paper phase0 run_id=`c40a5642-7a5f-4629-9a8d-c74d22557f30`; manifest ends with `invalid_run=false` and `gate_failures=[]` |
| `".venv/Scripts/python.exe" -c "import json, pathlib; ... print({'claim_count': ..., 'entity_count': ..., 'has_rr_110': ..., 'has_or_037': ..., 'has_combined_rr_102': ..., 'has_low_income': ..., 'has_followup_limit': ...})"` | pass | final extraction quick-check confirmed `claim_count=25`, `entity_count=16`, and presence of the targeted blocker evidence |
| `".venv/Scripts/python.exe" -c "import json, pathlib; ... print({'old_claims': ..., 'new_claims': ..., 'old_entities': ..., 'new_entities': ..., 'new_has_med_detail_stats': ..., 'old_has_med_detail_stats': ..., 'new_has_combined_rr_102': ..., 'old_has_combined_rr_102': ..., 'new_has_low_income': ..., 'old_has_low_income': ..., 'new_has_rct_entity': ..., 'old_has_rct_entity': ..., 'new_has_usual_care_entity': ..., 'old_has_usual_care_entity': ..., 'new_has_or_metric_entity': ..., 'old_has_or_metric_entity': ...})"` | pass | explicit baseline-vs-final comparison against blocker run `5e48a7a9-...` |

### Group I commit

- Commit hash: `fe39baf`
- Commit message: `fix(prd-refactor): capture blocker evidence and cleaner phase1 structure`
- Rollback point: targeted Phase1 blocker fixes landed with fresh single-paper phase0/phase1 plus 10-paper phase0 verification completed

## 3. Blocker evidence captured on fresh head

### 3.1 Medication-adherence detailed statistics now present

Fresh target run `383a3aa7-dd93-4275-a63c-fc25b1140764` now contains a `summary-findings-heuristic` claim with these structured stats in `phase1/extraction.json`:

- `RR 1.10`
- `RR 1.14`
- `OR 0.43`
- `OR 0.37`
- `MD varied from 0.54 to 1.50`
- `RR 4.09`
- `OR 0.34`
- `12.0% (P = 0.02)`
- `9.7% (P = 0.01)`
- `18 RCTs`

### 3.2 Combined CVD + limitation coverage now present

Fresh target run now also contains:

- combined CVD claim with `RR 1.02`, `95% CI 0.81 to 1.28`, `P = 0.87`
- low-income-country limitation claim
- `>12 month` follow-up limitation claim
- high overall risk-of-bias limitation claim
- `usual care` variability limitation claim

### 3.3 Entity/structure cleanup now present

Fresh target run entity list includes:

- `usual care`
- `RCT`
- richer outcome/population entities including `combined cardiovascular events`, `cardiovascular disease`, `stroke`, `statin`, `aspirin`

Fresh target run no longer includes low-value entity:

- `OR`

## 4. Working tree / abnormal conditions before writeback commit

1. Group I code commit is complete at `fe39baf`.
2. Fresh target phase1 regression succeeded, but the real run included timeout retries on some chunks; this is a review note, not a failed command.
3. Fresh 10-paper phase0 regression still ended with `invalid_run=false` and no gate failures.
4. The repository is clean before the artifact writeback files in this version are staged.

## 5. Pending writeback step

The next full-repo commit is intended to stage and commit:

- `docs/cards/2026-03-28-prd-refactor/git-management-v4.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v3.md`

This writeback commit will close the fresh execute-pass bookkeeping for Group I.

## 6. Conclusion

Fresh blocker-targeted execute work is now recorded through code commit `fe39baf`, with the latest real evidence showing:

- medication-adherence detailed statistics are now structured into claims/evidence;
- combined CVD + limitation coverage is materially stronger;
- `usual care` / `RCT` entities survive and `OR` is removed from structured entities;
- 10-paper phase0 still remains green at the manifest gate level.
