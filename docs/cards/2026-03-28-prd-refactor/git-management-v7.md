# Git Management v7 — Phase0 Residue Cleanup Execute Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v6.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| Q | completed | `phase0/sectioning.py` now demotes plain-language duplicate sections, duplicate discussion-summary headings, and empty container headings out of canonical priority flow |
| R | completed | `cli.py::_phase0_coverage_metrics` now counts merged section ids, so short merged sections no longer surface as false uncovered residue |
| S | completed | single-paper `017e...` reruns proved cleaner current-head phase0/phase1 behavior under the target 8/32 phase1 settings |
| T | completed | exact-args 3-paper validation rerun 3 times after code commit |

## 2. Code commit created in this pass

| Commit | Message | Scope | Minimal related regression before commit | Rollback point |
|---|---|---|---|---|
| `b479a2b` | `fix(prd-refactor): demote phase0 duplicate summary residue` | `paper_claim_graph/phase0/sectioning.py`, `paper_claim_graph/cli.py` | `compileall`; `validators.list_schemas()`; single-paper `phase0` + `phase1` on `017e...` | revert to parent of `b479a2b` to restore previous phase0 heading routing / coverage accounting |

## 3. Exact real commands and results

| Command | Result | Run / Notes |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | post-edit compile smoke |
| `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | pass | schema registry still closed |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `3b8eaed0-f40f-4393-951c-3ab3d886238a`, `db643ba7-6c8f-464f-b96f-bc0bb97e8732` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 3b8eaed0-f40f-4393-951c-3ab3d886238a --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --timeout-per-call-sec 120 --phase1-timeout-sec 120` | pass | `claim_count=25`, `retry_count_total=0`, `timeout_error_count=0` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id db643ba7-6c8f-464f-b96f-bc0bb97e8732 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --timeout-per-call-sec 120 --phase1-timeout-sec 120` | pass | best single-paper proof this pass: `claim_count=27`, `retry_count_total=0`, `timeout_error_count=0` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | pass | sanitized provider surface still live-ready |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:/Users/21983/AppData/Local/Temp/prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | repeat 1 `run_id=7afd813b-2fb7-4070-8f82-18ae12db5edb` |
| same `run-all` command | pass | repeat 2 `run_id=5994da25-2e5f-4f6d-a09b-36a502ee1282` |
| same `run-all` command | pass | repeat 3 `run_id=ccf033ad-47ed-4e4d-82b1-037c8abe70aa` |

## 4. Concrete residue diagnosis for `017e...`

1. Plain-language-summary `Main results` (`full.md` lines 173-185) was still classified as priority `RESULTS`, even though it duplicated the abstract/result narrative already present in the canonical flow.
2. `Summary of main results` (`full.md` discussion block starting near line 687) was also still priority `DISCUSSION`, so phase1 kept spending one of its 12 priority chunks on a long summary-of-summary narrative.
3. Empty structural headings (`[Intervention Review]`, `A B S T R A C T`, `R E S U L T S`, `Secondary outcomes`, `Blood pressure for antihypertensive drugs`, `D I S C U S S I O N`) were still counted as priority headings in phase0 gate metrics even though they produced no standalone text.
4. `heart rate` residue in manifests was mostly a coverage-accounting artifact: the short section merged into the previous results chunk, but merged section ids were not counted as covered.

## 5. Before-vs-after evidence

### 5.1 Single-paper / current head

| Evidence point | Immediate prior baseline `3f70cea9-...` / `7c04fcb3-...` | Current head `db643ba7-...` | Change |
|---|---:|---:|---:|
| `prepared.md` chars | 36113 | 29308 | -6805 (-18.8%) |
| phase0 priority sections | 33 | 24 | -9 |
| uncovered priority headings | 7 | 0 | -7 |
| discussion-summary chunks inside top-12 phase1 selection | 2 | 1 | -1 |
| selected plain-language duplicate `Main results` chunk | present | removed | yes |
| phase1 retry / timeout | unstable repeat reached 5 / 5 | 0 / 0 | cleared |
| phase1 claim_count | 26 | 27 | +1 vs exact-args baseline |

### 5.2 Exact-args 3-paper repeats after the fix

| run_id | invalid_run | gate_failures | 017e prepared chars | 017e claim_count | 017e retry / timeout | notes |
|---|---|---|---:|---:|---|---|
| `7afd813b-2fb7-4070-8f82-18ae12db5edb` | `false` | `[]` | 29308 | 28 | `0 / 0` | best 3-paper repeat this pass |
| `5994da25-2e5f-4f6d-a09b-36a502ee1282` | `false` | `[]` | 29308 | 25 | `0 / 0` | stable repeat |
| `ccf033ad-47ed-4e4d-82b1-037c8abe70aa` | `false` | `[]` | 29308 | 26 | `0 / 0` | stable repeat |

## 6. Working tree / abnormal conditions

1. No command failed after the code fix landed.
2. No secrets or credential files were staged or committed.
3. Code work is committed in `b479a2b`; current writeback artifacts are pending their own full-tree docs commit.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v7.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v6.md`
