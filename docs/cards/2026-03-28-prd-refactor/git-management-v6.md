# Git Management v6 — Phase0 Cleaning Quality Focused Execute Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | locked in card §12-13 |
| validation targets exists | pass | `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v5.md` re-read before execution |
| replay assets bound to current card | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` re-read before execution |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| L | completed | `phase0/sectioning.py` now strips raw table/image noise and re-routes summary-of-findings / study-characteristics / appendix headings away from canonical result flow |
| M | completed | `phase0/tables.py` now avoids HTML-table blobs as captions and falls back to plain-text captions / section headings |
| N | completed | `cli.py::_build_prepared_markdown` now skips empty/low-signal OTHER sections so `prepared.md` stays result-centric |
| O | completed | single-paper iterative validation on `017e8499-ef4b-4594-a8b9-41f53cb4e00a` reached materially cleaner current-head Phase0 output |
| P | completed | 3-paper exact-args validation rerun 3 times after the cleaning fix |

## 2. Code commit created in this pass

| Commit | Message | Scope | Minimal related regression before commit | Rollback point |
|---|---|---|---|---|
| `3b2b3da` | `fix(prd-refactor): suppress phase0 study-characteristics noise` | `paper_claim_graph/phase0/sectioning.py`, `paper_claim_graph/phase0/tables.py`, `paper_claim_graph/cli.py` | `compileall`; `validators.list_schemas()`; repeated target-paper `phase0`; target-paper `phase1`; then exact-args 3-paper `run-all` validation | revert to parent of `3b2b3da` to restore previous Phase0 routing/assembly behavior |

## 3. Exact real commands and results

| Command | Result | Run / Notes |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | repeated after each related patch group |
| `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | pass | repeated after each related patch group |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | iterative runs: `72c21ff8-7ec6-49c3-ba43-3acded51cef6`, `f9cebd57-2508-4a24-b871-eae0174ac1d2`, `202740a5-d2a0-4afb-a5c2-961525af2230`, `444a787e-0674-44c2-88da-99978dcd45e1` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id f9cebd57-2508-4a24-b871-eae0174ac1d2 --phase1-timeout-sec 120` | pass | best observed downstream single-paper run: `claim_count=27`, `timeout_error_count=0`, `retry_count_total=0` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 444a787e-0674-44c2-88da-99978dcd45e1 --phase1-timeout-sec 120` | pass with retry pressure | same cleaner current-head input reduced tokens, but this attempt had timeout-retry variance (`timeout_error_count=6`) |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | pass | sanitized provider surface still live-ready |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:/Users/21983/AppData/Local/Temp/prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | repeat 1 `run_id=3f70cea9-e3bb-48b9-b870-b6e052ed64cc` |
| same corrected `run-all` command | pass | repeat 2 `run_id=7c04fcb3-d3fd-43c4-8ff5-1687e99dd027` |
| same corrected `run-all` command | pass | repeat 3 `run_id=059605c5-e5e3-4f1b-a624-22c90d17a16b` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:\Users\21983\AppData\Local\Temp\prd_refactor_three_papers.json ...` | fail | path separators collapsed inside bash; no run created; corrected immediately to `C:/Users/...` |

## 4. Single-paper evidence summary for `017e8499-ef4b-4594-a8b9-41f53cb4e00a`

| Evidence point | Baseline `383a3aa7-...` | Best current head `444a787e-...` | Change |
|---|---:|---:|---:|
| `prepared.md` chars | 278700 | 36113 | -87.0% |
| prepared sections emitted | 147 | 25 | -122 |
| raw HTML table blobs still leaked into prepared | 49 | 0 | removed |
| rendered table blocks in prepared | 47 | 0 | removed from canonical text flow |
| image placeholders in prepared | 6 | 0 | removed |
| priority sections feeding canonical result flow | 147 | 33 | -114 |

Concrete cleaned-output improvements observed:

1. `Summary of findings` no longer enters canonical prepared flow as an `ABSTRACT` block with duplicated raw HTML table payload.
2. `Results of the search`, objective/outcome-definition blocks, appendix/study-characteristics blocks, and `Notes`/`Interventions` appendix fragments no longer dominate canonical prepared flow.
3. Raw table HTML no longer survives inside section text; canonical prepared flow is now narrative-first instead of table-markup-first.
4. Current-head best downstream single-paper follow-up (`f9cebd57-...` phase1) improved to `claim_count=27` with zero skipped chunks and zero timeout retries; later `444a787e-...` phase1 kept the cleaner prompt shape but still showed runtime variance, so Phase1 gain is encouraging but not fully stable.

## 5. Three repeated exact-args validation after the fix

| run_id | invalid_run | gate_failures | 017e phase0 prepared chars | 017e phase1 claim_count | 017e retry / timeout | notes |
|---|---|---|---:|---:|---|---|
| `3f70cea9-e3bb-48b9-b870-b6e052ed64cc` | `false` | `[]` | 36113 | 26 | `retry_count_total=0`, `timeout_error_count=0` | stable repeat |
| `7c04fcb3-d3fd-43c4-8ff5-1687e99dd027` | `false` | `[]` | 36113 | 26 | `retry_count_total=5`, `timeout_error_count=5` | exact-args retry pressure reappeared on `017e...` but no skipped chunks |
| `059605c5-e5e3-4f1b-a624-22c90d17a16b` | `false` | `[]` | 36113 | 26 | `retry_count_total=0`, `timeout_error_count=0` | stable repeat |

Multi-paper structural outcome:

- all 3 exact-args runs stayed `invalid_run=false` with `gate_failures=[]`;
- phase2 / phase3 artifacts remained present with `relation_count=3`, `cluster_count=2`, `controversy_count=0` in all three manifests;
- the cleaning fix did not break the requested 3-paper path, but `017e...` still shows intermittent phase1 timeout variance in one of the three repetitions.

## 6. Working tree / abnormal conditions

1. One malformed `run-all` invocation using backslash-heavy `C:\...` paper-id path failed before run creation; it was corrected immediately to `C:/Users/...`.
2. No secrets or credential files were staged or committed.
3. Current code work is committed in `3b2b3da`; current card-artifact writeback files are created in this pass and must be committed together.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v6.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v5.md`
