# PRD Alignment Review v3 — scope=scan

## 0. Fresh hard-supervision conclusion

- review_scope: `scan`
- workflow/phase: `feature_change` / `feature_arch_scan`
- card_path: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- default stance: `evidence_insufficient_until_raw_artifacts_checked`
- final alignment_status: `pass_for_feature_arch_review_only`
- can_advance_phase: `true`
- scan-transition-blockers: `none`
- recommended_next_action: `仅进入 feature_arch_review，审核并确认/否决 Option M2；禁止把本次 scan 误读为 draft lock、execute readiness 或 test readiness`

本次 reopen 的目标不是放松标准，而是把 phase-advance 语义与 transition guard 对齐：`blocking_issues` 现在只保留**scan -> feature_arch_review** 的真实阻断项。经过重新阅读当前 scan 产物与原始仓库证据，我仍维持原判断：scan 可推进到 `feature_arch_review`，但绝不支持更后阶段。

---

## 1. 重新直读范围

### 1.1 control-plane / authority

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

### 1.2 当前 scan 正式产物

- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/prd-alignment-review-v2.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/optimality-review-v2.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/repo-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/dependency-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/affected-files.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/prd-audit-result.json`

### 1.3 原始仓库证据

- `paper_claim_graph/cli.py`
- `paper_claim_graph/run_manifest.py`
- `paper_claim_graph/phase1/extract_evidence.py`
- `paper_claim_graph/phase3/report.py`
- `schemas/phase1-extraction.schema.json`

---

## 2. 对 scan-transition 的重新判定

### 2.1 已被重新确认、足以支持 `feature_arch_review` 的事实

1. 新卡确实绑定三份新 human authorities，而不是延用旧卡为 binding architecture。
2. `architecture-scan-v1.md` 确实围绕新 authority stack 识别 repo 现实差距，而不是复述旧 `phase0-2 quality upgrade`。
3. 原始实现证据确实支撑 scan 的关键判断：
   - 当前 runtime 仍是 file-first
   - 当前 SoT 仍在 `runs/` / `manifest.json`
   - 当前 phase1 仍是单 bundle
   - 当前 phase3 不具备 quality-v3 要求的完整结果面
4. `card-v1.md` 已清楚写明 scan shell 边界：只为 `feature_arch_review` 提供输入，不构成 plan lock。
5. 推荐方向 `Option M2` 在 scan 范围内仍然是最可辩护的方案。

### 2.2 对 `scan -> feature_arch_review` 而言，什么才算 blocking issue

只有以下情况才应阻断本次 phase transition：

- scan 没有绑定正确 authority stack
- scan 没有证明当前 repo 现实与 authority 目标的关键差距
- scan 没有形成可供 review 消费的正式产物
- 推荐方案结论与原始证据明显冲突

经重新审阅，本次并不存在上述阻断项。

---

## 3. 仍然存在、但只能归为 later-phase deficits 的问题

以下问题仍然严重，但它们阻断的是 **draft / execute / test**，而不是 **scan -> feature_arch_review**：

1. 顶层 docs 仍未完成 authority reset。
2. 尚无 draft 级 migration sequencing。
3. 尚无 validation-targets / git-management。
4. 尚无 PostgreSQL / pgvector / snapshot inversion / DB resume 的执行证据。
5. 尚无 FinalClaims/Evidences/Entities/review_report/final_output 原始结果本体。
6. 尚无非 replay 真实数据下的 quality-v3 验收证据。

这些问题必须在 `non_blocking_issues` / `missing_evidence` 中显式保留，不能被淡化，也不能被解释成“已经就绪”。

---

## 4. 关键原始产物判断（保持高怀疑）

### `architecture-scan-v1.md`

- why_original_artifact: 这是 `feature_arch_review` 将直接审阅的 scan 主文档。
- downstream_phase_impact: 若它错误，review 会在错误架构基线之上决策。
- concrete_defects:
  - 还未细化 draft 级 migration sequencing。
  - 还未给出 validation-targets 与 git strategy。
  - 还未定义 cutover 细则。

### `card-v1.md`

- why_original_artifact: 这是当前 workflow 实例的正式 card shell，不是会话摘要。
- downstream_phase_impact: 它界定这是否真的是一个新的 authority-bound replan。
- concrete_defects:
  - 仍只是 scan shell。
  - `selected_option` 尚未 review-confirmed。

### `repo-map.json` / `dependency-map.json` / `affected-files.json`

- why_original_artifact: 这些是 scan 给 review/draft 的正式结构化输入。
- downstream_phase_impact: 它们直接影响后续是否低估迁移规模与边界。
- concrete_defects:
  - 统计缺少命令输出快照。
  - 依赖与接口边界尚未细化到 draft 级。
  - 仍无 commit grouping / rollback checkpoints。

### `cli.py` / `run_manifest.py` / `extract_evidence.py` / `report.py` / `phase1-extraction.schema.json`

- why_original_artifact: 它们是当前 repo 实现现实的原始证据，不是 scan 自我陈述。
- downstream_phase_impact: 它们证明 scan 对 file-first、single-bundle、缺 final-output surface 的判断是否真实。
- concrete_defects:
  - 当前 orchestrator 与 runtime authority 仍是文件系统中心。
  - 当前 phase1/phase3 contracts 明显弱于新 authority。
  - 这些缺陷阻断后续实现阶段 readiness，但不否定 scan 对差距的识别本身。

---

## 5. 结论

**PRD 对齐结论：通过，但仅限 scan -> feature_arch_review。**

这表示：

- scan 已形成足够可信的 review 输入
- review 可以据此确认或否决 `Option M2`

这不表示：

- draft 已完成
- 计划已锁定
- execute 可开始
- test 可开始
- 最终结果已对齐 quality-v3
