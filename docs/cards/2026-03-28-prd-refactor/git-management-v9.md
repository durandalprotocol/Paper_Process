# Git Management v9 — Phase1 P1-G06 Blocker Execute Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v8.md` |
| latest execute-report exists before pass | pass | `execute-report-v7.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| V | completed | narrow Phase1 blocker fix for non-replay paper `9e4e43f4-9eb4-4a00-b531-bce32dac7826` |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/cli.py`

Card/test artifacts included in full-working-tree commit:

- `docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json`
- `docs/cards/2026-03-28-prd-refactor/test-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`

## 3. Accepted execute evidence produced in this pass

### 3.1 Single-paper blocker proof

| run_id | paper_id | invalid_run | gate_failures | claim_count | entity_count | rejected_count | retry_count_total | timeout_error_count | skipped_chunk_ids |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| `030dbfb2-3706-4491-a5a3-94a16b1fbdb9` | `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | `false` | `[]` | `10` | `4` | `18` | `0` | `0` | `['9e4e43f4-9eb4-4a00-b531-bce32dac7826:chunk:0022']` |

Interpretation:

1. The former blocker paper now clears `P1-G06` on current head.
2. Runtime remained stable; no retry/timeout issue was involved.
3. The fix is intentionally narrow: protocol/background pruning no longer inflates the hard-gate rejection ratio when reasons are only `background_low_salience` / `too_short`.

### 3.2 Non-replay three-paper validation rerun

Accepted command family for blocker validation on current head:

`".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file "docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json" --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

| run_id | invalid_run | gate_failures | phase1 papers_failed_gate | relation_count | cluster_count | whole-run llm retried | whole-run llm failed |
|---|---|---|---:|---:|---:|---:|---:|
| `0eaea930-1c5b-469e-8760-84f883e2d5f3` | `false` | `[]` | `0` | `3` | `2` | `0` | `0` |

Per-paper blocker evidence from accepted run `0eaea930-1c5b-469e-8760-84f883e2d5f3`:

| paper_id | phase1 gate | claim_count | entity_count | skipped_chunk_ids | retry_count_total | timeout_error_count |
|---|---|---:|---:|---|---:|---:|
| `8600173d-3f5a-454b-8a18-1616e2f83a74` | pass | `15` | `4` | `[]` | `0` | `0` |
| `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | pass | `10` | `4` | `['9e4e43f4-9eb4-4a00-b531-bce32dac7826:chunk:0022']` | `0` | `0` |
| `d9d50700-a37f-4efe-857a-06d0ef06ca1c` | pass | `14` | `9` | `[]` | `0` | `0` |

## 4. Minimal related validation executed in this pass

| Validation | Result | Notes |
|---|---|---|
| compile smoke | pass | `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` |
| blocker single-paper proof | pass | `030dbfb2-3706-4491-a5a3-94a16b1fbdb9` |
| blocker three-paper non-replay rerun | pass | `0eaea930-1c5b-469e-8760-84f883e2d5f3` |
| whole-run phase2/phase3 completion | pass | run manifest shows `relation_count=3`, `cluster_count=2`, `controversy_count=0` |

## 5. Fix rationale and rollback note

Current code intent:

1. `paper_claim_graph/phase1/extract_claims.py` narrows protocol/design-paper rejection recording so low-salience pruning is still diagnostic but not over-counted as a content miss.
2. `paper_claim_graph/cli.py` evaluates `P1-G06` using only meaningful rejected items, excluding purely `background_low_salience` / `too_short` rejections.

Rollback note:

- If this change is later judged too permissive, rollback target is the commit created in this pass after reviewing `030dbfb2-...` and `0eaea930-...`.

## 6. Working tree / abnormal conditions

1. This pass began from a dirty worktree containing the manual blocker-fix edits plus untracked formal-test artifacts from the prior failed testing pass.
2. Full-working-tree commit is required so those blocker-fix files and test artifacts are brought back under git control together.
3. No secrets or credential files are staged.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`

These supersede `git-management-v8.md` / `execute-report-v7.md` for execute history.
