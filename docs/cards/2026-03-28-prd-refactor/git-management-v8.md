# Git Management v8 — Residue Cleanup Docs Closure Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v7.md` |
| latest execute-report exists before pass | pass | `execute-report-v6.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| U | completed | docs-only closure pass; supersedes stale pre-closure wording in `git-management-v7.md` and `execute-report-v6.md` |

## 2. Existing commits explicitly closed over in this pass

| Commit | Message | Role in accepted execute history | Closure note |
|---|---|---|---|
| `b479a2b` | `fix(prd-refactor): demote phase0 duplicate summary residue` | code fix for phase0 duplicate-summary residue and coverage accounting | remains the accepted code commit for the residue-cleanup pass |
| `2f06e2b` | `docs(prd-refactor): record phase0 residue cleanup pass` | prior docs/artifact writeback for the residue-cleanup pass | writeback is already committed in Git history |

## 3. Accepted execute evidence reaffirmed by this closure pass

### 3.1 Accepted exact-args 3-paper repeats

Accepted command family for the current execute evidence:

`".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:/Users/21983/AppData/Local/Temp/prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

| run_id | invalid_run | gate_failures | `017e...` retry_count_total | `017e...` timeout_error_count | `017e...` skipped_chunk_ids | Notes |
|---|---|---|---:|---:|---|---|
| `7afd813b-2fb7-4070-8f82-18ae12db5edb` | `false` | `[]` | `0` | `0` | `[]` | accepted repeat 1 |
| `5994da25-2e5f-4f6d-a09b-36a502ee1282` | `false` | `[]` | `0` | `0` | `[]` | accepted repeat 2 |
| `ccf033ad-47ed-4e4d-82b1-037c8abe70aa` | `false` | `[]` | `0` | `0` | `[]` | accepted repeat 3 |

### 3.2 Evidence readback used in this pass

1. Re-read the three accepted `manifest.json` files.
2. Re-read the corresponding `017e.../phase1/extraction.json` telemetry lines for `retry_count_total` / `timeout_error_count` / `skipped_chunk_ids`.
3. Re-verified that the residue-cleanup writeback already exists in commit `2f06e2b`.
4. No new live job was required for this docs-only closure pass.

## 4. Minimal related validation executed in this pass

| Validation | Result | Notes |
|---|---|---|
| current phase/card/replay binding re-read | pass | `.opencode/runtime/current-phase.json`, locked card, validation targets, replay assets, regression profile |
| accepted execute evidence re-read | pass | manifests `7afd...`, `5994...`, `ccf0...` plus `017e...` extraction telemetry |
| git clean-state verification before docs writeback | pass | `git status --short --branch` returned clean branch state |
| commit history verification | pass | `git log` and `git show` confirmed `b479a2b` and `2f06e2b` |

## 5. Working tree / abnormal conditions

1. No business-code changes were made in this pass.
2. No large live rerun was needed; scope stayed within repo/card/git/evidence re-read.
3. This pass closes stale wording only; the underlying residue-cleanup writeback had already landed in `2f06e2b` before this pass started.
4. No secrets or credential files were staged or committed.

## 6. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v8.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v7.md`

Stale pre-closure wording from `git-management-v7.md` / `execute-report-v6.md` is now superseded by these new versions.
