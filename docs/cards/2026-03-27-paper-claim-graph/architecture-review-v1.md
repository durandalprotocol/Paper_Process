# Architecture Review v1 — Paper Claim Graph

## 1. Review Outcome

- Review status: `approved`
- Reviewer source: `user confirmed in chat: 同意`
- Review date: `2026-03-27`
- Current phase at review time: `feature_arch_review`

## 2. Selected Architecture

- `selected_option=Artifact-First Batch Pipeline`
- Core direction: use a staged batch pipeline with typed artifacts, a unified CLI, run manifests, and `runs/<run_id>/` as the canonical runtime output root.

## 3. Scope Decision

- Implementation target remains the paper claim graph workflow described in `human_input_doc/architecturePRD.md`.
- MVP corpus scope for execution planning: **start with the 10 papers currently present in `paper-assets/`**.
- Design constraint: architecture and contracts must remain extensible to **15+ papers** without reworking core module boundaries.

## 4. Constraints Confirmed In Review

1. `human_input_doc/OCR.txt` and `human_input_doc/LLM_rules.txt` contain plaintext provider credentials and private endpoints.
2. Real secrets must **not** be copied into repo code, docs, cards, artifacts, or committed config files.
3. Provider configuration must be modeled through sanitized environment/private-config structure only.
4. Current repository is still a template baseline; business CLI, Phase0~3 modules, runtime manifests, and feature schemas must be added in later phases.
5. `PLAN_LOCKED=false` at this stage; replay / execute / test remain disallowed until draft locking is complete.

## 5. Accepted Risks For Draft Planning

1. Corpus gap: requested 15 papers vs currently available 10 papers.
2. Dependency gap: `requirements.txt` currently only contains `jsonschema`.
3. Contract gap: missing Phase0~3 schemas, graph/report schemas, and run manifest schema.
4. Runtime gap: missing real CLI entrypoints and orchestration.

These are accepted as planning inputs and must be explicitly addressed in the draft card.

## 6. Required Draft Planning Outcomes

The next `feature_plan_draft` output must explicitly include:

1. Formal execution plan based on `Artifact-First Batch Pipeline`.
2. Documentation closure for `README.md`, `ENVIRONMENT.md`, `AGENTS.md`, and relevant `docs/*`.
3. Safe provider configuration plan with no plaintext secrets.
4. New schema plan for Phase0, Phase1, Phase2, Phase3, and run manifests.
5. Real command validation plan for single-paper and multi-paper runs.
6. `artifacts/validation-targets.json` as the execute/test bridge artifact.
7. Replay build inputs, real-source requirements, and boundaries for what final non-replay test must still verify.

## 7. Next Step

- Approved transition: `feature_plan_draft`
- `architecture_selected=true`
- `selected_option=Artifact-First Batch Pipeline`
- Execute is still forbidden until the draft plan is locked.
