# Contract Boundaries

## Contract layers

1. Product authority: `human_input_doc/architecturePRD.md`
2. Quality authority: `human_input_doc/20260328-quality_/20260328-quality.md`
3. Workflow authority: `AGENTS.md` + `.opencode/runtime/current-phase.json`
4. Card authority: current locked card directory
5. Replay authority: replay plan / replay sources / regression profile bound to the current card
6. Schema authority: `schemas/*.json` + `validators.py`
7. Runtime behavior: `paper_claim_graph/*`

## Non-negotiable rules

- Only the latest `PLAN_LOCKED=true` card may drive execute/test.
- Only real-source replay assets may drive execute fast regression.
- Replay may not replace non-replay formal testing.
- Canonical runtime path is `text.json + visuals.json -> prepared.md -> extraction.json -> phase2/phase3 outputs`.
- `L3` and compatibility paths are not authority surfaces.

## Docs-first rule

Before code changes land, README / AGENTS / ENVIRONMENT / docs must already describe:

- product authority
- quality authority
- L1/L2-only architecture
- explicit timeout policy
- concurrency target 32 / network worker 128 rule
- replay vs formal-test boundary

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
