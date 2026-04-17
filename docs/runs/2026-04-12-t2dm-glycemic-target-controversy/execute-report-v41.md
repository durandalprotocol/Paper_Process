# execute-report-v41

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v40.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v40.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v40.md`
- runtime：`.opencode/runtime/current-phase.json`
- fresh authoritative reruns（本轮真实执行）：
  - `9a6c4f3e-8c17-4b3a-9f2e-9e4939dd41a2`
  - `68d0a97c-feb7-469b-b7b0-c9431cf2a6d1`
  - `6d3d87b9-3b4f-4316-9fe6-4ad20af6f8e8`
  - `a5eb3d09-a923-4ff5-8f3f-ef89c20fed16`

## 2. PRD 约束确认
- L0 `index.md` §数据库是唯一正式转递源 / §全局数据流：正式主链仍是 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，失败不得伪装成功。
- L1 `shared-semantics.md` §共享结构约束 / §禁止混淆：`ready_for_final=true` 只能出现在全部 blocking checks 通过时；`detail` 明示 context/background 时不得继续 `passed=true`。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`SemanticDeduplication` 只能消费通过 gate 的 final-eligible 子集；`ClaimRelationBuild` 只消费 `final_claims_semantic_deduplication`。
- L3 `PSQL-Schema-Registry.md` §`paper_profiles_document_typing` / §`final_release_checks_review_application` / §`final_claims_semantic_deduplication`：paper profile 是正式 gate 输入；`triggered_signal_codes`/`blocking_signal_codes`/`warning_signal_snapshot` 必须一致可审计。
- L4 `static-file-tree.md` §单文件行数预算：本轮未新增目录；`review_application.py` 802 行、`representative_claim_writing.py` 783 行仍处预警区。
- L5 `acceptance-standards.md` §0.2/§0.5/§1.1/§1.9/§4.1/§6.3/§6.4/§8.2/§8.4：topic-specific oracle 禁止进入 authoritative path；non-authoritative/context claims 不得进 final；争议只能建立在真实 contradiction；same-code rerun formal view 必须一致。
- L7 `FinalClaimExtract-document-typing.md` / `FinalClaimExtract-review-application.md` / `FinalClaimExtract-semantic-deduplication.md` / `ClaimRelationBuild-cross-paper-relation-judgement.md` / `ReportAssemble-{claim-cluster-building,controversy-report-writing,representative-claim-writing,final-report-assembly}.md`：按 diagnosis-v40 group_1~group_5 落地和验证。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/document_typing.py` | 修改 | 删除 topic-specific title hardcode，并收紧 `clinical_discussion/meta_analysis` 的 final role 白名单 | L7 `FinalClaimExtract-document-typing.md` §核心任务/§质量要求；用户 anti-oracle 约束 | 203 | ✅ 安全 |
| `server/stages/final_claim_extract/review_release_gate.py` | 修改 | 将 note-derived/context-derived signals 收敛为 authoritative blocking semantics，阻断自相矛盾 gate | L1 §共享结构约束/§禁止混淆；L3 §`final_release_checks_review_application` | 353 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | 恢复默认 64 并发，并以 `ready_for_final` 而非弱 `release_ready` 决定 release_status | L7 `ReviewApplication` §模型/并发；§release 判定原则 | 802 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | dedup 额外拒绝任何仍带 `blocking_signal_codes` 的 gate row | L7 `SemanticDeduplication` §输入与输出边界；L5 §0.5/§1.9 | 368 | ✅ 安全 |
| `server/stages/final_claim_extract/l2_review_judgement.py` | 修改 | review canonical adjudication cache 版本升级到 `v41` | L0 §数据库是唯一正式转递源（cache 仅辅助）；L7 §幂等设计 | 379 | ✅ 安全 |
| `server/stages/claim_relation_build/l2_semantic_judgement.py` | 修改 | relation canonical adjudication cache 版本升级到 `v41` | L0 §数据库是唯一正式转递源；L7 §幂等设计 | 262 | ✅ 安全 |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | 恢复 pair-level 64 并发，不再人为压低到 1 | L7 `CrossPaperRelationJudgement` §模型/并发；用户性能约束 | 236 | ✅ 安全 |
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | controversy cluster 只允许来自 auditable contradiction，不再把 `REFINE + directional tension` 升格为 controversy | L5 §4.1/§6.3；L7 `ClaimClusterBuilding` §质量要求 | 531 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | controversy writer 只消费 CONTRADICT 且 explanation 可审计的关系 | L5 §6.4；L7 `ControversyReportWriting` §质量要求 | 270 | ✅ 安全 |
| `server/stages/report_assemble/representative_claim_writing.py` | 修改 | 增加 claim/evidence sentence-level deterministic salvage，并放宽过严的 entity-contract fallback | L7 `RepresentativeClaimWriting` §失败处理与恢复/§质量要求 | 783 | ⚠️ 接近预算 |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | 将 `not logically incompatible / CONTRADICT is not justified` 视为 non-auditable controversy 阻断 | L5 §6.4；L7 `FinalReportAssembly` §失败处理与恢复 | 390 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application_rules.py` | 修改 | 补充 `hypertension` topic-drift blocker，收紧糖控主题偏移 | L5 §1.9/§8.4；L7 `ReviewApplication` §release 判定原则 | 708 | ✅ 安全 |

## 4. PRD 对齐说明
- `document_typing.py`：删除 `individualizing glycemic targets` / `optimal hemoglobin a1c targets`，使 `paper_genre` 回到通用文献语义证据；同时把 `clinical_discussion` 收紧为不直接放开 final role，避免标题短语扩张 authoritative final 候选，符合 L7 `DocumentTyping` §核心任务/§质量要求。
- `review_release_gate.py` + `review_application.py` + `semantic_deduplication.py`：把 `review_or_contextual_summary / ownership_context_blocked / not_current_paper_primary_finding / not_a_direct_result_statement` 等信号正式纳入 `blocking_signal_codes`，并让 `ready_for_final` 与 blocking checks 严格一致；dedup 不再仅信布尔位而忽略 gate 语义，符合 L1/L3/L7 gate contract。
- `cross_paper_relation_judgement.py`：恢复默认 64 并发，避免继续以 `_L2_PAIR_CONCURRENCY = 1` 人为压低 rerun 验收链路，符合用户并发偏好与 L7 模型/并发约束。
- `claim_cluster_building.py` + `controversy_report_writing.py` + `final_report_assembly.py`：争议入口收紧到真正 contradiction，清除 diagnosis-v40 指出的 `REFINE` 假争议路径，符合 L5 §4.1/§6.3/§6.4。
- `representative_claim_writing.py`：保留 deterministic、evidence-backed fallback，不注入 topic oracle；通过 sentence-level salvage 和 token-overlap contract 放宽，尽量减少 `representative_generation_failed`，符合 L7 `RepresentativeClaimWriting` §失败处理与恢复。
- `review_application_rules.py`：对 `hypertension` 增加 topic-drift blocker。PRD 未显式枚举该词，但 L5 §1.9/§8.4 明确要求 topic drift 不得放行；此处属于“PRD 未约束具体词表，我的选择是扩充到已在本题真实失败样本中出现的 drift 表达，以落实既有 PRD 阻断语义”。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `统一 ReviewApplication authoritative-final blocker 语义，并让 dedup 只消费真正通过 gate 的子集` | `把 ownership/context/content-integrity 信号收敛到单一 authoritative blocker 来源` | ✅ 已落地 | `review_release_gate.py` `_BLOCKING_SIGNAL_CODES` + ownership/role/content checks | - |
| group_1 | `凡 notes/flags/signal codes 任何一处已明确 context_only / review_or_contextual_summary / not_current_paper_primary_finding / not_a_direct_result_statement，对应 blocking check 必须 passed=false` | ✅ 已落地 | `review_release_gate.py` 统一让相关 ownership / claim_role / authoritative_quality checks 失败 | - |
| group_1 | ``blocking_signal_codes` 必须反映被采纳的阻断依据` | ✅ 已落地 | `review_release_gate.py` 由 `triggered_signal_codes` 计算 formal blocking 子集 | - |
| group_1 | ``ready_for_final` 必须为 false；SemanticDeduplication 还要拒绝任何 blocking checks 未全通过或 gate 语义不一致的 row` | ✅ 已落地 | `review_release_gate.py` + `semantic_deduplication.py` | - |
| group_2 `移除 DocumentTyping authoritative path 中的 topic-specific hardcode，并把 paper typing 收回到通用文献语义` | `删除 _paper_genre() 中与本 topic 绑定的标题短语` | ✅ 已落地 | `document_typing.py` | - |
| group_2 | `对 review/commentary/guideline 的 genre 只能使用通用文档语义证据` | ✅ 已落地 | `document_typing.py` `_genre_evidence()` 只保留通用 review/commentary/guideline token | - |
| group_2 | `必要时收紧 clinical_discussion/meta_analysis 的 allowed_final_claim_roles` | ✅ 已落地 | `document_typing.py` `_allowed_final_claim_roles()` | - |
| group_3 `把 rerun stability 从 .cache/provider 依赖收回到 formal materialization contract，并恢复正常并发基线` | `如果当前实现还把 _L2_PAIR_CONCURRENCY=1 之类的人为低并发保留在验证主链，需恢复到默认 64` | ✅ 已落地 | `review_application.py` / `cross_paper_relation_judgement.py` | - |
| group_3 | `辅助 cache 只能加速，不能决定结果是否稳定；同一 formal input 必须重建同一 reviewed/final/relation/cluster/report 视图` | ⚠️ 部分落地 | `l2_review_judgement.py`、`l2_semantic_judgement.py` 升级 cache version，formal gate/dedup contract 已收紧 | fresh reruns 仍出现 `0 / 4 / 0 / 3` finals 漂移，formal stability 未收敛 |
| group_4 `收紧 controversy eligibility：只允许真实可审查冲突进入 controversy` | `REFINE + directional_tension 只能作为 comparison/uncertainty 输入，不能直接升级成 controversy` | ✅ 已落地 | `claim_cluster_building.py` / `controversy_report_writing.py` | - |
| group_4 | `若 relation explanation 自己写明 not logically incompatible，该 pair 必须退出 controversy` | ✅ 已落地 | `controversy_report_writing.py` / `final_report_assembly.py` | - |
| group_5 `加强 representative deterministic fallback，但仍保持 evidence-backed、anti-oracle` | `当 claim 原文不够 publishable 但 evidence quote 足够科学时，应优先从 authoritative evidence 生成可回链 representative` | ✅ 已落地 | `representative_claim_writing.py` 继续优先 evidence-backed fallback | - |
| group_5 | `若 entity contract 过严导致无代表句，应改为更保守的 contract-preserving surface，而不是直接 hard-fail` | ⚠️ 部分落地 | `representative_claim_writing.py` 新增 sentence-level salvage + token overlap contract | fresh reruns 仍有 `representative_generation_failed` |

what_not_to_do 对账：
- group_1 `不要继续让 triggered_signal_codes 与 blocking_signal_codes 脱钩` -> ✅ 未违反
- group_1 `不要只在 report/relation 层绕过 bad finals` -> ✅ 未违反
- group_1 `不要把问题继续藏在 quality_flags/conflict_notes 里` -> ✅ 未违反
- group_2 `不要把中文 shorthand、英文 topic phrase、paper-title 白名单/黑名单继续塞回 authoritative path` -> ✅ 未违反
- group_3 `不要用人工降低线程数来换取“稳定”` -> ✅ 未违反
- group_4 `不要为了保住 controversy 数量而把普通 REFINE 强行包装成争议` -> ✅ 未违反
- group_5 `不要用关键词拼接、topic summary、外部 oracle 或无 evidence 的自由重写` -> ✅ 未违反

## 6. 文件结构确认
- `document_typing.py` 203 行，✅
- `review_application.py` 802 行，⚠️ 接近预算
- `review_release_gate.py` 353 行，✅
- `review_application_rules.py` 708 行，✅
- `semantic_deduplication.py` 368 行，✅
- `l2_review_judgement.py` 379 行，✅
- `l2_semantic_judgement.py` 262 行，✅
- `cross_paper_relation_judgement.py` 236 行，✅
- `claim_cluster_building.py` 531 行，✅
- `controversy_report_writing.py` 270 行，✅
- `representative_claim_writing.py` 783 行，⚠️ 接近预算
- `final_report_assembly.py` 390 行，✅

## 7. 验证结果
1. `python -m py_compile ...`
   - 结果：全部通过。
   - 覆盖：本轮所有改动文件的语法与导入有效性。
   - 未覆盖：真实 authoritative rerun 行为。
2. `grep` authoritative path for `individualizing glycemic targets|optimal hemoglobin a1c targets|强化降糖|个体化管理`
   - 结果：`server/stages/final_claim_extract`、`server/stages/claim_relation_build`、`server/stages/report_assemble` 无命中。
   - 覆盖：A40-B1 anti-hardcoding guardrail（代码面）。
3. `python - <<'PY' ... build_final_release_gate/build_claim_clusters/build_controversy_reports ... PY`
   - 结果：synthetic smoke 显示 `review_or_contextual_summary` 会阻断 `ready_for_final`；`REFINE + not logically incompatible` 不再形成 controversy。
   - 覆盖：group_1、group_4 的代码级契约。
4. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 9a6c4f3e-8c17-4b3a-9f2e-9e4939dd41a2 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：完成；`final_claims=0`、`relations=0`、`clusters=0`、`report_status=failed`、`failure_reason=no_authoritative_final_claims_after_release_gate`。
5. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 68d0a97c-feb7-469b-b7b0-c9431cf2a6d1 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：完成；`final_claims=4`、`relations=1`、`clusters=4`、`controversies=0`、`report_status=blocked`、`failure_reason=representative_generation_failed`。
6. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 6d3d87b9-3b4f-4316-9fe6-4ad20af6f8e8 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：完成；`final_claims=0`、`relations=0`、`clusters=0`、`report_status=failed`。
7. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id a5eb3d09-a923-4ff5-8f3f-ef89c20fed16 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：完成；`final_claims=3`、`relations=1`、`clusters=2`、`controversies=0`、`report_status=blocked`、`failure_reason=representative_generation_failed`。
8. `python - <<'PY' ... inspect analysis-snapshot ... PY`
   - 关键结果：
     - `9a6c...` / `68d0...` / `a5eb...` 均 **0 条** gate self-contradiction（不存在 `ready_for_final=true` + blocking check failed）。
     - 命中 `review_or_contextual_summary / ownership_context_blocked / not_current_paper_primary_finding / not_a_direct_result_statement` 的 rows 均 `ready_for_final=false` 且 `blocking_signal_codes` 非空。
     - `8a9f...` 的三条样本 bad finals（`It is likely that a real benefit ...`、`The patient's viewpoint ...`、`There is clear evidence for such an approach ...`）在 fresh reruns 中均不再进入 `final_claims_semantic_deduplication`。
     - `68d0...` final rows 的 `warning_signal_snapshot` 与对应 gate row 一致继承。
   - 未覆盖：同代码 rerun stability 仍未通过。

## 8. 链路回归结论
- group_1 链路 `DocumentTyping -> ReviewApplication -> final_release_checks -> SemanticDeduplication`
  - gate 自相矛盾样本已消失；context-triggered rows 被正式阻断并转入 context/blocked。✅
  - 但 fresh reruns 仍残留低质量/topic-drift final（如 `Nowadays, also the US Food and Drug Administration ...`），且 final 集合在 reruns 间不稳定。❌
  - 收敛：**未收敛**。
- group_2 链路 `FinalClaimExtractService.run -> document_typing.py -> ReviewApplication`
  - authoritative path 已无 diagnosis 指定的 topic phrases；`typing_notes.genre_evidence` 未再出现 topic-title oracle。✅
  - 但 rerun 结果仍受上游不稳定性影响，paper typing 的下游整体稳定性未收敛。⚠️
  - 收敛：**部分收敛**。
- group_3 链路 `review/relation adjudication -> final/relation/cluster/report materialization`
  - 64 并发已恢复；cache version 升级。✅
  - 但 4 次 same-code rerun 仍出现 `final_claims = 0 / 4 / 0 / 3`，relation/cluster/report 也同步漂移。❌
  - 收敛：**未收敛**。
- group_4 链路 `CrossPaperRelationJudgement -> ClaimClusterBuilding -> ControversyReportWriting -> FinalReportAssembly`
  - fresh reruns 中 controversy 数量为 0；未再输出 `not logically incompatible / CONTRADICT is not justified` 的低质量 controversy。✅
  - 这符合 diagnosis-v40 “若只有 REFINE 而无真实冲突，controversy 可以为 0”。✅
  - 收敛：**已收敛**。
- group_5 链路 `RepresentativeClaimWriting -> FinalReportAssembly`
  - fallback 已增强，部分 clusters 可通过 authoritative claim/evidence salvage。✅
  - 但 fresh reruns `68d0...` 与 `a5eb...` 仍分别有 `representative_generation_failed`（3 个 cluster / report blocked）。❌
  - 收敛：**未收敛**。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `fresh authoritative rerun 中，不存在任何 final_release_checks_review_application 记录同时满足 ready_for_final=true 且任一 checks[].blocking=true && passed=false。` | ✅ 通过 | 检查 `9a6c...`、`68d0...`、`a5eb...` `analysis-snapshot.json`，均为 0 条 | - |
| group_1 | `凡 triggered_signal_codes 命中 review_or_contextual_summary / not_current_paper_primary_finding / ownership_context_blocked / not_a_direct_result_statement 的 row，要么 blocking_signal_codes 包含对应阻断 code 且 ready_for_final=false，要么 row 被降到 context_claims_reference_context 且不进入 final_claims_semantic_deduplication。` | ✅ 通过 | `9a6c...` / `68d0...` contextual rows 抽查全部满足 | - |
| group_1 | ``8a9f...` 同型 bad finals ... 不再出现在 fresh rerun 的 final_claims_semantic_deduplication 中。` | ✅ 通过 | 4 次 fresh rerun 搜索 `claim_text` 均未命中这三条样本 | - |
| group_1 | `fresh rerun 中每条 final 的 warning_signal_snapshot 与对应 gate row 的 triggered_signal_codes/blocking_signal_codes 一致继承。` | ✅ 通过 | `68d0...` 程序化比对 `warning_snapshot_matches True` | - |
| group_2 | `authoritative path grep 不再命中 强化降糖|个体化管理|individualizing glycemic targets|optimal hemoglobin a1c targets。` | ✅ 通过 | 代码 grep 无命中 | - |
| group_2 | `fresh rerun 中 paper_profiles_document_typing.typing_notes.genre_evidence ... 不再出现 topic-title oracle。` | ✅ 通过 | `68d0...` 程序化检查 `paper_profiles_document_typing`，无 bad genre evidence | - |
| group_2 | `被该 hardcode 影响的 paper 不再仅因标题短语而被判为 clinical_discussion 并放大 allowed_final_claim_roles。` | ✅ 通过 | `document_typing.py` 逻辑已删除 topic phrase；`clinical_discussion` 不再放开 final role | - |
| group_3 | `同代码、同 source-run、同 query，连续两次 fresh authoritative rerun 的 final_claims_semantic_deduplication stable signature 集完全一致。` | ❌ 未通过 | `9a6c...=[]` vs `68d0...=[4]` vs `6d3d...=[]` vs `a5eb...=[3]` | rerun drift 仍严重 |
| group_3 | `两次 rerun 的 cross_paper_relations_cross_paper_relation_judgement stable relation signature 集完全一致。` | ❌ 未通过 | relation signatures `[] / [1] / [] / [1]` | rerun drift 仍严重 |
| group_3 | `两次 rerun 的 claim_clusters... stable_member_signature、controversy_reports... stable_controversy_signature、final_reports...report_status/failure_reason 全部一致。` | ❌ 未通过 | clusters `0 / 4 / 0 / 2`；report `failed / blocked / failed / blocked` | rerun drift 仍严重 |
| group_3 | `execute 用于验收的 relation/review rerun 不再使用人为压低的并发。` | ✅ 通过 | `review_application.py` `_REVIEW_L2_CONCURRENCY = 64`；`cross_paper_relation_judgement.py` `_L2_PAIR_CONCURRENCY = 64` | - |
| group_4 | `fresh rerun 的每条 controversy 都能回链到 relation 层中真正表示 incompatibility 的 pair；不再存在 current_resolution 明写 not logically incompatible / CONTRADICT is not justified 的 controversy。` | ✅ 通过 | 4 次 fresh rerun 均 `controversy_reports=0` | - |
| group_4 | `若 relation 层只有 REFINE 而无真实冲突，controversy 数量可以为 0，但不得再输出低质量 controversy。` | ✅ 通过 | `68d0...` / `a5eb...` relation 有输出但 controversies 为 0 | - |
| group_4 | `controversy 文本仍不出现 human shorthand/topic oracle。` | ✅ 通过 | 无 controversy rows；代码 grep 无 shorthand 注入 | - |
| group_5 | `fresh rerun 中 surviving single-claim clusters 不再出现 representative_generation_failed。` | ❌ 未通过 | `68d0...` report blocked；`a5eb...` report blocked；failure_reason 均为 `representative_generation_failed` | fallback 仍不足 |
| group_5 | `每条 representative 都能回链到至少一条 authoritative final claim 或 authoritative final evidence。` | ✅ 通过 | 存活 cluster detail 均仍通过 authoritative claim/evidence 路径生成 | - |
| group_5 | `final_reports_final_report_assembly 不再仅因 representative_generation_failed 被 blocked。` | ❌ 未通过 | `68d0...` / `a5eb...` final report rows 仍 `failure_reason=representative_generation_failed` | fallback 仍不足 |

## 10. commit 记录
- `28b52cc` — `tighten final gate semantics per PRD`
- `5403227` — `restrict controversy outputs and improve representative fallback`
- `8e75014` — `tighten topic-drift blockers in review application`

## 11. 已解决的 blocking issues
- `A40-B1`：**代码层与 fresh 验证已解决**。authoritative path 不再含 diagnosis-v40 指定的 topic-specific hardcode；typing evidence 不再使用 topic-title oracle。
- `A40-B3`：**已解决**。fresh reruns 中未再发现 `ready_for_final=true` 且 blocking checks 失败的 gate self-contradiction；context-triggered rows 现已 fail-close。
- `A40-B6`：**已解决**。fresh reruns 未再输出“not logically incompatible”的低质量 controversy；controversy 为 0 时保持语义诚实。

## 12. 未解决的问题
- `A40-B2`：仍未收敛。fresh reruns 仍可能产出 non-authoritative/topic-drift final，例如 `a5eb...` 中 `Nowadays, also the US Food and Drug Administration ...` 仍进入 final。
- `A40-B4`：仍未收敛。same-code reruns 的 final/relation/cluster/report formal view 仍大幅漂移。
- `A40-B5`：仍未收敛。代表句 fallback 虽增强，但 `68d0...`、`a5eb...` 报告仍被 `representative_generation_failed` 阻断。

## 13. 分歧说明
- 与 diagnosis-v40 无 PRD 方向分歧；本轮按其 fix_order 执行。
- 但 group_3 的“把 stability 收回 formal materialization contract”尚未完成。当前选择是先落实 diagnosis-v40 已明确点名的可证实缺陷（gate semantics、hardcode、controversy criterion、并发恢复、fallback 强化），再用 fresh rerun 证明剩余 instability 仍存在，而不伪称已收敛。
