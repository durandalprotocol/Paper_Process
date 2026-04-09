# Contract Boundaries

## Contract layers

1. Architecture authority: `human_input_doc/20260328-quality_/architecturePRD-v2.md`
2. Quality authority: `human_input_doc/20260328-quality_/20260328-quality-v3.md`
3. Storage authority: `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
4. Workflow authority: `AGENTS.md` + `.opencode/runtime/current-phase.json`
5. Card authority: current locked card directory
6. Replay authority: replay plan / replay sources / regression profile bound to the current card
7. Schema authority: `schemas/*.json` + `validators.py`
8. Runtime behavior: `paper_claim_graph/*`

## Current locked execution authority

- Locked execute authority: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- Validation bridge: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- Acceptance contract: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- Replay plan: `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-plan-v1.md`
- Regression profile: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/regression-profile.json`

This authority stack binds the repository to Option M2 and explicitly forbids reading the older 2026-03-29 file-first quality-upgrade card as the current execution authority.

## Non-negotiable rules

- Only the latest `PLAN_LOCKED=true` card may drive execute/test.
- Only real-source replay assets may drive execute fast regression.
- Replay may not replace non-replay formal testing.
- Target runtime source of truth is PostgreSQL only; `runs/` JSON is snapshot-only.
- Target phase chain is `Phase0 -> Phase1A -> Phase1B -> Phase1C -> Phase1D -> Phase2 -> Phase3`.
- `final_claims`, `final_evidences`, `final_entities`, `cross_paper_relations`, `comparison_matrix`, `controversy_report`, `review_report`, and `final_output` are required target result surfaces.
- Replay may not be used to claim PostgreSQL readiness, pgvector readiness, or final-output readiness.
- G1 DB foundation artifacts may exist in-repo before live DB cutover; their presence only proves scaffold truthfulness, not production readiness.
- G2 run-control artifacts may distinguish `db_progress` from `legacy_manifest`, but they still must not claim live DB authority when the environment is unconfigured or unreachable.
- G3 Phase0 artifacts may write current-scope phase0 payloads into `phase0.*` and project per-paper snapshots back to `runs/`, but they still must not claim DB-projected proof unless the snapshot is actually readable from PostgreSQL.

## Docs-first rule

Before code changes land, README / AGENTS / ENVIRONMENT / docs must already describe:

- architecture / quality / storage authority
- current locked card and acceptance contract
- DB-first target architecture and snapshot-only role of `runs/`
- explicit timeout policy
- replay vs formal-test boundary

## Truthfulness boundary

- Current repo code remains legacy file-first implementation evidence.
- Docs may point to the new target authority immediately, but must not claim the migration is already implemented.
- New `migrations/*` and `paper_claim_graph/db/*` files must be described as foundation scaffolding until runner and phase writes truly use them.
- `run-create` / `run-status` / `run-resume-plan` may expose the cutover skeleton now, but DB-progress mode is only truthful when `meta.runs` / `meta.run_papers` are actually readable or writable.
- `phase0` / `phase0-status` may expose current-scope DB-first Phase0 surfaces now, but DB-projected Phase0 proof is only truthful when `phase0.*` rows and matching `meta.run_snapshots` entries are actually readable.

## Execute / test split

### Execute

- small related change set
- minimal relevant real regression
- full working tree commit
- git-management update

### Test

- non-replay real data only
- formal quality and release-gate conclusions
- no replay result promoted to final verdict
