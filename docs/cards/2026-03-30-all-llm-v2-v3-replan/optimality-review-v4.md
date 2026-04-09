# Optimality Review v4 — draft plan

## 0. 结论

- review_scope: `draft`
- reviewed_card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v2.md`
- optimality_status: `Option M2 remains optimal for draft scope`
- can_advance_phase_candidate: `true_if_latest_scope_draft_audit_confirms`

## 1. 为什么 M2 在 draft 仍然是最优实现

1. **比 M1 更优：** M1 会把 PostgreSQL SoT、snapshot inversion、pgvector、FinalClaims/review_report/final_output 等关键结构继续压成 file-first 兼容补丁，最终违背 PRD。
2. **比 M3 更优：** M3 会无必要地丢弃 CLI、validators、logs、真实 corpus、cards/workflow discipline 等现有资产，放大执行风险。
3. **对 execute 更可控：** M2 支持按 docs reset、DB foundation、runner、phase0、1A/1B、1C/1D、2、3、hard cutover 分组提交与回退。
4. **对 formal test 更诚实：** M2 没有把 replay 或旧 file artifacts 冒充最终质量证明，而是把 release gate 留给真实 PostgreSQL/pgvector/final outputs。

## 2. 本 draft 相比 scan 的升级点

scan 只证明“该选项值得进入 review/draft”；本 draft 进一步证明：

1. 迁移顺序已经明确，不是空泛口号。
2. dual-write 与 snapshot inversion 的边界已经明确，不会无限期保留双权威。
3. validation targets、replay 输入、Git 分组、rollback 策略已经正式化。
4. execute proof / formal-test-only proof / blocked-now 已被拆清。

## 3. 明确拒绝的低标准路线

- 长期依赖 `runs/` 作为业务主权威
- 用内存 ANN 或假 mock 替代 pgvector 正式路径
- 没有 Phase1D / ReviewNotes 就宣称 FinalClaims ready
- 只有 controversy report 没有 review_report / final_output 就宣称 Phase3 complete
- 把 replay 成功当正式测试通过

## 4. 结论

**M2 在 draft 阶段仍是当前约束下的最优实现。**

它既不回避 architecture delta，也不把 repo 复用价值浪费掉；因此最适合作为下一步 `scope=draft` 审计与 `plan_locked review` 的正式方案。
