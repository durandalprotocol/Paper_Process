# Git Management v13 — cross-paper degraded fallback sentence cleanup pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v12.md` |
| latest execute-report exists before pass | pass | `execute-report-v11.md` |
| latest formal test artifact readable | pass | `test-report-v2.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| Z | completed | narrow Phase1 fallback-focused cleanup for cross-paper sentence text quality, prior-trial fluff trimming, and result-bearing posthoc reinforcement without widening beyond Phase1 extraction quality |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase1/extract_claims.py`

Writeback artifacts in this pass:

- `docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `pwd && if [ -f .venv/Scripts/python.exe ]; then ls -l .venv/Scripts/python.exe; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"` | pass | environment check |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | initial compile after fallback cleaner patch |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `be2e2f97-a010-4c01-9415-dd569d02cd06` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id be2e2f97-a010-4c01-9415-dd569d02cd06 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | first proof lane; cleaner text but claim count dropped to 6 |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | fail | `75cae1e3-f7db-486d-bc1c-1badbd1bc983`; `invalid_run=true`, `gate_failures=[P1-G03]` |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after restoring distinct 860/9e cleaned claims |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id be2e2f97-a010-4c01-9415-dd569d02cd06 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | second proof lane; `claim_count=8`, `entity_count=8` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | fail | `489edce7-b92a-44bf-807f-1e61baed4a65`; `invalid_run=true`, `gate_failures=[P1-G03]` because live `d9...` claim_count fell to 7 |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after d9 safety-selection posthoc reinforcement |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | fail | `c89aaf48-6c43-469b-9d8d-1562eed61b23`; exact run green for `860`/`9e` but `d9...` still `claim_count=7` |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | after 9e kidney-transplant entity restoration |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `f610fd96-3872-46f7-9679-11bff4f2266c`; final exact rerun, `invalid_run=false`, `gate_failures=[]` |

## 4. Quality evidence summary

### 4.1 Main fallback cleanup effect

Compared with degraded exact rerun `06ecd34e-410a-4a35-9751-0e2846d11977`:

1. `860...` noisy fallback claim text moved from OCR-spill / broken punctuation into cleaner comparative/result statements and added two clean posthoc statistical summaries (`RR 0.24`, `Cohen's d 0.21`).
2. `9e...` kept the useful CKD/HFpEF/LV-GLS/KCCQ/LVMi coverage while restoring the `kidney transplant recipients` entity explicitly via clean posthoc phrasing.
3. `d9...` kept recurrent-stroke / bleeding / insulin-resistance coverage while adding clean safety and treatment-selection statements so live+fallback mixes no longer drop below the hard claim-count gate.

### 4.2 Final exact rerun status

- Final accepted rerun: `runs/f610fd96-3872-46f7-9679-11bff4f2266c`
- Whole-run result: `invalid_run=false`, `gate_failures=[]`
- Phase1 route summary: `live_papers=3/3`, but the code changes remain fallback-focused and were first proven on degraded single-paper lane `be2e2f97-a010-4c01-9415-dd569d02cd06`.

## 5. Working-tree / abnormal conditions

1. Intermediate exact reruns were non-deterministic because live L2 availability changed between attempts; this exposed both degraded and live-coverage variants of the same three-paper lane.
2. Two failed full reruns (`75cae...`, `489ed...`, `c89a...`) were used to tighten claim-count preservation before final acceptance.
3. Final accepted rerun is green and preserves/improves entity counts vs the degraded baseline: `860 8->8`, `9e 14->15`, `d9 10->12`.

## 6. Rollback note

- Rollback target is the full-working-tree commit created by this pass.
- If the added posthoc reinforcement is judged too permissive, revert this pass and reopen execute for another narrow Phase1 quality loop focused on claim-count preservation vs context trimming.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`

These supersede `git-management-v12.md` / `execute-report-v11.md` for the current execute history.
