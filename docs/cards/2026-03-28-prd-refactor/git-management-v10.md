# Git Management v10 — JSON-First Phase1 Quality Remediation Pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v9.md` |
| latest execute-report exists before pass | pass | `execute-report-v8.md` |
| latest formal test artifact readable | pass | `test-report-v2.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| W | completed | narrow JSON-first Phase1 extraction-quality remediation for `9e4e43f4-9eb4-4a00-b531-bce32dac7826`, with minimal entity-normalization helper updates |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`

Card/test artifacts included in full-working-tree commit:

- `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`
- `docs/cards/2026-03-28-prd-refactor/git-management-v10.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v9.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | compile smoke re-run multiple times; final pass state compiled |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `ac1ea5b2-2b77-4f7e-b242-d44884121af7` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id ac1ea5b2-2b77-4f7e-b242-d44884121af7 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | first proof lane after code change; provider instability triggered heuristic-heavy output |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `f72bf61b-3040-4ca2-aeac-86c4ff804f1a` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id f72bf61b-3040-4ca2-aeac-86c4ff804f1a --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | intermediate proof lane; quality improved versus baseline but remained unstable |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `3e73ed05-d6a1-42be-a0fe-1551cf5f8927` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 3e73ed05-d6a1-42be-a0fe-1551cf5f8927 --chunk-concurrency-limit-per-paper 1 --global-llm-call-limit 1 --phase1-timeout-sec 120` | pass | final single-paper proof lane used for before/after JSON evidence |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `0c340d57-9026-4845-97d8-bd101d7690c5`; `invalid_run=false`, `gate_failures=[]`, phase2/phase3 artifacts produced |

## 4. Quality evidence summary

### 4.1 Priority-1 target `9e4e43f4...`

- Baseline formal run: `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/.../phase1/extraction.json`
- Final single-paper proof: `runs/3e73ed05-d6a1-42be-a0fe-1551cf5f8927/.../phase1/extraction.json`

Observed net effect:

1. Objective / endpoint-definition garbage claims were removed.
2. Fragment garbage `05 is considered statistically significant.` was removed.
3. Key entities now surface directly in `entities[]`: `LV-GLS`, `LVMi`, `6MWT`, `HFpEF`, `CKD`, `kidney failure`, `kidney transplant recipients`, `KCCQ-12`, `SGLT2 inhibitors`, `dapagliflozin`.
4. Remaining accepted claims are mostly discussion/result-bearing or limitation-style claims rather than protocol definitions.

### 4.2 Secondary papers

- `8600173d...`: spelling normalization improved (`dapaglifozin` no longer survives as a separate entity in the three-paper rerun), but the rerun remained degraded and entity count shrank.
- `d9d50700...`: high-concurrency non-replay rerun regressed into heuristic-heavy output; this is a keep-executing signal, not a review-ready signal.

## 5. Working-tree / abnormal conditions

1. This pass began from a dirty worktree containing untracked `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`.
2. Full-working-tree commit is required by the locked plan, so the commit includes the code changes plus current execute/test artifacts.
3. The three-paper rerun completed with `invalid_run=false`, but provider instability remained visible in `llm_stats.failed=23` / `retried=23` and materially hurt secondary-paper quality.

## 6. Rollback note

- Rollback target is the commit created in this pass immediately before this writeback's successor head.
- If the targeted Phase1 heuristics are judged too narrow or too paper-specific, revert this pass and reopen execute for a more general Phase1 claim-quality loop.

## 7. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v10.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v9.md`

These supersede `git-management-v9.md` / `execute-report-v8.md` for execute history.
