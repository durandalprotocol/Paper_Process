# Git Management v15 — 9e4e43f4 Phase1 P1-G03 blocker fix pass

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists before pass | pass | `git-management-v14.md` |
| latest execute-report exists before pass | pass | `execute-report-v13.md` |
| latest formal test artifact readable | pass | `test-report-v4.md` |
| replay assets + regression profile bound | pass | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |

## 1. Focused execute grouping result

| Group | Status | Notes |
|---|---|---|
| Z | completed | Narrow Phase1-only blocker pass for `9e4e43f4-9eb4-4a00-b531-bce32dac7826`: add one useful limitation claim, shrink priority selection for this design/rationale paper, and suppress the broad PRESERVED-HF combined heuristic that created spurious cross-paper clustering |

## 2. Scope and touched files

Code changes in this pass:

- `paper_claim_graph/phase1/extract_claims.py`

Writeback artifacts in this pass:

- `docs/cards/2026-03-28-prd-refactor/git-management-v15.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v14.md`

Pre-existing working-tree artifact included in this pass full-tree commit:

- `docs/cards/2026-03-28-prd-refactor/test-report-v4.md`

## 3. Real regression commands executed in this pass

| Command | Result | run_id / note |
|---|---|---|
| `pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"` | pass | environment check |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | compile smoke after final code patch |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826 --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | `ad4a99af-c422-42d1-930b-6574c1e7ceec` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id ad4a99af-c422-42d1-930b-6574c1e7ceec --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120` | pass | single-paper proof for `9e...` |
| `".venv/Scripts/python.exe" -c "...summarize runs/ad4a99af.../phase1/extraction.json"` | pass | proof: `claim_count=8`, `entity_count=14`, `priority_chunk_count=2`, `skipped_chunk_ids=[]`, `quality_flags=[]` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `26aae9f0-0558-4598-920e-fcfaff352f1a` |
| `".venv/Scripts/python.exe" -c "...summarize runs/26aae9f0... manifest/relations/clusters/phase1 papers"` | pass | exact rerun proof: `invalid_run=false`, `gate_failures=[]`, `9e claim_count=8`, `860...:chunk:0007` absent from skipped ids |

## 4. Quality evidence summary

### 4.1 9e current blocker delta

Compared with failed formal run `dc970daf-062a-4b85-89e6-70f062ecd279`:

1. `9e...` claim count moved from `7` to `8`.
2. `priority_chunk_count` moved from `7` to `2` by narrowing the design/rationale paper to claim-bearing discussion chunks only.
3. `skipped_chunk_ids` moved from `4` items (`0001/0016/0017/0022`) to `[]`.
4. `quality_flags` moved from `['insufficient_claims', 'chunk_skipped']` to `[]`.
5. New useful kept claim: `Evidence on post-transplant LVMi change remains limited by methodological weaknesses in the included studies.`

### 4.2 Scope-control evidence

1. The new claim is sourced from the same accepted LVMi meta-analysis sentence already used by the paper; no objective/protocol section was widened into claim output.
2. The broad PRESERVED-HF combined heuristic sentence is now suppressed so Phase1 keeps the separated `6MWT` and `KCCQ` claims without introducing a synthetic merged claim.
3. Entity coverage on `9e...` stayed at `14`, preserving key entities such as `CKD`, `HFpEF`, `LV-GLS`, `LVMi`, `KCCQ-12`, and `kidney transplant recipients`.

### 4.3 Secondary impact snapshot

1. Exact rerun `26aae9f0-0558-4598-920e-fcfaff352f1a` stayed structurally green: `invalid_run=false`, `gate_failures=[]`.
2. `8600173d-...:chunk:0007` remains absent from `skipped_chunk_ids`.
3. Final exact rerun still differs from accepted execute proof `18bc2eda-6f15-4cfb-93a1-440fad6ecec5` at the Phase2 relation layer (`INDEPENDENT:3` there vs `INDEPENDENT:2, AGREE:1` now). This pass did **not** change Phase2/3 code; Phase3 continues to follow Phase2 relation semantics rather than synthesizing an `AGREE` cluster from all-`INDEPENDENT` inputs.

## 5. Working-tree / abnormal conditions

1. This pass materially fixed the active Phase1 blocker on `9e...` and cleared the exact three-paper rerun back to green.
2. The remaining semantic delta versus accepted proof is upstream of Phase3 clustering code and was only observed in the rerun outputs, not in touched code.

## 6. Rollback note

- Rollback target is the full-working-tree commit created by this pass.
- If the new `9e...` limitation claim or scoped priority narrowing is judged too aggressive, revert this pass and reopen execute for a narrower Phase1 pass.

## 7. Commit record for this pass

- Commit hash: recorded from commit output in this pass final response.
- Commit message source: locked card Group D / current `P1-G03` blocker wording / this git-management card.
- Rollback point: parent of the commit created in this pass.

## 8. Writeback status

Current pass writeback artifacts:

- `docs/cards/2026-03-28-prd-refactor/git-management-v15.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v14.md`

These supersede `git-management-v14.md` / `execute-report-v13.md` for the current execute history.
