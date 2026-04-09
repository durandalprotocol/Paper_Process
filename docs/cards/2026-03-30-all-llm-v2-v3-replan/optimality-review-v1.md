# Optimality Review v1 — scope=scan

## 0. 结论

- 推荐方案：`Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- optimality_status: `recommended_option_is_optimal_for_scan_scope`
- can_advance_phase: `true`
- 结论边界：`仅说明 scan 足以进入 feature_arch_review；不说明 draft 已拆完，不说明 execute 可开始`

## 1. 为什么 M2 是当前阶段最优实现

### M1 为什么不是最优

`Option M1` 仍以当前 file-first pipeline 为主，只做补丁式增强。它无法真实对齐：

- PostgreSQL SoT
- JSON snapshot 降级为只读投影
- pgvector ANN substrate
- Phase1A/1B/1C/1D
- FinalClaims / ReviewNotes / final outputs

因此 M1 会把 authority 级 replan 伪装成 incremental patch，不是最优实现。

### M3 为什么不是最优

`Option M3` 虽然架构最干净，但会丢弃当前 repo 的有效资产：CLI、validators、logs、paper corpus、runs、docs-first/card-first discipline。对当前阶段而言，这会扩大风险并拖慢落地。

### M2 的最优性

`Option M2` 兼顾两点：

1. 设计上承认这是 **architectural replan 级** 差异；
2. 执行上仍以 **staged hybrid migration** 利用现有 repo 资产。

这使它成为当前 scan 阶段约束下，最能同时满足“对齐 authority”与“保持可执行性”的方案。

## 2. 直接原始证据支撑

我没有只信任 scan 报告，还直接读取了：

- `paper_claim_graph/cli.py`：当前 orchestrator 明显直连 phase0/phase1/phase2/phase3 文件产物。
- `paper_claim_graph/run_manifest.py`：当前 run authority 仍是 `runs/<run_id>/manifest.json` 与文件目录。
- `paper_claim_graph/phase1/extract_evidence.py`：当前 evidence 明显是 claim/chunk 派生，不是 Phase1B/1D retrieval-backed 完备证据闭环。
- `schemas/phase1-extraction.schema.json`：当前 phase1 contract 仍是单 bundle。
- `paper_claim_graph/phase3/report.py`：当前 phase3 report 面仅覆盖 controversy summary，非 v3 所需 review_report/final_output 体系。

因此：

- M1 会把“架构根差异”误当成“局部补丁”；
- M3 会过度放弃现有 repo 资产；
- M2 才与“新 authority 已经 material change 了 architecture”这一事实相匹配。

## 3. 关键原始产物判断

### `architecture-scan-v1.md`

- 为什么是原始产物：这是后续 review 直接消费的 scan 主文档。
- 当前价值：已把 repo-vs-authority 差距矩阵、候选方案、推荐结论落地。
- 具体缺陷：还没有细化到 transitional dual-write / cutover / validation-targets 级别。

### `artifacts/human-acceptance-contract.json`

- 为什么是原始产物：这是三份 human docs 的正式转译面，后续 draft/execute/test 都会引用。
- 当前价值：把 architecture/storage/quality-v3 目标统一成正式 contract。
- 具体缺陷：scan/draft/execute/test 的阶段性 gate 仍主要靠正文解释，结构字段还不够细。

### `artifacts/dependency-map.json` / `affected-files.json`

- 为什么是原始产物：后续 draft 会以它们拆出执行顺序与触点边界。
- 当前价值：已经说明 DB foundation、phase1 redesign、schema/docs reset 是主体工作面。
- 具体缺陷：尚未细化模块接口与提交分组。

## 4. 剩余风险

1. 目前仅到 scan；未拆 validation targets
2. 还未锁定 transitional dual-write / snapshot cutover 策略
3. 现有 repo 复用边界仍需在 review/draft 阶段进一步收紧

## 5. 最终判断

`Option M2` 是当前 `scan` 阶段约束下的最优实现，因此本 optimality review **不阻断** 进入 `feature_arch_review`。
