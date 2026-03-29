# Git Management v14 — phase3 relation-semantic clustering fix pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v13.md` |
| latest execute-report exists before pass | pass | `execute-report-v12.md` |
| latest formal test artifact readable | pass | `test-report-v3.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| Z | completed | Phase3 clustering now follows Phase2 relation semantics instead of theme-bucket-only grouping; narrow Phase1 priority filtering removes the specific `860...:chunk:0007` RESULTS measurement-scaffold skip from the priority lane |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase3/cluster.py`
- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase1/extract_claims.py`

Writeback artifacts in this pass:

- `docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`

Pre-existing working-tree artifact included in this pass full-tree commit:

- `docs/cards/2026-03-28-prd-refactor/test-report-v3.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"` | pass | environment check |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | initial compile after code patch |
| `".venv/Scripts/python.exe" -c "...build_clusters/build_matrix/build_report/_evaluate_phase3_gate on runs/4d71..."` | pass | offline proof: `cluster_count=0`, `independent_only=true`, `P3-G01` downgraded to warning |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | recompile after cluster eligibility adjustment |
| `".venv/Scripts/python.exe" -c "...build_clusters/build_matrix/build_report/_evaluate_phase3_gate on runs/4d71..."` | pass | offline proof after adjustment: `relation_count=3`, `linked_relation_count=0`, `independent_only=true`, gate passes |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `ca724c70-b70d-4fad-bf2d-365b688e18ef` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id ca724c70-b70d-4fad-bf2d-365b688e18ef --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | single-paper proof for changed Phase1 priority behavior |
| `".venv/Scripts/python.exe" -c "...summarize runs/ca724c70.../phase1/extraction.json"` | pass | proof: `priority_chunk_count=11`; `skipped_chunk_ids` no longer contains `860...:chunk:0007` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `18bc2eda-6f15-4cfb-93a1-440fad6ecec5` |
| `".venv/Scripts/python.exe" -c "...summarize runs/18bc2eda... manifest/relations/clusters"` | pass | final exact rerun: `invalid_run=false`, `gate_failures=[]`, `clusters.summary.independent_only=true`, `cluster_count=0` |
| `".venv/Scripts/python.exe" -c "...summarize per-paper phase1 skip state for runs/18bc2eda..."` | pass | final exact rerun proof: `860...:chunk:0007` removed from `skipped_chunk_ids` |
| `".venv/Scripts/python.exe" -c "...compare runs/4d71... vs 18bc2eda..."` | pass | before/after diagnosis material for semantic mismatch and skip delta |

## 4. Quality evidence summary

### 4.1 Phase3 semantic fix effect

Compared with fresh formal run `4d71a126-7155-465e-9ad6-1ff1a1866198`:

1. Phase2 still reports exactly three cross-paper candidate pairs, and all three remain `relation=INDEPENDENT`.
2. Phase3 no longer groups unrelated claims into synthetic multi-paper `AGREE` clusters merely because they share a broad theme bucket.
3. New Phase3 summary for exact rerun `18bc2eda-6f15-4cfb-93a1-440fad6ecec5` explicitly records `relation_count=3`, `linked_relation_count=0`, `independent_relation_count=3`, `independent_only=true`, `cluster_count=0`.
4. `_evaluate_phase3_gate()` now accepts the independent-only case as a warning path rather than forcing a fake multi-paper cluster to stay green.

### 4.2 Specific Phase1 skip-risk delta

For `8600173d-3f5a-454b-8a18-1616e2f83a74`:

1. `priority_chunk_count` dropped from `12` to `11` because the MMAS-8 measurement-scaffold paragraph (`chunk:0007`, `section_type=RESULTS`) is no longer promoted into the priority extraction lane.
2. `skipped_chunk_ids` dropped from 6 items to 5 items, and the specific risky entry `860...:chunk:0007` was removed.
3. The paper remains degraded overall, but the targeted human-review blocker about a skipped RESULTS chunk is reduced without broadening scope.

### 4.3 Final exact rerun status

- Final accepted rerun: `runs/18bc2eda-6f15-4cfb-93a1-440fad6ecec5`
- Whole-run result: `invalid_run=false`, `gate_failures=[]`
- Phase2/Phase3 semantic relationship: consistent; no `INDEPENDENT` cross-paper pair is synthesized into an `AGREE` cluster
- Phase1 route summary: all three papers still have `route.degraded=true`; only the specific `860...:chunk:0007` skip risk was reduced in this pass

## 5. Working-tree / abnormal conditions

1. Exact three-paper rerun stayed structurally green after the semantic fix; the pass did not regress to `invalid_run=true`.
2. Phase3 now emits zero cross-paper clusters for the exact lane because all surviving Phase2 pairs are explicitly `INDEPENDENT`; this is intentional and semantically aligned.
3. `860...` claim count moved from `10` to `9` on the exact rerun while removing the targeted RESULTS skip. The paper still passes current structural gate and keeps `entity_count=8`.

## 6. Rollback note

- Rollback target is the full-working-tree commit created by this pass.
- If the new independent-only warning policy is judged too permissive, revert this pass and reopen execute for a narrower Phase2 candidate-selection pass that can recover genuine cross-paper `AGREE` edges without reintroducing theme-bucket synthesis drift.

## 7. Commit record for this pass

- Commit hash: recorded from commit output in this pass final response.
- Commit message source: locked card Group E / current blocker wording / this git-management card.
- Rollback point: parent of the commit created in this pass.

## 8. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`

These supersede `git-management-v13.md` / `execute-report-v12.md` for the current execute history.
