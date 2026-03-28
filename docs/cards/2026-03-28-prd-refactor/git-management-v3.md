# Git Management v3 — PRD Refactor Execute Log

## 0. Card validation

| Item | Result | Notes |
|---|---|---|
| card exists | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| card is latest | pass | latest card remains `card-v2.md` |
| `PLAN_LOCKED=true` | pass | locked in card §12-13 |
| validation targets exists | pass | `artifacts/validation-targets.json` |
| latest git-management exists | pass | upgraded from `git-management-v2.md` to this file |

## 1. Execute grouping result

| Group | Status | Notes |
|---|---|---|
| A | completed | authority/docs reset committed |
| B | completed | L1/L2 runtime surface + provider-summary committed |
| C | completed | canonical `text.json` / `visuals.json` / `prepared.md` path landed |
| D | completed | canonical `extraction.json` path landed |
| E | completed | phase2/3 L2-only normalization landed |
| F | narrowed | schema/logging/manifest closure is in place; previous 10-paper `P0-G05` blocker is no longer reproducing on current head |
| G | completed | phase0 gate hardening removed title-like / metadata short chunks from blocker papers and restored 10-paper phase0 pass |
| H | completed with acceptance follow-up pending | phase1 outcome-focused extraction now captures outcome-level stats/entities on the target Cochrane sample, but 22/25 human-review acceptance is not yet formally re-scored by primary-agent test review |

## 2. Commit log already on branch

### Commit 1
- Group: A
- Summary before commit:
  - reset README / AGENTS / ENVIRONMENT / docs to PRD/quality authority
  - register locked card, replay assets, validation targets, and quality authority docs in repo
  - remove obsolete quality-reclaim authority docs from the active implementation surface
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`
- Result: pass
- Commit hash: `ceae8f7`
- Commit message: `docs(prd-refactor): reset authority docs to the locked PRD pipeline`
- Rollback point: docs authority reset complete; runtime not yet switched to canonical contracts

### Commit 2
- Group: B
- Summary before commit:
  - restrict runtime routing to L1/L2 + OCR/embedding surface
  - add `provider-summary` CLI entry
  - wire explicit live-call control telemetry into runtime surface
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary`
- Result: pass
- Commit hash: `838b8a6`
- Commit message: `refactor(prd-refactor): lock runtime to L1/L2 routing and explicit live-call controls`
- Rollback point: provider routing and CLI surface fixed; canonical artifacts not yet switched

### Commit 3
- Group: C/D/E
- Summary before commit:
  - replace phase0 canonical outputs with `text.json`, `visuals.json`, `prepared.md`
  - replace phase1 canonical output with `extraction.json`
  - update manifest/validators/schemas/logging and remove L3-only downstream routing
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --phase1-timeout-sec 120`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --relation-timeout-sec 90 --feedback-timeout-sec 90`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id d4061fd9-6599-4bb3-afc8-ded9d1cd98e2 --report-timeout-sec 90`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`
- Result: mixed-to-pass
- Commit hash: `a9bcd50`
- Commit message: `feat(prd-refactor): align runtime with canonical prepared and extraction contracts`
- Rollback point: canonical runtime contracts + 3-paper structural path working; 10-paper gate still unresolved at that time

### Commit 4
- Group: bookkeeping
- Summary before commit:
  - write execute-report-v1 and git-management-v2 with initial execute-stage trail
  - record rollback points and known 10-paper blocker state
- Validation commands:
  - `git log --oneline -5`
  - `git status --short`
- Result: pass
- Commit hash: `314df35`
- Commit message: `docs(prd-refactor): record execute outcomes and rollback points`
- Rollback point: execute bookkeeping recorded through the initial 10-paper blocker state

### Commit 5
- Group: repo hygiene outside locked scope
- Summary before commit:
  - restore historical authority docs outside the locked execute scope
  - prevent accidental loss of non-authority history files
- Validation commands:
  - `git show --stat --oneline bd4310f`
  - `git status --short`
- Result: pass
- Commit hash: `bd4310f`
- Commit message: `fix(prd-refactor): restore authority history docs outside execute scope`
- Rollback point: historical human-review/LLM-rules files restored without changing locked implementation scope

### Commit 6
- Group: G
- Summary before commit:
  - harden phase0 section filtering against title-like headings, declarations, open-access/publisher-note metadata, and consent-only short chunks
  - add current phase1 human-review authority docs and synchronize the checklist threshold to the user-authoritative `22 / 25`
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
- Result: pass
- Commit hash: `73960b0`
- Commit message: `fix(prd-refactor): harden phase0 section filtering and add phase1 review authority docs`
- Rollback point: latest phase0 blocker is narrowed from real 10-paper `P0-G05` to phase1 acceptance-quality follow-up; authority docs are present in-repo

### Commit 7
- Group: H
- Summary before commit:
  - promote outcome headings into phase0 results classification so Phase1 can reach the real outcome sections instead of metadata-heavy abstractions
  - expand phase1 stat extraction, reject summary-of-findings/search-result noise, and surface intervention/outcome/population entities from the improved claims
  - keep 10-paper phase0 pass while improving the target single-paper Cochrane extraction quality
- Validation commands:
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 5e48a7a9-3f0a-44b6-87e3-0e745acdfc65 --chunk-concurrency-limit-per-paper 2 --global-llm-call-limit 2 --phase1-timeout-sec 120`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
- Result: pass
- Commit hash: `de02021`
- Commit message: `fix(prd-refactor): widen phase1 extraction toward outcome-level stats and entities`
- Rollback point: phase0 still clears the 10-paper gate, and the target phase1 sample now extracts outcome-level stats/entities with zero degraded claims

## 3. Real regression record for the current focused pass

| Command | Result | Notes |
|---|---|---|
| `pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls ".venv/Scripts/python.exe"; else printf "未找到虚拟环境 Python\n"; fi && printf "VIRTUAL_ENV=%s\n" "$VIRTUAL_ENV"` | pass | working dir and explicit-venv discipline confirmed |
| `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | pass | run before both new code commits |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | confirms the former 10-paper blocker paper no longer trips `P0-G05` |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | current head runs `6fc96d5b-9cc9-40aa-8948-0decb927c985` and `555783aa-a8f9-44d0-9fc1-ab4c2b95f240` both end with `invalid_run=false` and zero phase0 gate failures |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | pass | final quality-target run_id=`5e48a7a9-3f0a-44b6-87e3-0e745acdfc65` |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 55c632f0-4827-470c-8e36-a5e0e639706b --phase1-timeout-sec 120` | fail | first post-refactor attempt surfaced a new single-paper `P0-G05` short-chunk regression on `self-reported measures`; fixed before commit |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 5e48a7a9-3f0a-44b6-87e3-0e745acdfc65 --chunk-concurrency-limit-per-paper 2 --global-llm-call-limit 2 --phase1-timeout-sec 120` | pass | final target run writes `claim_count=19`, `entity_count=11`, `degraded_count=0`, `with_stats_count=13` |

## 4. Current blocker / abnormal conditions

1. The earlier 10-paper real blocker `P0-G05` is **currently resolved on head** for the real 10-paper phase0 command; two fresh runs no longer reproduce `invalid_run=true`.
2. The target phase1 paper quality is materially improved, but the repository still lacks a formal human-review re-score that proves `>= 22 / 25`; that remains a primary-agent review / later test concern rather than a replay claim.
3. Some OCR figure calls on larger batches still show rate-limit safe-failure warnings, but those papers remained schema-valid and did not re-trigger `P0-G05`.

## 5. Working tree state before artifact writeback commit

- Before writing `git-management-v3.md` / `execute-report-v2.md`, the repository was clean after `de02021`.
- This file records all execute commits through `de02021` so the latest execute bookkeeping now includes every actual code-side commit after `314df35`.

## 6. Conclusion

Current execute bookkeeping is reconciled through the latest blocker-focused code commit:

- real 10-paper `P0-G05` is no longer reproducing on head;
- target phase1 extraction now captures the major cardiovascular outcome claims with stats/entities instead of degraded metadata claims;
- latest remaining uncertainty is **acceptance-level human-review proof**, not the original phase0 gate blocker.
