# Optimality Review v3 — scope=scan

## 0. Fresh hard-supervision conclusion

- review_scope: `scan`
- recommended_option_under_review: `Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- optimality_status: `recommended_option_is_optimal_for_scan_scope`
- can_advance_phase: `true`
- scan-transition-blockers: `none`
- boundary: `只允许支撑 feature_arch_review；不支撑 draft lock / execute / test`

---

## 1. reopen 后的语义校正

本次重写不改变 substantive judgement，只修正 phase-advance 语义：

- `M2` 仍是 scan 范围内最优推荐
- 后续阶段缺口仍然存在且很重
- 但这些缺口不应被写成 `scan -> feature_arch_review` 的 `blocking_issues`

---

## 2. 为什么 M2 仍然成立

### M1 仍然不是最优

因为原始证据仍显示问题不是“小修补”：

- `run_manifest.py` 仍把 `runs/` 当主权威
- `cli.py` 仍按 file-first phase0/1/2/3 编排
- `schemas/phase1-extraction.schema.json` 仍是单 bundle
- `phase3/report.py` 仍无 review_report / final_output surface

### M3 仍然不是最优

因为 scan 证据仍未证明必须 clean-slate 才能推进；现有 repo 仍存在可复用 operator shell、validators、logs、corpus、workflow discipline。

### M2 仍是最优

因为它同时：

1. 承认 architecture delta 是实质性的；
2. 承认 repo 资产仍应被审慎复用；
3. 最适合进入下一步 `feature_arch_review` 做正式架构确认。

---

## 3. 仍不能被误解的边界

即使 M2 保持最优，也仍不能推出：

- draft 已拆完
- validation-targets 已就绪
- DB-first runtime 已验证
- execute 可开始
- test 可开始
- quality-v3 最终可通过

这些都只是 later-phase questions，不是本次 scan transition pass 的含义。

---

## 4. 结论

**最优实现结论：M2 通过，但仅限 scan -> feature_arch_review。**

它足以支撑 review 阶段继续判断是否采纳该方向；它不足以支撑任何更后阶段 readiness 结论。
