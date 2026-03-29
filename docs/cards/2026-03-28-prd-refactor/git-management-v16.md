# Git Management v16 — Phase2 semantic false-AGREE blocker fix pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v15.md` |
| latest execute-report exists before pass | pass | `execute-report-v14.md` |
| latest formal test artifact readable | pass | `test-report-v4.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| Z | completed | Narrow Phase2-only semantic pass: stop degraded fallback from promoting theme-only matches into false `AGREE` relations when claims share no real semantic anchor |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase2/relation_resolution.py`

Writeback artifacts in this pass:

- `docs/cards/2026-03-28-prd-refactor/git-management-v16.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v15.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"` | pass | environment check |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | compile smoke after Phase2 patch |
| `".venv/Scripts/python.exe" -c "...resolve_cross_paper_relations/build_graph/build_confidence/build_clusters against runs/26aae9f0-0558-4598-920e-fcfaff352f1a..."` | pass | offline proof on existing blocker artifacts: `relation_counts={INDEPENDENT:3}`, false `860...:claim:001 ↔ d9...:claim:001` `AGREE` removed, `cluster_count=0`, `independent_only=true` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `ba725b70-cb61-4915-b695-557881ab2020` |

## 4. Quality evidence summary

### 4.1 Primary blocker delta

Compared with exact rerun `26aae9f0-0558-4598-920e-fcfaff352f1a`:

1. `relation:002` moved from `AGREE` to `INDEPENDENT`.
2. The degraded fallback explanation no longer claims shared positive `weight_loss_effect` semantics; it now states that the theme bucket match was heuristic-only and that the claims share no drugs or salient tokens.
3. Phase3 moved from `cluster_count=1` / `linked_relation_count=1` / unrelated 860↔d9 cluster to `cluster_count=0` / `linked_relation_count=0` / `independent_only=true`.

### 4.2 Root-cause diagnosis captured in code

1. The degraded relation heuristic previously allowed `same_theme + same_direction` to become `AGREE` even when the pair had no shared drugs, no shared salient tokens, and almost zero sequence similarity.
2. That allowed the fallback `best_by_paper` candidate lane to create a false semantic bridge from the broad `weight_loss_effect` bucket.
3. This pass adds semantic-anchor gating before `AGREE` / `REFINE` promotion and records overlap evidence directly in the fallback explanation.

### 4.3 Secondary impact snapshot

1. Exact rerun `ba725b70-cb61-4915-b695-557881ab2020` stayed structurally green: `invalid_run=false`, `gate_failures=[]`.
2. `9e4e43f4-...` remains above the cleared hard gate: `claim_count=8`, `priority_chunk_count=2`, `skipped_chunk_ids=[]`.
3. `8600173d-...:chunk:0007` remains absent from skipped chunk ids.
4. Phase3 still follows Phase2 semantics: when all three relations are `INDEPENDENT`, no fake multi-paper cluster is emitted.

## 5. Working-tree / abnormal conditions

1. No unrelated files were touched.
2. Live L2 remained unavailable during rerun, so the fix was verified on the degraded fallback path that produced the blocker.

## 6. Rollback note

- Rollback target is the full-working-tree commit created by this pass.
- If the new semantic-anchor thresholds are judged too strict, revert this pass and reopen execute for a narrower degraded-relation heuristic adjustment.

## 7. Commit record for this pass

- Commit hash: recorded from commit output in this pass final response.
- Commit message source: locked card Group E / current false-`AGREE` blocker wording / this git-management card.
- Rollback point: parent of the commit created in this pass.

## 8. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v16.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v15.md`

These supersede `git-management-v15.md` / `execute-report-v14.md` for the current execute history.
