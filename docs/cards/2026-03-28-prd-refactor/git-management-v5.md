# Git Management v5 — PRD Refactor Fresh Stability Evidence Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | locked in card §12-13 |
| validation targets exists | pass | `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json` |
| latest git-management exists | pass | supersedes `git-management-v4.md` |
| replay assets bound to current card | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` re-read before execution |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| I | completed | code pass already landed in `fe39baf` |
| J | completed | stale “pending immediate writeback commit” wording in `git-management-v4.md` / `execute-report-v3.md` is now explicitly closed because commit `e297f47` already exists |
| K | completed | this fresh pass added no code changes; it captured exact-args stability evidence and wrote new card artifacts without leaving pending-writeback wording |

## 2. Retroactive bookkeeping closure

1. `git-management-v4.md` and `execute-report-v3.md` were stale because they still described a pending writeback.
2. That pending step had already been completed by commit `e297f47` (`docs(prd-refactor): record fresh blocker execute pass`).
3. This version removes that stale language and treats the prior blocker pass as fully closed.

## 3. Group K — fresh real-regression evidence pass

### Exact chosen multi-paper path

- replay lane: `three_paper_structural`
- paper_ids: `017e8499-ef4b-4594-a8b9-41f53cb4e00a`, `047df938-9adf-4249-b4ff-f329659c4149`, `421d9bad-3da5-45d1-80d4-fe7358168e7e`
- runtime paper-id source used by command: `C:\Users\21983\AppData\Local\Temp\prd_refactor_three_papers.json`
- exact execute args enforced where applicable: `--paper-concurrency-limit 3`, `--chunk-concurrency-limit-per-paper 8`, `--global-llm-call-limit 32`

### Exact real regression commands

| Command | Result | Run / Notes |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | import / compile closure |
| `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | pass | schema registry still enumerable |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | pass | sanitized provider surface still available |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | run_id=`550630e7-e532-4d85-921c-bf74e7446f5c`; `invalid_run=false`; `gate_failures=[]`; `paper_count=10`; `papers_completed=10` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:\Users\21983\AppData\Local\Temp\prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | repeat 1, run_id=`333dc87e-f564-480d-a305-bd4891c44395` |
| same `run-all` command as above | pass | repeat 2, run_id=`9df2ad95-fba7-4870-8ce8-0a1b5c81e1a2` |
| same `run-all` command as above | pass | repeat 3, run_id=`add2ad5a-be15-491a-bc90-cc6410f13b5e` |

### Three repeated multi-paper runs — evidence summary

| run_id | invalid_run | gate_failures | phase2/3 artifacts | llm retried | key phase stats | retry / timeout / skipped evidence |
|---|---|---|---|---:|---|---|
| `333dc87e-f564-480d-a305-bd4891c44395` | `false` | `[]` | present; `phase2.relation_count=3`, `phase3.cluster_count=1`, `phase3.controversy_count=0` | 0 | `phase0.duration_sec=29.018`; `phase1.duration_sec=150.449`; `claim_count=61` | all three papers had `skipped_chunk_ids=[]`; `retry_count_total=0`; `timeout_error_count=0` |
| `9df2ad95-fba7-4870-8ce8-0a1b5c81e1a2` | `false` | `[]` | present; `phase2.relation_count=3`, `phase3.cluster_count=2`, `phase3.controversy_count=0` | 7 | `phase0.duration_sec=27.361`; `phase1.duration_sec=259.025`; `claim_count=61` | paper `017e...` had `skipped_chunk_ids=[]`, `retry_count_total=7`, `timeout_error_count=7`, `chunk_duration_ms_p95=179219`, `api_latency_ms_p95=120308`; other two papers stayed at zero retries/timeouts |
| `add2ad5a-be15-491a-bc90-cc6410f13b5e` | `false` | `[]` | present; `phase2.relation_count=3`, `phase3.cluster_count=2`, `phase3.controversy_count=0` | 7 | `phase0.duration_sec=27.742`; `phase1.duration_sec=259.251`; `claim_count=58` | paper `017e...` had `skipped_chunk_ids=[]`, `retry_count_total=7`, `timeout_error_count=7`, `chunk_duration_ms_p95=170943`, `api_latency_ms_p95=120291`; other two papers stayed at zero retries/timeouts |

## 4. Working tree / abnormal conditions for this pass

1. No code files changed in this pass.
2. The green 10-paper phase0 path was preserved on fresh run `550630e7-e532-4d85-921c-bf74e7446f5c`.
3. All three repeated multi-paper runs ended `invalid_run=false` with `gate_failures=[]` and emitted phase2 / phase3 artifacts.
4. Two of the three repeated multi-paper runs showed real timeout-retry pressure on paper `017e8499-ef4b-4594-a8b9-41f53cb4e00a` under the exact requested concurrency settings; however, no run produced skipped chunks or gate failures.

## 5. Writeback status

1. Previous pending-writeback wording from `git-management-v4.md` / `execute-report-v3.md` is fully superseded.
2. This file and `execute-report-v4.md` are the current pass writeback artifacts.
3. No stale pending-writeback wording remains in this version.

## 6. Conclusion

Fresh execute-pass bookkeeping is closed at the card-artifact level for the prior `e297f47` writeback, and the current pass now records:

- preserved green 10-paper phase0 evidence;
- three repeated real multi-paper runs with the exact requested concurrency args;
- explicit retry/timeout/skipped-chunk evidence for review;
- no new code modifications in this pass.
