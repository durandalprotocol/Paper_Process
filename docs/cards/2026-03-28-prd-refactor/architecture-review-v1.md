# Architecture Review v1 — PRD Refactor Approval

## 0. Review context

| Item | Value |
|------|-------|
| workflow | `feature_change` |
| phase at review time | `feature_arch_review` |
| reviewed scan | `docs/cards/2026-03-28-prd-refactor/architecture-scan-v1.md` |
| reviewed shell card | `docs/cards/2026-03-28-prd-refactor/card-v1.md` |
| product authority | `human_input_doc/architecturePRD.md` |
| quality authority | `human_input_doc/20260328-quality_/20260328-quality.md` |
| historical inputs only | `docs/cards/2026-03-27-quality-reclaim/*`, older L3-era runs/cards |

## 1. Review verdict

`APPROVED FOR DRAFT`

The scan artifacts are sufficient to move into `feature_plan_draft`.

## 2. Confirmed architecture decisions

1. **Selected option**: `Option B — PRD-aligned clean-slate refactor on top of current infra`.
2. **Model architecture**: only `L1` and `L2` are allowed in the target design.
3. **Deletion policy**: all obsolete/conflicting compatibility code must be removed; no compatibility layer is to be preserved.
4. **Phase0 policy**: document cleaning must happen in `L0 / Phase0`.
5. **Prepared document policy**: `text.json + visuals.json -> prepared.md` is the canonical assembly path.
6. **Concurrency policy**: default concurrency target is `32`; every call must have an explicit timeout; transport/network worker scaling may reach `128` when required.
7. **History boundary**: the old quality-reclaim loop and old L3-oriented execution path are diagnostic history only, not implementation authority.

## 3. Explicit delete set for draft/execution planning

The draft plan must treat the following as removal targets instead of compatibility obligations:

- all `L3` runtime/documentation references
- `private-config-bridge`
- old private-config compatibility paths
- chunk-first behavior that only exists to preserve the superseded loop as canonical design
- any obsolete docs/spec text that keeps the old three-layer architecture alive

## 4. Quality authority that must be carried into the locked plan

The draft card and validation targets must explicitly encode the following acceptance gates from `human_input_doc/20260328-quality_/20260328-quality.md`.

### 4.1 Global gates

- end-to-end success rate `>= 99%`
- 3-run core-conclusion consistency `>= 95%`
- final `claims/evidences/entities` must form a closed reference loop with no dangling IDs

### 4.2 Phase0 (`L1`) gates

- paragraph coverage `>= 99.5%`
- paragraph order reconstruction `= 100%`
- character corruption `<= 0.2%`
- statistical-symbol repair accuracy `>= 99%`
- no duplicate/missing paragraphs
- cross-batch schema consistency `= 100%`
- rerun drift `<= 1%`
- figure/table recall `>= 98%`
- key numeric extraction accuracy `>= 95%`
- caption-number binding `>= 99%`
- unit/direction accuracy `>= 97%`

### 4.3 `prepared.md` assembly gates

- tag-structure legality `= 100%`
- content mapping completeness `>= 99.5%`
- cross-object reference success `= 100%`
- token reduction vs raw JSON `>= 30%`
- semantic-equivalence spot-check accuracy `>= 98%`

### 4.4 Phase1 (`L2`) extraction gates

- valid deduped claim ratio `>= 90%`
- claim duplication `<= 5%`
- direction accuracy `>= 95%`
- significance accuracy `>= 95%`
- degraded/undetermined ratio `<= 10%`
- evidence-to-claim binding `>= 98%`
- stance distribution cannot collapse to all-support
- key statistical field completeness `>= 95%`
- traceability back to section/figure/table `>= 98%`
- entity coverage `>= 90%`
- normalization accuracy `>= 95%`
- synonym merge accuracy `>= 95%`

### 4.5 Phase2/3 (`L2`) gates

- cross-evidence conflict recall `>= 90%`
- low-certainty labeling accuracy `>= 95%`
- literature-summary vs structured-output consistency `>= 98%`
- final report auditability `= 100%`

### 4.6 SLA / release gates

- end-to-end single-paper latency: `P50 <= 6 min`, `P95 <= 12 min`
- Phase1 full-paper timeout rate `<= 1%`
- success after automatic retry `>= 99.5%`
- fatal failure requiring human intervention `<= 0.5%`
- release requires all 100% hard gates to pass, other core indicators `>= 95%`, and medical hard-sample pass rate `>= 95%`

## 5. Main-agent quality review notes

1. The scan output is structurally complete and phase-compliant.
2. It correctly centers `human_input_doc/architecturePRD.md` as the sole product authority for architecture.
3. It correctly identifies `L3`, compatibility bridges, and chunk-first canonical flow as superseded targets.
4. It already captures the required doc closure surface: `README / ENVIRONMENT / AGENTS / docs / schemas / code / runs`.
5. The missing piece before lock is not more scan, but a draft plan that converts these approved decisions plus the quality gates into:
   - a formal locked card,
   - `artifacts/validation-targets.json`,
   - `git-management-vN.md`,
   - replay inputs and real-data expectations.

## 6. Required draft-phase carry-forward decisions

The upcoming draft must explicitly encode all of the following as non-optional constraints:

1. `Option B` is final.
2. `L1/L2-only` is final.
3. compatibility deletion is final.
4. `L0 / Phase0` cleaning is final.
5. `prepared.md` assembly is canonical.
6. default concurrency `32`, mandatory timeout, optional network worker `128` is final.
7. the quality document is binding for validation planning and release gating.

## 7. Review conclusion

This architecture review is approved. The correct next phase is `feature_plan_draft`.
