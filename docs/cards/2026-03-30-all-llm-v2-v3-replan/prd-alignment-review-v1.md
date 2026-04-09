# PRD Alignment Review v1 — scope=scan

## 0. 审查结论

- review_scope: `scan`
- card_path: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- phase: `feature_arch_scan`
- recommended_option_under_review: `Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- alignment_status: `pass_for_scan_only`
- can_advance_phase: `true`
- recommended_next_action: `进入 feature_arch_review，并只讨论架构选型与 review；不得误读为 plan_locked / execute 就绪`

默认结论应为“证据不足、禁止推进”。本次之所以翻转为 **scan scope 可推进**，是因为我已直接读取 binding PRD/authority、当前正式 scan 产物，以及若干底层原始代码/契约文件；这些原始证据足以证明：当前 scan 已经准确识别“新 authority stack 使架构从 file-first materially 转向 DB-first all-LLM multi-stage”，且已把该判断沉淀为正式 scan 主产物。

---

## 1. 已直接读取的 authority

- `.opencode/runtime/current-phase.json`
- `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/workflows.md`
- `docs/contracts.md`

## 2. 已直接读取的当前 card 正式产物

- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/optimality-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/repo-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/dependency-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/affected-files.json`

## 3. 已直接读取的底层原始仓库证据（非只看 scan 报告）

- `paper_claim_graph/cli.py`
- `paper_claim_graph/run_manifest.py`
- `paper_claim_graph/phase1/extract_evidence.py`
- `paper_claim_graph/phase3/report.py`
- `schemas/phase1-extraction.schema.json`

这些文件是当前 repo 架构现实的原始证据，不是本次 scan 过程的摘要。它们直接决定 scan 是否真的识别了 repo 现状，而不是只在文档里宣称有差距。

## 4. PRD 对齐审查

### 4.1 已被 scan 真实证明的条目

1. **authority 已切换**：scan 明确把三份 human docs + human-acceptance-contract 设为 binding sources，而不是继续以旧 card/旧 README 为最高 authority。
2. **architecturePRD-v2 的阶段重排被真实识别**：scan 已识别当前 repo 仍是 `phase0/1/2/3` 与 file artifacts 主导，而目标要求 `phase0 -> 1A -> 1B -> 1C -> 1D -> 2 -> 3`。
3. **StorgePRD-v1 的 DB-first SoT 被真实识别**：scan 已识别当前 `run_manifest.py` 和 `runs/<run_id>` 仍把文件系统当权威，且 repo 内不存在 PostgreSQL SoT / pgvector / DB resume substrate。
4. **quality-v3 的 final-result contract 被真实识别**：scan 已识别当前 `schemas/phase1-extraction.schema.json` 仍围绕单一 extraction bundle，`phase3/report.py` 也只覆盖 controversy report，不具备 `FinalClaims/Evidences/Entities/review_report/final_output` 全套正式面。
5. **不是旧 workflow 的延续**：scan 明确把 `2026-03-29-phase0-2-quality-upgrade` 降为 diagnostic history，符合 caller 的“new workflow instance”约束。

### 4.2 只是被合理主张、尚未由 scan 证明的条目

1. M2 的实际 execute 切分是否最平衡。
2. pgvector 方案的真实性能、召回质量与幂等恢复质量。
3. quality-v3 在真实非 replay 数据上的最终通过性。
4. dual-write / snapshot cutover 的最终细化策略。

这些未证明项 **不构成 scan 阶段阻断**，但会在 draft / execute / test 变成强约束。

## 5. 最终原始结果本体审查（scan 版）

### 原始产物 1：`architecture-scan-v1.md`

- 为什么它是原始产物本体：对 `feature_arch_review` 来说，这不是旁注，而是 review 将直接消费的 scan 主文档。
- 对下游的影响：若该文件未正确识别 authority stack、候选方案和 repo gap，后续 `feature_arch_review` 会在错误架构前提上决策。
- 本次判断：**足够支撑 scan -> feature_arch_review**。
- 仍存缺陷：尚未把 M2 细化到 draft 级别的 transitional cutover、validation-targets、git strategy；但这些不属于 scan 必须完成的原始结果。

### 原始产物 2：`artifacts/repo-map.json`

- 为什么它是原始产物本体：这是 scan 对仓库结构和当前 runtime authority 的正式结构化输出，不是会话摘要。
- 对下游的影响：review/draft 会据此判断 repo 是否还能局部补丁，还是必须做架构级迁移。
- 本次判断：**足够**。其中 `current_architecture.runtime_authority=filesystem-first under runs/<run_id>` 与代码原件相符。
- 仍存缺陷：未给出扫描命令输出快照或样本路径清单，导致统计值可审计性略弱，但不至于阻断 scan。

### 原始产物 3：`artifacts/dependency-map.json`

- 为什么它是原始产物本体：draft 阶段会直接依赖它拆依赖、定边界、排序实施面。
- 对下游的影响：若依赖图错误，draft 会错误评估可复用边界和主重构点。
- 本次判断：**足够**。与 `cli.py`、`run_manifest.py`、`phase1/*` 当前结构基本一致。
- 仍存缺陷：尚未把 DB repository 成为新 root dependency 后的子模块接口边界细到 class/function 级。

### 原始产物 4：`artifacts/affected-files.json`

- 为什么它是原始产物本体：这是 scan 对未来变更触点的正式边界定义，后续 draft/git strategy 会直接消费。
- 对下游的影响：若触点遗漏，会导致 draft 错误低估 docs、schema、runner、phase1 重构面。
- 本次判断：**足够**。已覆盖 docs reset、DB foundation、runner cutover、phase0/1/2/3、schema/validation。
- 仍存缺陷：未把提交分组与风险回退点落成 git-management；但这是 draft 责任，不是 scan 缺口。

### 原始产物 5：`artifacts/human-acceptance-contract.json`

- 为什么它是原始产物本体：这是人类 authority 的机器可消费转译面，后续 draft/execute/test 都会以此检查 hard gates。
- 对下游的影响：若该 contract 转译失真，后续所有“对齐 PRD”判断都会偏航。
- 本次判断：**足够**。hard gates 与三份 human docs 主旨一致。
- 仍存缺陷：尚未加入 scan-scope 专属 gate 字段来区分“scan 可推进”与“draft/execution readiness”。当前只能靠正文解释。

## 6. 结论

**PRD 对齐结论：通过（仅限 scan scope）。**

允许推进的原因不是“代码已经对齐 PRD”，而是“scan 已足够准确、可审计地识别当前 repo 与新 authority 的结构性差距，并给出当前阶段可辩护的推荐方向”。

## 7. can_advance_phase

`can_advance_phase=true`

仅表示：当前 scan 产物足以进入 `feature_arch_review`。**不表示** plan_locked、draft 完成、execute readiness、test readiness。
