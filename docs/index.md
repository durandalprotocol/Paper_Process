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
10. `docs/cards/2026-03-28-prd-refactor/card-v2.md`

## Current execution authority

- Locked card: `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- Validation bridge: `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- Git execution plan: `docs/cards/2026-03-28-prd-refactor/git-management-v1.md`
- Replay sources: `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- Regression profile: `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`

## Repository architecture summary

- Product authority: `human_input_doc/architecturePRD.md`
- Quality authority: `human_input_doc/20260328-quality_/20260328-quality.md`
- Allowed model layers: `L1`, `L2`
- Removed surfaces: `L3`, compatibility paths, chunk-first canonical authority
- Canonical Phase0 path: `text.json + visuals.json -> prepared.md`
- Canonical Phase1 path: `extraction.json`
- Execute replay boundary: replay for fast regression only, never final acceptance
