# execute-report-v7

## 1. 输入来源
- diagnosis 主计划：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v6.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v6.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v6.md`
- 用户目标：继续修复 `A4-B3`，保持 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 正式边界，不重开已关闭的 `A4-B2`。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则：数据库是唯一正式转递源；本轮验证继续只以 DB formal objects 为准。
- L2 `object-lifecycle-table.md` §ClaimRelationBuild / §ReportAssemble：`cross_paper_relations_cross_paper_relation_judgement -> confidence_scores_confidence_propagation -> claim_clusters_claim_cluster_building -> comparison_matrix_comparison_matrix_building -> controversy_reports_controversy_report_writing` 必须是同一正式对象链。
- L3 `PSQL-Schema-Registry.md` §cross_paper_relations / §confidence_scores：relation 必须提供足够 payload 给 confidence 和 report 消费，matrix / controversy 必须是 formal payload 的视图。
- L5 `acceptance-standards.md` §4.1/§4.3/§4.4：不能再由 shared outcome / token overlap 主导关系误判。
- L5 `acceptance-standards.md` §5.3：confidence explanation 必须指向真实 relation ids 与传播来源。
- L5 `acceptance-standards.md` §6.1/§6.2/§6.3/§6.4/§8.1/§8.2：cluster / matrix / controversy 必须围绕真实 relation set，可回链、彼此一致。
- L6 `ClaimRelationBuild/index.md` §正式传递原则：ReportAssemble 只能消费 graph / relation / confidence 正式输入。
- L6 `ReportAssemble/index.md` §交付条件：matrix、controversy、final report 之间不能自相矛盾；每个结论块都要回链到正式对象。
- L7 `ReportAssemble-claim-cluster-building.md` §核心任务：cluster 只能基于正式关系构造，并保留可审计 basis。
- L7 `ReportAssemble-comparison-matrix-building.md` §核心任务/§质量要求：每个 matrix cell 都要有 stance mapping，不能无 relation 默认 support。
- L7 `ReportAssemble-controversy-report-writing.md` §核心任务/§质量要求：controversy 只能汇总真实 contradiction group，不得用模板 fallback 伪造 side A/B。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | 为 cluster 写入 `claim_basis` 与 `side_basis`，把每个 member 的 stance/path/relation_ids 显式固化为 formal payload | L6 `ReportAssemble/index.md` §交付条件；L7 `ReportAssemble-claim-cluster-building.md` §核心任务；L5 §6.1/§8.1/§8.2 | 354 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | controversy side A/B 改为只消费 cluster `side_basis`，删除 contradiction fallback side 推断 | L7 `ReportAssemble-controversy-report-writing.md` §核心任务/§质量要求；L5 §6.3/§6.4/§8.2 | 157 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v7.md` | 新增 | 记录本轮 execute 输入、改动、验证与 audit 抽查对象 | AGENTS.md execute 输出要求；L0 `index.md` §文档引用规则 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `claim_cluster_building.py`
  - 对应 PRD：L7 `ReportAssemble-claim-cluster-building.md` §核心任务；L5 §6.1/§8.1/§8.2。
  - 实现方式：cluster 现在额外固化 `claim_basis`（anchor / positive relation path / contradiction relation path）和 `side_basis`（side_a / side_b / unknown 的 claim_ids 与 relation_ids），把 cluster member 为何属于该簇、为何属于某一 side 的依据直接挂到正式 payload 上，而不是只留 `side_map` 这种不可审计压缩状态。

- `controversy_report_writing.py`
  - 对应 PRD：L7 `ReportAssemble-controversy-report-writing.md` §核心任务/§质量要求；L5 §6.3/§6.4/§8.2。
  - 实现方式：controversy side 只从 cluster `side_basis` 提取，不再在 report 侧用 contradiction rows 二次猜 side。这样 controversy narrative 只会消费已在 cluster formal payload 中注册的 stance basis，避免 report 层重新发明一套语义。

- 本轮未新增 relation / confidence 代码变更
  - 对应背景：diagnosis-v6 Step 1/2 要求的 relation semantic boundary 与 confidence formal payload 已存在于当前代码状态，并在本轮 authoritative positive validation 中被真实验证：原错误 relation `88508a72-...` / `c4bd44e5-...` 已不再生成，confidence explanation 直接点名新的 relation ids。
  - 本轮执行选择：不重开 `A4-B2`，也不对已满足本轮验证目标的 relation / confidence 代码再做无依据扰动；本轮专注修复 diagnosis-v6 Step 3 剩余的 report traceability 问题。

## 5. 文件结构确认
- 本轮改动文件都位于 L4 允许层级：`server/stages/report_assemble/` 与 `docs/runs/`。
- 当前行数：
  - `server/stages/report_assemble/claim_cluster_building.py`：354
  - `server/stages/report_assemble/controversy_report_writing.py`：157
- 关联验证文件当前行数（本轮未修改，但直接复用验证）：
  - `server/stages/claim_relation_build/cross_paper_relation_judgement.py`：452
  - `server/stages/claim_relation_build/confidence_propagation.py`：203
  - `server/stages/report_assemble/comparison_matrix_building.py`：203
- 以上文件均未接近 L4 的 1000 行上限，也未引入新目录、兼容层或测试层。

## 6. 验证结果

### 6.1 编译验证
- 命令：`python -m compileall server/stages/claim_relation_build server/stages/report_assemble scripts/rebuild_relation_report_validation.py`
- 结果：通过。
- 覆盖：验证本轮涉及的 `ClaimRelationBuild / ReportAssemble / validation script` 可被真实解释执行。
- 未覆盖：不证明 formal object 语义正确，仍需 DB run 验证。

### 6.2 authoritative positive validation
- 命令：`python scripts/rebuild_relation_report_validation.py --source-run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --target-run-id 74567890-1234-4234-8234-1234567890ab`
- 关键输出：`paper_count=5`、`final_claims=17`、`relations=2`、`confidence_scores=17`、`clusters=15`、`matrix_rows=75`、`controversies=0`。
- 关键 formal 结果：
  - 旧误判 relation `88508a72-2bdc-415b-bf1b-48dd670870fb`、`c4bd44e5-fd43-41c8-90a0-ecb24e76c5d6` 已不存在。
  - 旧假 controversy cluster `485bae4c-e5da-4381-8022-bf54e42c09cc` 已不存在。
  - 当前应抽查 relation ids：
    - `deef1edb-9169-40f1-a538-13bd6ca2d3d0` (`REFINE`, `6b096...:final:014` ↔ `d93e...:final:003`)
    - `f9c6cc8d-9221-4b81-99b8-0d4de332be04` (`REFINE`, `6b096...:final:011` ↔ `d93e...:final:003`)
  - 当前应抽查 cluster id：`b316554b-8cfe-4337-a88f-c92faeb29be6`
  - 当前应抽查 matrix row ids：
    - `af23629d-0166-4799-9713-34c5eb70ad02`（`6b096...`，`stance=refine`，`stance_basis` 带两条 relation path）
    - `cda42bc5-efab-4226-8985-7ac960dc2884`（anchor paper `d93e...`，`stance=support`，`stance_basis`=anchor claim）
    - `9e822d65-6c34-4235-b3a9-63dbd9777816`（`047df...`，`stance=not_addressed`，`stance_basis`=`no_member_claim_for_paper`）
  - controversy ids：**无**（当前 authoritative positive run 不再产出 formal contradiction group）。
  - confidence 抽查：
    - `6b096...:final:011` explanation 显式引用 relation `f9c6cc8d-9221-4b81-99b8-0d4de332be04`
    - `6b096...:final:014` explanation 显式引用 relation `deef1edb-9169-40f1-a538-13bd6ca2d3d0`
    - `d93e...:final:003` explanation 同时引用上述两条 relation ids
- 覆盖：diagnosis-v6 Step 1/2/3/4 的正式对象核查；L5 §4.1/§5.3/§6.1/§6.2/§6.3/§6.4/§8.1/§8.2。
- 未覆盖：这不是当前中文 topic 的正式研究结论，只是 authoritative full-text formal validation run。

### 6.3 negative-control topic validation
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 54567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键输出：`matched_papers=10`，`final_claims=0`，`relations=0`，`clusters=0`，`matrix=0`，`controversies=0`。
- 覆盖：继续证明 A4-B2 未回退，且 abstract-only gate 没有被放宽；L5 §0.5/§8.1/§8.2。
- 未覆盖：仍然不能直接证明当前 topic 的 non-empty authoritative final，因为该 topic 本轮仍是 abstract-only negative control。

## 7. commit 记录
- `dd87e60` — `Trace A4-B3 report views to formal relation basis`

## 8. 已解决的 blocking issues
- `A4-B3 relation/confidence/cluster/matrix/controversy still relies on heuristic semantic judgment and produces invalid agreement/contradiction/controversy formal objects`
  - 本轮新增收口：cluster / controversy 不再靠 report-side fallback 推 side，matrix 已继续保留非空 `stance_basis`，audit 现在可以直接按 relation ids -> cluster id -> matrix row ids 抽查 formal trace。
  - 当前 formal evidence：positive run `74567890-...` 中旧错误 relation/cluster ids 已消失，且没有新的 contradiction/controversy 被伪造出来。

## 9. 未解决的问题
- 当前 topic `2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理` 仍是 abstract-only negative control run；本轮仍无法把它直接转成 non-empty authoritative final。
- 当前 authoritative positive run `74567890-...` 在修正关系边界后不再产出 controversy；这符合“不要把异题对象夸大成争议专题”，但最终是否足以满足 audit 对正向矛盾样本的期望，仍由 audit 裁决。

## 10. 分歧说明
- diagnosis-v6 要求“cluster/matrix/controversy 作为 corrected relation semantics 的 traceable views”。
- 本轮没有再发明新的 report-side semantic reducer，而是把 traceability 下沉到 cluster formal payload（`claim_basis` / `side_basis`），再让 controversy 只消费这组 formal basis。
- 这样做的理由：更符合 L6 `ReportAssemble/index.md` §交付条件与 L5 §8.2 的“同一 active formal set 的不同视图”要求，避免 matrix/controversy 与 cluster 再次各自维护一套 side 推断逻辑。
