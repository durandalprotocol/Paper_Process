# execute-report-v38

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v37.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v37.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v37.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户绑定约束：`“强化降糖 vs 个体化管理”` 仅是 human shorthand/test oracle；authoritative path 不得硬编码 topic-specific oracle；controversy 必须从文献语义自动涌现。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则 / §全局数据流：正式主链必须保持 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，且数据库是唯一正式转递源。
- L1 `shared-semantics.md` §失败与阻断语义 / §禁止混淆：`final_claims_semantic_deduplication` 是 authoritative final set，`quality_flags` 不能替代阻断；`reviewed_claims_review_application` 不等于 final。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`merged_claims -> normalized_claims -> review_results/reviewed_claims -> final_release_checks -> final_claims/context_claims`；`ClaimRelationBuild` 只能消费 `final_claims_semantic_deduplication`。
- L3 `PSQL-Schema-Registry.md` §`final_release_checks_review_application` / §`final_claims_semantic_deduplication` / §`cross_paper_relations_cross_paper_relation_judgement` / §`final_reports_final_report_assembly`：gate / final / relation / report 状态必须真实承载正式状态。
- L4 `static-file-tree.md` §1：单文件不超过 1000 行，接近 800 行应主动拆分。本轮未新增兼容层；`claim_normalization.py` / `review_application.py` 继续处于预警区。
- L5 `acceptance-standards.md` §0.5 / §1.7 / §1.9：final gate 不得被 warning 或后置解释绕过；final claim 必须原子；final 准入必须可审查。
- L5 `acceptance-standards.md` §4.1 / §4.2 / §6.3 / §6.4：关系与争议必须来自真实语义，不能把 compatible / REFINE pair 写成 `CONTRADICT`，争议必须可审查。
- L5 `acceptance-standards.md` §8.2：final / relation / cluster / controversy / report 必须是同一批 active formal outputs 的不同视图。
- L7 `FinalClaimExtract-{merge-refinement,claim-normalization,review-application,semantic-deduplication}.md`：merge 不能粗暴揉合多断言；review 通过不等于 final release；dedup 只消费 final-eligible 子集。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md`：相同 pair 重跑覆盖旧判断；explanation 必须可读可复核。
- L7 `ReportAssemble-{claim-cluster-building,controversy-report-writing,final-report-assembly}.md`：controversy 必须建立在真实冲突 claim/evidence 上；报告缺关键子结果必须 blocked。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/core/stable_ids.py` | 新增 | 增加跨 rerun 可重复的稳定 UUID 生成器 | L4 `static-file-tree.md` §2；L5 §8.2 | 24 | ✅ 安全 |
| `server/stages/final_claim_extract/merge_refinement.py` | 修改 | `merged_claim_id` 改为稳定 materialization id | L7 `FinalClaimExtract-merge-refinement.md` §幂等设计 | 199 | ✅ 安全 |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 收紧 multi-outcome bundle 检测，并把 atomized child/parent id 改为稳定签名 | L5 §1.7/§1.9；L7 `ClaimNormalization` §质量要求 / §幂等设计 | 975 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/review_contract.py` | 修改 | canonical review 增加 bundled 检测，拒绝明显 bundle/truncated claim | L5 §0.5/§1.7 | 96 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | final gate 改为 fail-close 语义、review ids/release ids 改为稳定 materialization id | L5 §0.5/§1.9/§8.2；L7 `ReviewApplication` §release 判定原则 / §幂等设计 | 853 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | dedup group / final claim / final evidence 改为稳定 id，保留 final-side atomic recheck | L5 §1.9/§8.2；L7 `SemanticDeduplication` §输入与输出边界 / §幂等设计 | 349 | ✅ 安全 |
| `server/stages/claim_relation_build/relation_contract.py` | 修改 | 删除 numeric/direction contract 直接覆写 `CONTRADICT`，兼容/REFINE 信号只能落回 REFINE | 用户约束；L5 §4.1/§4.2 | 159 | ✅ 安全 |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | relation row 改为稳定 id，relation label 只保留 provider passthrough 的真实 contradiction | L5 §4.1/§8.2；L7 `CrossPaperRelationJudgement` §幂等设计 | 236 | ✅ 安全 |
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | cluster 构建时过滤 explanation-self-contradict 的假 `CONTRADICT` relation | L5 §6.3/§6.4；L7 `ClaimClusterBuilding` §质量要求 | 528 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | controversy 只消费 auditable contradiction rows | L5 §6.3/§6.4；L7 `ControversyReportWriting` §质量要求 | 258 | ✅ 安全 |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | 将 explanation-self-contradict controversy 视为非 auditable blocker | `ReportAssemble/index.md` §交付条件；L7 `FinalReportAssembly` §失败处理与恢复 | 388 | ✅ 安全 |

## 4. PRD 对齐说明
- `merge_refinement.py` / `claim_normalization.py` / `review_contract.py` / `review_application.py` / `semantic_deduplication.py`：同一类 bundled multi-outcome 文本现在在 normalization、review、final dedup 三层保持一致的 non-atomic 判定；满足 L5 §0.5 / §1.7 / §1.9，以及 L7 `MergeRefinement` / `ReviewApplication` / `SemanticDeduplication` 的输入输出边界要求。
- `relation_contract.py` / `cross_paper_relation_judgement.py`：把 `stable_relation_decision()` 从“合同式 contradiction 生成器”降回“稳定边界辅助器”；只有 provider semantic judgement 自身给出且 explanation 不自相矛盾时才保留 `CONTRADICT`。这对齐用户 anti-hardcoding 约束与 L5 §4.1 / §4.2。
- `claim_cluster_building.py` / `controversy_report_writing.py` / `final_report_assembly.py`：report 层不再接受 explanation 自己写 compatible / REFINE 的 contradiction basis，满足 L5 §6.3 / §6.4 与 `ReportAssemble/index.md` §交付条件。
- `stable_ids.py` 及各阶段 materialization id 改造：PRD 没规定必须用哪种算法；我选择基于稳定签名的 `uuid5` materialization contract，以满足 L5 §8.2 与各 L7 幂等条款，且不新增旁路正式对象。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `收紧 FinalClaimExtract 原子性与 final gate，阻断 bundled multi-outcome authoritative final` | `把 bundled multi-outcome 结果句从 MergeRefinement 到 ReviewApplication 的整条链统一识别为 non-atomic` | ✅ 已落地 | `claim_normalization.py` 新增 `_has_multi_outcome_result_bundle()`；`review_contract.py` / `review_application_rules.py` / `review_application.py` / `semantic_deduplication.py` 同步 fail-close | - |
| group_1 | `要么在 normalization/review 阶段拆分并保留 split lineage，要么阻断进入 final/context 之外的 authoritative final` | ✅ 已落地 | `claim_normalization.py` 保留 stable split lineage；`review_application.py` 对缺 split lineage 的 bundled claim 直接 `blocked_not_ready_for_final` | - |
| group_1 | `SemanticDeduplication 需增加独立的 final-side atomic recheck，不能只信上游 claim_atomic 结果` | ✅ 已落地 | `semantic_deduplication.py::_final_contract_passed()` 继续独立检查 gate/detail 且拒绝 bundle_detected / missing_split_lineage | - |
| group_2 `移除 relation contract 对 CONTRADICT 的粗粒度覆写，禁止 contract-shaped/oracle-shaped controversy` | `把 stable_relation_decision() 从‘可直接写 CONTRADICT’降回‘边界/稳定性辅助器’` | ✅ 已落地 | `relation_contract.py` 删除 numeric/direction 直接输出 `CONTRADICT` 的逻辑 | - |
| group_2 | `若 provider semantic judgement 与 boundary reasons 显示 compatible/REFINE，则 formal relation 不得被 direction/numeric contract 强改成 CONTRADICT` | ✅ 已落地 | `relation_contract.py::_has_compatibility_signal()` + `cross_paper_relation_judgement.py` passthrough | - |
| group_2 | `ReportAssemble 也必须把 explanation-self-contradiction 视为 blocker` | ✅ 已落地 | `claim_cluster_building.py` / `controversy_report_writing.py` / `final_report_assembly.py` 新增 auditable contradiction 过滤 | - |
| group_3 `给 final/relation/controversy/report 补齐 rerun-stable materialization contract` | `同一 source-run/query 下，WideRecall/ReviewApplication/SemanticDeduplication/Relation/Cluster/Report 必须按稳定签名覆盖同一批对象` | ⚠️ 部分落地 | `stable_ids.py` + FinalClaimExtract / Relation / Report 层多处 `uuid5` materialization id | 上游 `WideRecall` / provider 输出仍漂移，same-code rerun 结果未收敛 |
| group_3 | `PRD 未约束具体算法，但要求结果完全一致` | ⚠️ 部分落地 | 采用稳定签名 materialization contract | 结果仍未达到 exact-stable outputs |

what_not_to_do 对账：
- `不要只在 report/relation 层绕过这条 claim` -> ✅ 未违反
- `不要靠添加 quality_flags 继续放行` -> ✅ 未违反
- `不要把同一句 benefit/no-harm/no-effect 文本原样留在 final_claims_semantic_deduplication` -> ✅ 未违反（两次 fresh rerun 均未出现）
- `不要把 强化降糖 vs 个体化管理 或任何同义短语重新编码到 contract` -> ✅ 未违反
- `不要把 numeric range overlap/non-overlap 当作自动矛盾真值器` -> ✅ 未违反
- `不要仅在最终文案里淡化 CONTRADICT 而保留正式 relation row 不变` -> ✅ 未违反
- `不要只稳定排序或文本渲染` -> ✅ 未违反

## 6. 文件结构确认
- `server/core/stable_ids.py`：24 行，✅
- `server/stages/final_claim_extract/merge_refinement.py`：199 行，✅
- `server/stages/final_claim_extract/claim_normalization.py`：975 行，⚠️ 接近硬上限
- `server/stages/final_claim_extract/review_contract.py`：96 行，✅
- `server/stages/final_claim_extract/review_application.py`：853 行，⚠️ 接近预算
- `server/stages/final_claim_extract/semantic_deduplication.py`：349 行，✅
- `server/stages/claim_relation_build/relation_contract.py`：159 行，✅
- `server/stages/claim_relation_build/cross_paper_relation_judgement.py`：236 行，✅
- `server/stages/report_assemble/claim_cluster_building.py`：528 行，✅
- `server/stages/report_assemble/controversy_report_writing.py`：258 行，✅
- `server/stages/report_assemble/final_report_assembly.py`：388 行，✅

## 7. 验证结果
1. `python -m py_compile server/core/stable_ids.py ... final_report_assembly.py`
   - 结果：通过。
   - 覆盖：本轮修改文件的语法、导入链、模块可加载性。
   - 未覆盖：真实业务语义与 rerun 稳定性。
2. `python - <<'PY' ... detect_parallel_claim_bundle/atomicity_check/stable_relation_decision ... PY`
   - 结果：审计同型 bundled 句式现在 `bundle_detected=True`、`claim_atomic.ready_for_final=False`；compatible/REFINE explanation 不再被 contract 强写成 `CONTRADICT`。
   - 覆盖：group_1 atomic final gate；group_2 relation de-oracle 逻辑。
   - 未覆盖：真实全链路产物与 provider 漂移。
3. fresh authoritative rerun #1
   - 命令：`python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 184cf8cc-a45d-4e8a-b575-a5074fefe046 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 关键输出：`final_claims=33`、`relations=179`、`controversies=0`、`report_status=blocked failure_reason=representative_generation_failed`。
   - 覆盖：fresh authoritative full_acceptance rerun；全链 formal objects 真生成。
   - 未覆盖：rerun exact-stability。
4. fresh authoritative rerun #2
   - 命令：`python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 488eaa74-3b32-448b-823b-69ae6cacc6b7 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 关键输出：`final_claims=32`、`relations=133`、`controversies=1`、`report_status=blocked failure_reason=representative_generation_failed`。
   - 覆盖：fresh authoritative rerun 对比；group_2 的真实 contradiction 观察。
   - 未覆盖：rerun exact-stability。
5. `python - <<'PY' ... bundled final leak / bad contradiction row / signature diff checks ... PY`
   - 关键输出：
     - 两次 fresh rerun `bundled final hits=0`
     - 两次 fresh rerun `bad_contradict_rows=0`
     - rerun signature drift 仍存在：`final intersection=21/33 vs 32`，`relation intersection=47/179 vs 133`，`cluster intersection=7/10 vs 13`
   - 覆盖：A37-B3 / A37-B2 / A37-B1 三个 blocker 的直接证据。
   - 未覆盖：更上游 `WideRecall` provider 输出根因。

## 8. 链路回归结论
- group_1 链路 `merge_refinement -> claim_normalization -> review_application -> semantic_deduplication`
  - 代码层：bundle 检测已统一到 normalization/review/final 三层。✅
  - fresh rerun：两次 rerun 中均未发现同型 bundled 文本进入 `final_claims_semantic_deduplication`。✅
  - 收敛结论：**A37-B3 收敛**。
- group_2 链路 `cross_paper_relation_judgement -> claim_cluster_building -> controversy_report_writing -> final_report_assembly`
  - 代码层：已移除 relation contract 直接覆写 `CONTRADICT`；report 层拒绝 explanation-self-contradict controversy。✅
  - fresh rerun：两次 rerun `bad_contradict_rows=0`； surviving contradiction `model_role=L2|stable_provider_passthrough`，解释文本与 persisted label 一致。✅
  - 下游状态：controversy 可为 0 或 1，但不再由 contract-shaped contradiction 伪造。✅
  - 收敛结论：**A37-B2 收敛**。
- group_3 链路 `review/final materialization -> relations -> clusters -> controversies -> report`
  - 代码层：多处正式对象已改为稳定签名 id。✅
  - fresh rerun：`184cf8cc...` 与 `488eaa74...` 的 final / relation / cluster 仍明显漂移；report 均 blocked，但 cluster 与 controversy 视图不一致。❌
  - 新问题：两次 rerun 都出现 `representative_generation_failed`，说明 report 链路仍未收敛。❌
  - 收敛结论：**A37-B1 未收敛**。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `d44ac31c...` 审计样本同型的 bundled 句式在 fresh rerun 中不再得到 `claim_atomic.passed=true` | ✅ | 代码级 atomicity smoke test 显示同型 bundled 句式 `claim_atomic.ready_for_final=False`；两次 fresh rerun 均无同型 bundled final | - |
| group_1 | bundled target claim 不再原样进入 `final_claims_semantic_deduplication` | ✅ | 两次 fresh rerun `bundled final hits=0` | - |
| group_1 | MergeRefinement/ClaimNormalization 对该类句式的 bundle 检测结果在代码路径上一致 | ✅ | `merge_refinement.py`、`claim_normalization.py`、`review_application_rules.py` 共用 `detect_parallel_claim_bundle()` / `_has_multi_outcome_result_bundle()` 语义 | - |
| group_2 | fresh rerun 中不存在 `stable_direction_contract` / `stable_numeric_target_conflict` 且 explanation 写 compatible/REFINE 的 persisted `CONTRADICT` rows | ✅ | 两次 fresh rerun `bad_contradict_rows=0` | - |
| group_2 | `53454b20...` / `83aeddc9...` 同型 pair 修复后要么变 `REFINE/AGREE`，要么若仍是 `CONTRADICT` 必须明确给出不相容依据 | ⚠️ 部分通过 | fresh surviving contradiction 为 `L2|stable_provider_passthrough`，explanation 明确写 directional conflict；但本轮未直接复现 audit 命名的两条历史 pair id | 历史 pair id 未在 fresh rerun 中直接复现，只能以当前同型语义证据对账 |
| group_2 | 若没有真实 semantic contradiction，controversy/report 不得靠 contract-shaped contradiction 保持成功 | ✅ | run `184cf8cc...` 无 controversy；run `488eaa74...` 的 surviving contradiction 为 provider passthrough，且不存在 bad contract contradiction rows | - |
| group_3 | 连续两次 authoritative rerun 的 `final_claims_semantic_deduplication` 数量与 stable claim signature 集完全一致 | ❌ | `33 vs 32`；stable final signature intersection `21` | same-code rerun 仍漂移 |
| group_3 | 两次 rerun 的 `cross_paper_relations_cross_paper_relation_judgement` 数量与 stable relation signature 集完全一致 | ❌ | `179 vs 133`；stable relation signature intersection `47` | same-code rerun 仍漂移 |
| group_3 | 两次 rerun 的 `claim_clusters` / `controversy_reports` / `final_report.report_status/failure_reason` 完全一致 | ❌ | `clusters=10 vs 13`、`controversies=0 vs 1`；两次都 `blocked` 但 cluster/controversy 视图不同 | same-code rerun 仍漂移 |

## 10. commit 记录
- `d671732` — `tighten final atomicity and de-oracle contradiction gating`

## 11. 已解决的 blocking issues
- `A37-B2`：已解决。fresh rerun 中不再存在 contract-shaped false contradiction；persisted `CONTRADICT` 不再与 explanation 自相矛盾。
- `A37-B3`：已解决。两次 fresh rerun 均未再发现 bundled multi-outcome claim 漏入 `final_claims_semantic_deduplication`。

## 12. 未解决的问题
- `A37-B1`：未解决。same-code fresh rerun 仍在 final / relation / cluster / controversy 层显著漂移：`184cf8cc...` vs `488eaa74...` 的 final / relation / cluster stable signatures 均不一致。
- 新发现：两次 fresh rerun 都触发 `representative_generation_failed`，导致 `final_reports_final_report_assembly.report_status=blocked`。这不是 diagnosis-v37 原 blocking fact，但它在 group_3 链路回归中真实出现，当前修复组因此未收敛。
- `claim_normalization.py` 975 行、`review_application.py` 853 行，继续处于 L4 拆分预警区。

## 13. 分歧说明
- 与 diagnosis-v37 的 fix order 无分歧，仍按 `group_1 -> group_2 -> group_3` 执行。
- group_3 的具体 materialization 算法 PRD 未明示；本轮选择 stable-signature `uuid5`。该选择符合 L5 §8.2 与相关 L7 幂等条款，但实际结果尚未收敛，不能声称完成。
