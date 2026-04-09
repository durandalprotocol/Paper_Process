# PRD Alignment Review v2 — scope=scan

## 0. Fresh hard-supervision conclusion

- review_scope: `scan`
- workflow/phase: `feature_change` / `feature_arch_scan`
- card_path: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- default stance: `evidence_insufficient_until_raw_artifacts_checked`
- final alignment_status: `pass_for_feature_arch_review_only`
- can_advance_phase: `true`
- recommended_next_action: `仅进入 feature_arch_review，审核并确认/否决 Option M2；禁止把本次 scan 误读为 draft lock、execute readiness 或 test readiness`

本次结论不是基于旧 audit 结果翻用，而是基于重新直读 control-plane、三份 binding authorities、当前 card 正式 scan 产物，以及底层仓库原始实现证据后给出。`artifacts/prd-audit-result.json` 与旧 review 文档只算过程/监督产物，不能单独证明 scan 通过。

---

## 1. 直接审阅范围

### 1.1 已读 authority / control-plane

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

### 1.2 已读当前 card 正式产物

- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/prd-alignment-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/optimality-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/repo-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/dependency-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/affected-files.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/prd-audit-result.json`

### 1.3 已读原始仓库证据

- `paper_claim_graph/cli.py`
- `paper_claim_graph/run_manifest.py`
- `paper_claim_graph/phase1/extract_evidence.py`
- `paper_claim_graph/phase3/report.py`
- `schemas/phase1-extraction.schema.json`

这些代码 / schema 文件是“当前系统真实长什么样”的原始证据；它们不是 scan 摘要。

---

## 2. PRD 对齐审查

### 2.1 已被 scan 真实证明的 PRD 条目

1. **新 authority stack 已被显式切换为本轮绑定约束**。
   - `card-v1.md` 明确绑定 `architecturePRD-v2.md`、`20260328-quality-v3.md`、`StorgePRD-v1-redacted.md`。
   - `card-v1.md:22` 明确把旧 `2026-03-29-phase0-2-quality-upgrade` 卡降级为 diagnostic history。

2. **scan 确实识别到当前 repo 仍是旧 file-first runtime，而不是伪装成已接近新架构**。
   - `cli.py` 直接编排 `phase0/phase1/phase2/phase3` 文件产物。
   - `run_manifest.py` 直接创建 `runs/<run_id>/papers`、`graph/phase2`、`reports/phase3`、`manifest.json`。

3. **scan 确实识别到 storage authority 已从 file-first 转向 DB-first SoT**。
   - `StorgePRD-v1-redacted.md` 要求 PostgreSQL SoT、DB 驱动 resume、pgvector、JSON snapshot 只读投影。
   - 当前原始实现中看不到 DB repository、migration、pgvector、DB resume。

4. **scan 确实识别到 Phase1 目标已不再是单一 extraction bundle**。
   - `architecturePRD-v2.md` 要求 `1A/1B/1C/1D`。
   - `schemas/phase1-extraction.schema.json` 仍要求单一 `claims/evidences/entities` bundle。

5. **scan 确实识别到 quality-v3 的正式结果面当前缺失**。
   - `20260328-quality-v3.md` 要求 FinalClaims/Evidences/Entities、跨论文关系、置信度、review report、final output。
   - `phase3/report.py` 当前只产 controversy-style report，不构成完整 final output / review report authority。

### 2.2 仍未被 scan 证明、只能留到后续阶段的条目

1. Option M2 的具体切分顺序是否最稳。
2. DB-first + pgvector 实际性能、幂等恢复、snapshot 正确性。
3. quality-v3 在真实非 replay 数据上的正式通过性。
4. FinalClaims/Evidences/Entities/final outputs 的真实质量。

这些未证明项不阻断 `feature_arch_review`，但明确阻断 draft lock / execute / test 结论。

---

## 3. 为什么本次 scan 不是沿用旧卡

### 已证明

- 新卡 authority 已改绑到三份新 human docs。
- scan 主文档持续点名“旧卡仅 diagnostic”。
- scan 推荐方案从旧 file-first scoped upgrade，切到 `DB-first all-LLM multi-stage migration`。
- `repo-map.json`、`dependency-map.json`、`affected-files.json` 都围绕 DB、pgvector、1A/1B/1C/1D、final outputs 展开，而不是旧 `phase0-2 quality upgrade`。

### 仍有缺陷但不构成 scan 失败

- 顶层 `README.md` 与 `docs/contracts.md` 仍保留旧 authority 指针与旧 locked card 指针。
- 因此“新 authority 已生效”当前主要体现在**新 card 产物**中，而不是 repo 顶层 docs 已完成重置。
- 这说明 scan 识别了问题，但 repo 尚未完成 authority reset；该 reset 必须留到 draft/execute。

---

## 4. 关键原始产物判断

### `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`

- why_original_artifact: 这是 `feature_arch_review` 将直接消费的 scan 主体，不是执行后的总结报告。
- downstream_phase_impact: 它直接决定 review 是围绕旧 file-first 补丁还是围绕新 DB-first replan 做决策。
- concrete_defects:
  - 还未细化到 draft 所需 migration sequencing。
  - 还未给出 validation-targets。
  - 还未给出 git-management / cutover 约束。

### `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/repo-map.json`

- why_original_artifact: 这是 scan 对“当前仓库现实”的结构化正式输出。
- downstream_phase_impact: 决定后续是否会低估迁移规模。
- concrete_defects:
  - 统计值缺少命令输出快照支撑。
  - 未把每个 critical gap 绑定到更细粒度接口边界。

### `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/dependency-map.json`

- why_original_artifact: 这是 draft 后续拆边界、排顺序的直接输入。
- downstream_phase_impact: 若依赖判断错，draft 会错误复用现有 phase1 逻辑。
- concrete_defects:
  - 仍停留模块族级别。
  - 尚未落到 DB repository / snapshot / vector 层接口边界。

### `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/affected-files.json`

- why_original_artifact: 这是 scan 对未来变更面正式定边界的结果本体。
- downstream_phase_impact: 直接影响 draft 范围和后续 git 分组。
- concrete_defects:
  - 仍未形成提交分组与回退点。
  - 部分新增路径仍是 indicative，不是最终接口定案。

### `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`

- why_original_artifact: 这是 human authorities 的机器可消费正式转译面。
- downstream_phase_impact: draft/execute/test 若引用错 contract，会整体偏航。
- concrete_defects:
  - 未显式区分 scan / draft / execute / test 阶段 gate 字段。
  - `human_review_status` 仍未知。

### `paper_claim_graph/cli.py`

- why_original_artifact: 这是当前运行链路的原始实现，不是文档摘要。
- downstream_phase_impact: 它证明 scan 对“当前 repo 仍是 file-first orchestrator”的判断是否属实。
- concrete_defects:
  - 当前编排直接围绕文件产物。
  - 看不到 DB-first orchestration 与 1A/1B/1C/1D 切分。

### `paper_claim_graph/run_manifest.py`

- why_original_artifact: 这是当前 runtime authority 的真实落地点。
- downstream_phase_impact: 直接证明当前 SoT 仍在 `runs/`，而不是 PostgreSQL。
- concrete_defects:
  - workspace 和 manifest 都以文件系统为主。
  - 看不到 DB resume / phase status authority。

### `paper_claim_graph/phase1/extract_evidence.py`

- why_original_artifact: 这是当前 evidence 生成逻辑本体。
- downstream_phase_impact: 直接影响是否能接受 scan 关于“当前 evidence 不符合 quality-v3 完备闭环”的判断。
- concrete_defects:
  - evidence 基于当前 claim/chunk 派生。
  - 无法证明每个 FinalClaim 的全部 evidence 完备性。

### `paper_claim_graph/phase3/report.py`

- why_original_artifact: 这是当前 phase3 报告面的原始实现。
- downstream_phase_impact: 证明当前 phase3 是否已覆盖 review_report / final_output。
- concrete_defects:
  - 聚焦 controversy summary。
  - 未形成 quality-v3 所需 review report / final output 正式面。

---

## 5. 阻断问题 / 非阻断问题 / 缺失证据

### blocking issues（针对更后阶段）

以下问题阻断 draft lock、execute、test，但**不阻断** `feature_arch_review`：

1. 顶层 docs 仍指向旧 authority stack。
2. 尚无 draft 级 migration sequencing、validation targets、git strategy。
3. 尚无任何 DB-first / pgvector / snapshot / resume 执行证据。
4. 尚无 FinalClaims/Evidences/Entities/final outputs 的真实结果本体。

### non-blocking issues（对 scan -> review）

1. 统计类 scan artifacts 缺少原始命令快照。
2. contract 的阶段性 gates 还不够结构化。
3. dependency/affected-files 仍未细化到接口级。

### missing evidence

1. feature_arch_review 对 `selected_option` 的正式确认。
2. draft 级 validation-targets。
3. execute 级 DB schema / repository / vector substrate 原始产物。
4. test 级非 replay 真实数据验收证据。

---

## 6. 最终判断

**PRD 对齐结论：通过，但仅限 scan scope。**

这次通过的含义只是：scan 已经以新 authority stack 为绑定来源，且用原始仓库证据证明“当前 repo 与新 authority 存在实质架构差距”，因此足以支持下一步进入 `feature_arch_review`。

这次通过**不**代表：

- 已完成 draft
- 已锁定计划
- 已具备 execute readiness
- 已具备 test readiness
- 已证明最终结果对齐 quality-v3
