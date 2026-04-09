# Documentation Index

## Reading order

1. `README.md`
2. `ENVIRONMENT.md`
3. `AGENTS.md`
4. `docs/module-dependencies.md`
5. `docs/domain-models.md`
6. `docs/logging.md`
7. `docs/validation.md`
8. `docs/api-spec.md`
9. `docs/contracts.md`
10. `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`

## Current execution authority

- Locked card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- Validation bridge: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- Git execution plan: `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`
- Replay sources: `docs/cards/2026-03-30-all-llm-v2-v3-replan/replay-sources-v1.md`
- Regression profile: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/regression-profile.json`

## Repository architecture summary

- Architecture authority: `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- Quality authority: `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- Storage authority: `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- Target runtime SoT: PostgreSQL only
- Current repo reality: legacy file-first runtime still present; G1 DB foundation scaffold exists and G2 run-control/status surfaces now exist, but live DB progress authority is not yet proven in the current environment
- Target phase chain: `Phase0 -> Phase1A -> Phase1B -> Phase1C -> Phase1D -> Phase2 -> Phase3`
- Execute replay boundary: replay for fast regression only, never final acceptance
