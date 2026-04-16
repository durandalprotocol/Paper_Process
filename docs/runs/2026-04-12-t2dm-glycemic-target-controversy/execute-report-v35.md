# execute-report-v35

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v34.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v34.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v34.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户新增约束：不得硬编码“强化降糖 vs 个体化管理”或 query phrase；争议必须从文献语义、关系层、cluster、controversy、report 路径自动涌现。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则 / §全局数据流：数据库是唯一正式转递源；不得绕过 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 主链。
- L1 `shared-semantics.md` §失败与阻断语义 / §禁止混淆：`quality_flags` 不能替代阻断；`final_claims_semantic_deduplication` 必须是 `reviewed_claims_review_application` 的真子集；`context_claims_reference_context` 不是 reject 垃圾桶。
- L2 `object-lifecycle-table.md` §FinalClaimExtract / §ReportAssemble：`final_release_checks_review_application` 负责 final/context 分流轨迹；`controversy_reports_controversy_report_writing` 与 `cluster_details_representative_claim_writing` 是正式交付对象。
- L3 `PSQL-Schema-Registry.md` §FinalClaimExtract / §ReportAssemble：`final_release_checks_review_application.ready_for_final/checks`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly.report_status/failure_reason` 必须真实落库。
- L4 `static-file-tree.md` §1/§2：单文件 <=1000 行；规则与编排分离；不得把 provider/gate/context materialization 混写在超长文件。
- L5 `acceptance-standards.md` §0.2/§0.3/§0.5/§1.5/§1.9：ownership-first；external guideline / prior literature / topic-drift claim 不得进入 authoritative final；gate 失败必须留在 `checks`。
- L5 `acceptance-standards.md` §6.1/§6.3/§6.4：cluster 必须准确；同一争议不得重复 narrative；每条 controversy 必须可回链审查。
- L5 `acceptance-standards.md` §7.1/§7.3/§8.2：final report 必须 completed、可回链、无 placeholder；同代码同 source-run 同 query rerun 应保持结构化结果一致。
- L7 `FinalClaimExtract-review-application.md` / `FinalClaimExtract-semantic-deduplication.md`：review / release / context 分流分离；dedup 只能消费真正 final-eligible reviewed 子集。
- L7 `ReportAssemble-claim-cluster-building.md` / `ReportAssemble-controversy-report-writing.md` / `ReportAssemble-representative-claim-writing.md` / `ReportAssemble-final-report-assembly.md`：stable signature、去重 controversy、representative fail-close、report 整体重建。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/review_application.py` | 修改 | 把 release gate 改为 ownership-first，并把 helper/规则拆出主文件 | L5 §0.2/0.3/0.5/1.5/1.9；L7 ReviewApplication；L4 §1/§2 | 722 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application_rules.py` | 新增 | 承接 ReviewApplication 的规则/helper，去除超长文件混写 | L4 §1/§2 | 484 | ✅ 安全 |
| `server/stages/final_claim_extract/l2_review_judgement.py` | 修改 | 强化 L2 prompt：external guideline/prior literature/topic drift 不得因 quote/provenance 进入 final | L5 §0.2/0.5/1.5；L7 ReviewApplication | 319 | ✅ 安全 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | 在 dedup 前增加 final-only contract 二次校验，阻止错误 ready subset 正式化 | L1 §禁止混淆；L7 SemanticDeduplication | 224 | ✅ 安全 |
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | 用 stable member/controversy signature 重建 cluster identity，移除 question-signature 重复切组 | L5 §6.1/§8.2；L7 ClaimClusterBuilding | 456 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | 以 stable controversy signature 合并重复争议，仅保留一个正式 controversy narrative | L5 §6.3/§6.4；L7 ControversyReportWriting | 202 | ✅ 安全 |
| `server/stages/report_assemble/representative_claim_writing.py` | 修改 | 使用 deterministic claim ordering / anchor selection，减少 representative 输入漂移 | L5 §7.1/§8.2；L7 RepresentativeClaimWriting | 544 | ✅ 安全 |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | 按 stable signature 排序 cluster / controversy，保证报告装配顺序可重建 | L5 §8.2；L7 FinalReportAssembly | 318 | ✅ 安全 |

## 4. PRD 对齐说明
- `review_application.py` + `review_application_rules.py`：实现了 diagnosis-v34 group_1 的 ownership-first gate。external guideline / prior-literature / topic-drift 先被判为 ownership/context block，再决定 `ready_for_final=False` 与 `context_claims_reference_context` 保留；不再允许 `has_evidence/provenance/exact_quote` 覆盖 ownership 失败。对应 L5 §0.2/0.3/0.5/1.5/1.9 与 L7 ReviewApplication §release 判定原则。
- `semantic_deduplication.py`：在 `ready_for_final` 之外再检查 `ownership_current_paper` / `final_scope_not_contextual` / reviewed-claim conflict notes，防止错误 ready subset 被正式化。对应 L7 SemanticDeduplication §输入与输出边界。
- `claim_cluster_building.py`：cluster identity 改为 stable member signature 驱动，不再使用随机 `uuid4()` + question-signature 二次切组制造重复 cluster。争议是否出现仍由 relation/claim 语义自动决定，没有硬编码 query 或 controversy label。对应 L5 §6.1/§8.2 与 L7 ClaimClusterBuilding §幂等设计。
- `controversy_report_writing.py`：按 stable controversy signature 去重，同一争议只写一条 narrative；未在 report 文本层做 display-only 折叠。对应 L7 ControversyReportWriting §幂等键细化。
- `representative_claim_writing.py` + `final_report_assembly.py`：代表句与报告排序改为 deterministic ordering，但保留 fail-close；未关闭 `representative_generation_failed` 检查。对应 L7 RepresentativeClaimWriting / FinalReportAssembly。
- “不硬编码争议 phrase”约束：本轮修改文件中扫描 `强化降糖` / `个体化管理` / `intensive glycemic control` / `individualized management`，均无命中；争议仍通过 literature-driven relation/cluster/controversy pipeline 自动涌现。该约束来自用户新增说明，PRD 本身要求争议由结构化语义自动建立，不能由 query phrase 注入。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `修正 ReviewApplication / SemanticDeduplication 的 ownership-final gate...` | 把 final gate 的 repo-owned 决策改成 ownership-first | ✅ 已落地 | `review_application.py` / `review_application_rules.py` | - |
| group_1 | 让 `conflict_notes` 中 external ownership 风险真正进入 gate hard-block | ✅ 已落地 | `review_application.py` 增加 `ownership_current_paper` / `final_scope_not_contextual` checks | - |
| group_1 | 在 dedup 前再做一次 final-only contract 校验 | ✅ 已落地 | `semantic_deduplication.py` `_final_contract_passed()` | - |
| group_2 `按 stable signature 重建 cluster / controversy identity...` | 把 cluster identity 从随机 id / rerun 局部切组改成 stable signature | ✅ 已落地 | `claim_cluster_building.py` stable member signature + deterministic cluster_id | - |
| group_2 | controversy 按 stable signature 合并，不得一个 cluster 写一条就算完成 | ✅ 已落地 | `controversy_report_writing.py` `rows_by_signature` | - |
| group_3 `在稳定 cluster 输入上收敛 representative rerun 一致性...` | stable cluster 上固定 representative input 到 deterministic anchor / sorted members | ✅ 已落地 | `representative_claim_writing.py` `_stable_claim_order_key()` + anchor selection | - |
| group_3 | final report 以稳定排序整体重建 | ✅ 已落地 | `final_report_assembly.py` stable cluster/controversy ordering | - |
| group_4 `按 L4 拆分 review_application.py...` | review_application.py 按稳定职责拆分，<=1000 行 | ✅ 已落地 | 新增 `review_application_rules.py`，主文件降到 722 行 | - |

what_not_to_do 对账：
- `不要为追求 final 数量而把 current-paper 与 external ownership 混写` -> ✅ 未违反
- `不要把错放对象改名成 context 但仍经 dedup 进入 final` -> ✅ 未违反
- `不要只改报告层文案掩盖 final set 污染` -> ✅ 未违反
- `不要只在最终报告里去重文本` -> ✅ 未违反
- `不要继续让 controversy 一条 cluster 一条 narrative` -> ✅ 未违反
- `不要删除 fail-close / 不要把 placeholder 当成功` -> ✅ 未违反
- `不要硬编码争议 phrase 或 query wording` -> ✅ 未违反（修改文件扫描无命中）

## 6. 文件结构确认
- `server/stages/final_claim_extract/review_application.py`：722 行，✅
- `server/stages/final_claim_extract/review_application_rules.py`：484 行，✅
- 其余改动文件均 < 800 行，符合 L4 预算。

## 7. 验证结果
1. `python -m py_compile ...`（8 个改动文件）
   - 结果：通过。
   - 覆盖：语法与导入链正确。
2. `python scripts/run_authoritative_topic_acceptance.py ... --target-run-id 5051ecf0-e1db-432e-a80f-236273c52903 --mode full_acceptance`
   - 关键输出：`final_claims=11`、`controversy_reports=1`、`report_status=completed`。
   - 覆盖：group_1~3 的真实 same-chain authoritative run。
3. `python scripts/run_authoritative_topic_acceptance.py ... --target-run-id 3d2e3c88-df85-423c-81a1-734ad4cc6ac4 --mode full_acceptance`
   - 关键输出：`final_claims=10`、`controversy_reports=1`、`report_status=completed`。
   - 覆盖：第二次 fresh rerun，用于检查 rerun 稳定性。
4. `python - <<'PY' ... fetch_run_outputs ...`（对 `3d2e...`）
   - 关键输出：`many guidelines suggest...` 与 `Several studies demonstrated...` 均只在 `context_claims_reference_context`，不在 final；其 `final_release_checks` 中 `ownership_current_paper=False`、`source_scope_current_paper=False`、`final_scope_not_contextual=False`。
   - 覆盖：A34-B1。
5. `python - <<'PY' ... placeholder/report/controversy counter ...`（对 `3d2e...`）
   - 关键输出：`PLACEHOLDERS 0`、`REPORT completed None`、`controversy Counter(...:1)`。
   - 覆盖：A34-B2/A34-B3。
6. `python - <<'PY' ... scan modified files for query hardcoding ...`
   - 关键输出：所有修改文件对 `强化降糖` / `个体化管理` / `intensive glycemic control` / `individualized management` 均 `[]`。
   - 覆盖：用户新增“不得硬编码争议 phrase”约束。

未覆盖项：audit 仍需独立判断 rerun 间 cluster/controversy semantic view 是否已满足 L5 §8.2；本轮自检发现该项尚未完全收敛（见 §12）。

## 8. 链路回归结论
- group_1 链路 `ReviewApplication -> final_release_checks -> SemanticDeduplication -> final/context`
  - `3d2e...` 中 audit-v34 样本文本只落 context，不再落 final；gate 轨迹显式失败。✅
- group_2 链路 `final_claims -> relations -> claim_clusters -> controversy_reports`
  - 单轮 fresh run 中 controversy 从 6/8 条重复输出收敛为 1 条正式 controversy，`Counter(member_signature)=1`。✅
- group_3 链路 `claim_clusters -> representative -> final_report`
  - `5051...` 与 `3d2e...` 均 `placeholder=0`、`report_status=completed`。✅
- group_4 结构链路 `review_application.py -> split modules`
  - 主文件 722 行；规则/heuristics 拆入 `review_application_rules.py`。✅
- 同代码 rerun 稳定性链路 `final_claims -> relations -> clusters -> controversies -> report`
  - 两次 fresh rerun 都 completed、placeholder=0、controversy_count=1，但 `final_claims/relations/cluster_signatures/controversy_signatures` 仍漂移。❌ 未收敛。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | fresh same-chain rerun 中，`final_claims_semantic_deduplication` 不再包含明确 external guideline / prior-literature / topic-drift 语句 | ✅ | `3d2e...`：`many guidelines suggest...` / `Several studies demonstrated...` 只在 context，不在 final | - |
| group_1 | 对被分流到 context 的对象，`context_claims_reference_context` 必须保留正式 context，而不是静默删除 | ✅ | `3d2e...` 中上述两条均存在对应 `context_claim_id` | - |
| group_1 | `final_release_checks_review_application.checks` 中必须存在 ownership/final-scope 的失败轨迹 | ✅ | `3d2e...` 两个样本均有 `ownership_current_paper=False` / `final_scope_not_contextual=False` | - |
| group_2 | fresh same-chain rerun 中，不再出现多条 controversy 共享完全相同的 member signature | ✅ | `3d2e...`：`Counter(member_signature)=1`，且只有 1 条 controversy | - |
| group_2 | 同代码连续 fresh rerun，controversy 数量与每条 controversy 的 member signature 必须一致 | ❌ | `5051...` vs `3d2e...` 都为 1 条 controversy，但 signature 仍不同 | rerun semantic drift 仍在上游 final/relation 输入层 |
| group_2 | 每条 controversy 必须能回链到唯一 contradiction basis | ✅ | `3d2e...` controversy 仅 1 条，保留 `relation_ids/final_claim_ids/paper_ids/stable_controversy_signature` | - |
| group_3 | 连续 fresh rerun，不再出现 placeholder=0 / placeholder=1 漂移 | ✅ | `5051...` 与 `3d2e...` 均 `placeholder=0` | - |
| group_3 | `final_reports_final_report_assembly.report_status` 连续 rerun 保持一致，且不再因 representative_generation_failed blocked | ✅ | 两次 rerun 均 `completed / None` | - |
| group_3 | 代表句仍保留 evidence refs 并能回链 | ✅ | 两次 rerun `cluster_details_representative_claim_writing.representative_evidence_refs` 均非空 | - |
| group_4 | `review_application.py` 及拆分文件全部 <=1000 行 | ✅ | 行数统计：722 / 484 | - |
| group_4 | provider 调用、gate 规则、context/final 物化不再混写在一个文件 | ✅ | `review_application_rules.py` 承接规则/helper，主文件只保留 orchestration/materialization | - |

## 10. commit 记录
- `9918e6c` — `fix final ownership gate and stabilize report signatures`

## 11. 已解决的 blocking issues
- `A34-B1`：已解决。fresh run `3d2e...` 中 audit-v34 样本不再进入 final，且 ownership gate 失败显式记录在 `checks`。
- `A34-B2`：已解决。fresh runs `5051...` / `3d2e...` 均 `placeholder=0`，`final_report.report_status=completed`。
- `A34-B3`：已解决。fresh run 内不再出现 6/8 条重复 controversy；当前每轮只有 1 条 controversy narrative。
- `A34-B4`：已解决。`review_application.py` 已从 1151 行降到 722 行，并拆出独立规则模块。

## 12. 未解决的问题
- `A34-B5`：**未解决**。虽然两次 fresh rerun 都 completed 且 `placeholder=0`、`controversy_count=1`，但 `final_claims` 数量（11 vs 10）、`relations`（25 vs 18）以及 stable cluster/controversy signatures 仍漂移，未满足 L5 §8.2 的完全可复现要求。

## 13. 分歧说明
- 与 diagnosis-v34 主修复顺序无分歧：按 group_1 -> group_2 -> group_3 -> group_4 执行。
- 本轮没有引入 query-specific hardcoding，也没有把“强化降糖 vs 个体化管理”写入 graph/cluster/controversy/report 逻辑；争议仍由文献语义自动产生。此点需传递给下一轮 audit。
