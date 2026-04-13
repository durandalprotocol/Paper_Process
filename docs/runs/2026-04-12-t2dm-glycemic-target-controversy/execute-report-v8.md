# execute-report-v8

## 1. 输入来源
- diagnosis 主计划：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v7.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v7.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v7.md`
- 用户目标：继续修复唯一 blocker `A4-B3 relation layer still uses heuristic same-question judgement; downstream confidence/cluster/matrix/final report consume a non-PRD semantic layer`，且不重开 `A4-B2`。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则、§全局数据流：正式链必须继续是 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，且 DB 是唯一 authoritative transfer surface。
- L1 `shared-semantics.md` §共享字段主名、§禁止混淆：本轮不能发明新的跨阶段 formal object；relation 仍只以 `claim_a_id / claim_b_id / relation / explanation / dimension_comparison` 传递。
- L2 `object-lifecycle-table.md` §ClaimRelationBuild / §ReportAssemble：`cross_paper_relations_cross_paper_relation_judgement -> confidence_scores_confidence_propagation -> claim_clusters_claim_cluster_building -> comparison_matrix_comparison_matrix_building -> controversy_reports_controversy_report_writing -> final_reports_final_report_assembly` 必须是同一 formal active set。
- L3 `PSQL-Schema-Registry.md` §cross_paper_relations / §confidence_scores：relation formal payload 只能写入 `dimension_comparison` 这类已注册 JSONB 承载，不得再把 `basis_strength/question_fit/overlap_score` 这类 heuristic layer 当成 authoritative semantics；confidence 只能解释 formal relation judgement。
- L5 `acceptance-standards.md` §4.1/§4.3/§4.4：same-question 边界必须基于真实可比较问题，不得再由 shared outcome/drug/class/token overlap 直接裁决。
- L5 `acceptance-standards.md` §5.3：confidence explanation 必须解释 formal relation dimensions 对传播的影响。
- L5 `acceptance-standards.md` §6.1/§6.2/§6.3/§6.4/§8.1/§8.2：cluster/matrix/controversy/final report 只能是 corrected relation formal set 的视图，且整链一致。
- L6 `ClaimRelationBuild/index.md` §正式传递原则；L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务/§数据流/§质量要求：实现必须回到“candidate pair generation -> semantic relation judgement”，不能把 triage hint 直接升格为 same-question judgement。
- L7 `ClaimRelationBuild-confidence-propagation.md` §核心任务/§质量要求：confidence 只能消费 graph + corrected relations + evidence weights。
- L6 `ReportAssemble/index.md` §交付条件；L7 `ReportAssemble-{claim-cluster-building,comparison-matrix-building,controversy-report-writing,final-report-assembly}.md`：下游不能再补造问题边界，只能重建 corrected views。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | 用 formal boundary judgement 重写 relation layer：triage 与 same-question 分离，按 intervention/outcome/comparator/population/design/focus 结构化判定 relation，并把 final evidence refs 写入可审查 payload | L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务/§数据流/§质量要求；L5 §4.1/§4.3/§4.4；L6 `ClaimRelationBuild/index.md` §正式传递原则 | 717 | ✅ 安全 |
| `server/stages/claim_relation_build/service.py` | 修改 | relation builder 追加正式 `final_evidences_semantic_deduplication` 输入，不再只靠 claim/graph 表面字段做 relation explanation | L0 `index.md` §全局数据流；L6 `ClaimRelationBuild/index.md` §正式传递原则 | 60 | ✅ 安全 |
| `server/stages/claim_relation_build/confidence_propagation.py` | 修改 | 删除 `_relation_weight()` 对 heuristic overlap 权重的依赖，改为只消费 relation `formal_boundary` 维度状态，并把这些 formal dimensions 写入 explanation | L3 `PSQL-Schema-Registry.md` §confidence_scores；L7 `ClaimRelationBuild-confidence-propagation.md` §核心任务/§质量要求；L5 §5.3/§8.2 | 263 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | 争议 resolution 文案改为引用 corrected relation `question_signature / difference_reasons / refinement_axes`，不再消费 heuristic `semantic_anchor / basis_evidence` | L7 `ReportAssemble-controversy-report-writing.md` §核心任务/§质量要求；L6 `ReportAssemble/index.md` §交付条件 | 160 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v8.md` | 新增 | 记录本轮 execute 输入、改动、验证、formal ids 与 blocker 收敛状态 | AGENTS.md execute 输出要求；L0 `index.md` §文档引用规则 | 122 | ✅ 安全 |

## 4. PRD 对齐说明
- `cross_paper_relation_judgement.py`
  - 对应 PRD：L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务/§数据流；L5 §4.1/§4.3/§4.4。
  - 实现方式：保留 candidate triage，但把 same-question 改成 formal boundary judgement：先比较 `claim_role/source_scope` 边界，再比较 `focus/intervention/comparator/outcome/population/study_design/evidence_level`，只有通过 formal boundary 的 pair 才输出 `AGREE/REFINE/CONTRADICT`。`relation_semantics` / `relation_authority_*` 不再参与 authoritative judgement；`dimension_comparison` 现在写的是结构化 judgement 结果与 evidence refs，而不是 overlap 分数壳。
  - `PRD 未约束此项`：PRD 没指定唯一算法形态；本轮采用规则式 semantic judgement object，而不是再引入新 L2 旁路。理由：它仍满足 L7 要求的“candidate 初筛后再做 semantic relation judgement”，且 judgement 维度可直接回链 formal fields 与 final evidence refs。

- `service.py`
  - 对应 PRD：L0 `index.md` §全局数据流；L6 `ClaimRelationBuild/index.md` §正式传递原则。
  - 实现方式：把 `final_evidences_semantic_deduplication` 作为 relation builder 正式输入的一部分，让 relation explanation 与 support refs 可回链到正式 evidence，而不是只看 claim 文本表面。

- `confidence_propagation.py`
  - 对应 PRD：L3 `PSQL-Schema-Registry.md` §confidence_scores；L7 `ClaimRelationBuild-confidence-propagation.md` §核心任务；L5 §5.3/§8.2。
  - 实现方式：`_relation_weight()` 现在只读取 relation `formal_boundary` 的 outcome/intervention/comparator/population/study_design/focus 状态；`score_explanation` 也直接输出这些 formal dimensions。这样 confidence 不再要求审查者相信 hidden overlap payload 才能理解分数。

- `controversy_report_writing.py`
  - 对应 PRD：L7 `ReportAssemble-controversy-report-writing.md` §核心任务/§质量要求；L6 `ReportAssemble/index.md` §交付条件。
  - 实现方式：争议 narrative 继续只消费 corrected relation formal payload；虽然本轮 authoritative positive run 最终没有 controversy rows，但代码路径已改成只读新的 formal dimension set，不再引用旧 heuristic `semantic_anchor/basis_evidence`。

- 下游 cluster/matrix/final report 未改代码但已整体重建
  - 对应 PRD：L6 `ReportAssemble/index.md` §交付条件；L7 `ReportAssemble-{claim-cluster-building,comparison-matrix-building,final-report-assembly}.md`。
  - 实现方式：本轮不在 report 层二次补判 same-question；而是用修正后的 relation formal set 直接重跑整链。因为 corrected relation set=0，cluster 被重建为 17 个 single-paper clusters，matrix/final report 也同步回到这一 corrected active set，没有再保留旧 cross-paper consensus surface。

## 5. 文件结构确认
- 本轮改动文件全部位于 L4 允许的 `server/stages/<stage>/` 与 `docs/runs/` 层级，没有新增兼容层、测试层、shim 或额外嵌套目录。
- 当前行数：
  - `server/stages/claim_relation_build/cross_paper_relation_judgement.py`：717
  - `server/stages/claim_relation_build/service.py`：60
  - `server/stages/claim_relation_build/confidence_propagation.py`：263
  - `server/stages/report_assemble/controversy_report_writing.py`：160
  - `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v8.md`：122
- 上述 `.py` 文件均 <1000 行；最大文件 717 行，仍低于 L4 预算上限，且未引入跨层职责漂移。

## 6. 验证结果

### 6.1 编译验证
- 命令：`python -m compileall server/stages/claim_relation_build server/stages/report_assemble scripts/rebuild_relation_report_validation.py`
- 结果：通过。
- 覆盖 PRD：L4 文件结构合法性；本轮 relation/confidence/report assemble 代码真实可执行。
- 未覆盖：不证明 formal semantics 正确，仍需 authoritative rerun 与 DB probe。

### 6.2 authoritative positive rerun（修正后的 formal chain）
- 命令：`python scripts/rebuild_relation_report_validation.py --source-run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --target-run-id 94567890-1234-4234-8234-1234567890ab`
- 关键输出：`paper_count=5`、`final_claims=17`、`relations=0`、`confidence_scores=17`、`clusters=17`、`matrix_rows=85`、`controversies=0`。
- DB authoritative 结果：
  - 旧错误 relation ids `deef1edb-9169-40f1-a538-13bd6ca2d3d0`、`f9c6cc8d-9221-4b81-99b8-0d4de332be04` 以及本轮 rerun 生成的旧 heuristic ids `38178630-7c87-491b-809c-7b63f28949f9`、`782620c6-b761-424f-ac41-34cbf804e9c7` 均为 0。
  - relation formal set 当前为空：`phase2.cross_paper_relations_cross_paper_relation_judgement=0`。
  - 因 corrected relation set 为空，phase3 也同步重建为 single-paper 视图：`claim_clusters=17`，`comparison_matrix=85`，`controversy=0`。
  - 当前可直接抽查 ids：
    - relation ids：**无**（authoritative corrected relation set 为空）
    - confidence ids：`4747438d-7d37-4c08-b182-154986260dc4`（`047df...:final:009`）、`ac7e06df-a0b5-4c7f-82da-c045adab3b20`（`047df...:final:010`）、`19f35516-b706-45ee-89f7-bdb78f4ef012`（`d314...:final:008`）
    - cluster ids：`1e23bcc2-607d-44c4-9fca-bc529fd8d11f`、`1ed27049-cb7a-443a-97d6-c8adecfc6686`、`2251e0f5-0e3f-4ceb-b581-b06442aaa0de`
    - matrix row ids：`d2a989d8-067f-4653-8882-8f8da0c5619b`、`5ee7514c-76b2-4540-aa41-33af13267f34`、`da49f125-93bb-45ae-8b9e-d914dc458674`
    - final report id：`0a88b757-ee4f-4c2b-87b0-be8d5234267a`
- 覆盖 PRD：L0/L2/L6 formal chain；L5 §4.1/§5.3/§6.1/§6.2/§6.3/§8.1/§8.2。
- 未覆盖：这只证明当前 authoritative source run 在 corrected formal boundary 下不再生成 cross-paper relation；不能单独证明所有 future topic 都仍能生成足够 relation 数量。

### 6.3 旧错误 pair 的 formal boundary rejection 抽查
- 命令：`python - <<'PY' ... _dimension_comparison(...) ... PY`
- 关键输出：
  - `6b096...:final:014` ↔ `d93e...:final:003`：`question_signature=outcome:weight_loss|intervention:different_intervention_boundary|comparator:unspecified_comparator`；`formal_boundary.status=different_question`；`hard_stops=['shared therapy class without shared intervention']`
  - `6b096...:final:011` ↔ `d93e...:final:003`：`question_signature=outcome:weight_loss|intervention:different_intervention_boundary|comparator:placebo`；`formal_boundary.status=different_question`；`hard_stops=['one claim lacks explicit intervention']`
- 覆盖 PRD：直接验证 diagnosis-v7 Step 1 的 blocker 根因已按 formal dimensions 被拒绝，而不是靠 shared outcome/drug/class/token overlap 继续进入 `REFINE`。
- 未覆盖：没有证明存在新的正向 same-question pair；这里只证明 audit 点名的错误 pair 已被 formal boundary 排除。

### 6.4 confidence formalization 抽查
- 命令：`python - <<'PY' ... select payload->>'score_explanation' from phase2.confidence_scores_confidence_propagation ... PY`
- 关键输出：sample confidence explanations 只剩 `positive_relation_flow=0 via []` / `negative_relation_flow=0 via []`，不再含 `basis_strength/question_fit/overlap_score`。
- 覆盖 PRD：L5 §5.3；diagnosis-v7 Step 2。
- 未覆盖：不证明 confidence 排序已达全局最优，只证明它不再消费被 blocker 点名的 heuristic relation layer。

### 6.5 negative-control rerun（A4-B2 不回退）
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 74567890-1234-4234-8234-2234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键输出：`final_claims=0`、`relations=0`、`clusters=0`、`matrix=0`、`controversies=0`。
- 覆盖 PRD：L5 §0.5/§8.1/§8.2；确认 A4-B2 未回退。
- 未覆盖：不提供 non-empty positive semantics，只是 negative-control 保持正确。

## 7. commit 记录
- `64bf800` — `Rebuild A4-B3 relation boundary on formal dimensions`
- `a4da3fc` — `Record A4-B3 execute v8 evidence`

## 8. 已解决的 blocking issues
- `A4-B3`
  - 根因收口：relation layer 不再用 `shared outcome/drug/class/theme/token overlap -> same_question` 直接裁决；旧错误 pair 当前已被 formal boundary 标记为 `different_question`，因此不会再写入 formal relation set。
  - 下游收口：confidence 不再消费 heuristic `basis_strength/question_fit/overlap_score`；cluster/matrix/final report 已围绕 corrected relation set 重建，不再保留旧 cross-paper consensus cluster。

## 9. 未解决的问题
- 当前 authoritative positive source run 在 corrected same-question formal boundary 下得到 `relations=0`。这说明本轮确实去掉了 heuristic semantic layer，但也意味着 audit 仍可能继续追问：当前 run 是否还应存在某些真实 cross-paper comparable pairs。本轮 execute 不能替 audit 预判该问题是否已经足够放行。
- `cross_paper_relation_judgement.py` 当前 717 行，仍低于 L4 上限，但已明显大于上轮；若后续 relation formal dimensions 继续膨胀，应考虑拆出独立 comparison helper 文件。

## 10. 分歧说明
- diagnosis-v7 建议顺序是：先修 relation same-question formal boundary，再让 confidence 只消费 corrected relation formal set，再整体重建 downstream。
- 本轮执行与 diagnosis-v7 一致；没有回退到 report-side wording patch，也没有重开 A4-B2。
- 唯一执行层选择是：PRD 未规定必须额外引入新的 L2 调用形态，因此我用规则式 formal semantic judgement object 完成 same-question 重建，并显式把 evidence refs / formal dimension statuses 写进 relation payload，理由见 §4。
