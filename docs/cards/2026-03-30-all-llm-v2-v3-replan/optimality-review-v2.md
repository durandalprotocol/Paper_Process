# Optimality Review v2 — scope=scan

## 0. Fresh hard-supervision conclusion

- review_scope: `scan`
- recommended_option_under_review: `Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- optimality_status: `recommended_option_is_optimal_for_scan_scope`
- can_advance_phase: `true`
- boundary: `只允许支撑 feature_arch_review；不支撑 plan lock / execute / test`

---

## 1. 审查标准

在 scan 阶段，“最优实现”不是指代码已经最优，而是：**推荐方案是否在当前证据下最准确地承认 authority 变化、又不过度扩大实施范围。**

---

## 2. 为什么 M1 不是最优

`Option M1` 把问题视为 file-first pipeline 的增量补丁，但原始证据显示这会低估以下硬差异：

- `run_manifest.py` 仍把 `runs/` 当 runtime authority
- `cli.py` 仍是 phase0/1/2/3 文件编排
- `schemas/phase1-extraction.schema.json` 仍是单 bundle
- `phase3/report.py` 没有 review_report / final_output surface

所以 M1 不是“保守稳妥”，而是**错误降级架构 delta**。

---

## 3. 为什么 M3 不是最优

`Option M3` 会承认架构差异，但会过度放弃当前可复用资产：

- CLI 入口壳
- logs / validators
- 真实 corpus 与历史 runs
- docs-first / card-first workflow discipline

scan 证据没有证明必须 clean-slate 才能落地，因此 M3 在 scan 阶段属于过度激进。

---

## 4. 为什么 M2 是 scan 阶段最优

`Option M2` 同时满足两点：

1. **承认真实架构重排**：DB-first、pgvector、1A/1B/1C/1D、FinalClaims/review_report/final_output 都不是小修补。
2. **承认仓库现实**：当前 repo 仍有可复用的 operator shell、validator、logs、corpus、workflow discipline。

因此 M2 既不是掩盖差距，也不是无边界推倒重来；它是 scan 阶段最可辩护的推荐方案。

---

## 5. 关键原始证据如何支撑该最优性

### `paper_claim_graph/cli.py`

- why_original_artifact: 当前 orchestration 本体。
- downstream_phase_impact: 证明“仅做局部补丁”会被旧 orchestrator 结构拖住。
- concrete_defects:
  - 直接绑定文件产物。
  - 无 DB-first subphase orchestration。

### `paper_claim_graph/run_manifest.py`

- why_original_artifact: 当前运行权威实现本体。
- downstream_phase_impact: 证明 storage authority 不是局部适配可解决的小问题。
- concrete_defects:
  - manifest/workspace 仍是主权威。
  - 无 DB status/resume。

### `schemas/phase1-extraction.schema.json`

- why_original_artifact: 当前 phase1 合同本体。
- downstream_phase_impact: 证明 Phase1 不是只补字段，而是要重拆阶段边界。
- concrete_defects:
  - 单 bundle。
  - 无 Raw/Merged/Final claim families。

### `paper_claim_graph/phase3/report.py`

- why_original_artifact: 当前 phase3 报告实现本体。
- downstream_phase_impact: 证明当前 phase3 不足以直接延伸到 quality-v3 final outputs。
- concrete_defects:
  - 仅 controversy summary。
  - 无 review_report / final_output authority surface。

### `architecture-scan-v1.md`

- why_original_artifact: 这是 feature_arch_review 会直接审批的 scan 主结果。
- downstream_phase_impact: 它决定 review 是否会误选 M1 或过度跳到 M3。
- concrete_defects:
  - 尚未把 M2 展开为 draft 级切分与 cutover 约束。
  - 尚未证明 M2 在真实运行中的性能与复杂度。

---

## 6. 当前仍不能宣称的内容

即使 M2 是 scan 阶段最优，也仍**不能**宣称：

- draft 已完成
- migration slicing 已定案
- execute 计划已安全
- DB/pgvector 方案已在真实环境验证
- quality-v3 最终结果可以通过

---

## 7. 最终判断

**最优实现结论：M2 通过，但仅限 scan scope。**

它足以支持 `feature_arch_review` 讨论“是否采用该方向”；它不足以支持任何更后阶段的 readiness 结论。
