# execute-report-v36

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v35.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v35.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v35.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户约束（原文保留并传递到下轮 audit）：
  - `关键修正：`
  - `争议是"强化降糖 vs 个体化管理"`
  - `这个争议不应该是硬编码，我的意思是，把争议是"强化降糖 vs 个体化管理"这个争议拿来当测试，我需要的是在给定文献的情况下在最终图构建和结果输出可以自动涌现出争议，我的自然语言表述没有那么精确，大体是这个意思，具体看PRD`
  - `这个要传递到下轮的audit`

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则 / §全局数据流：`FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 是正式主链；失败不得伪装成功。
- L1 `shared-semantics.md` §失败与阻断语义 / §禁止混淆：`quality_flags` 不能替代阻断；`final_claims_semantic_deduplication` 必须保持 authoritative final set 语义。
- L2 `object-lifecycle-table.md` §ClaimRelationBuild / §ReportAssemble：`cross_paper_relations_cross_paper_relation_judgement`、`claim_clusters_claim_cluster_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly` 必须彼此一致且可回链。
- L3 `PSQL-Schema-Registry.md` §ClaimRelationBuild / §ReportAssemble：`cross_paper_relations_cross_paper_relation_judgement.explanation/dimension_comparison`、`final_reports_final_report_assembly.report_status/failure_reason` 必须真实承载状态。
- L4 `static-file-tree.md` §1/§2：改动文件继续留在既有 stage 目录内；单文件不得超过 1000 行，`review_application.py` 已到 809 行，属 ⚠️ 接近预算。
- L5 `acceptance-standards.md` §4.1/§4.2：关系判定必须来自真实 pair 语义，不得依赖 topic-specific oracle。
- L5 `acceptance-standards.md` §6.3/§6.4/§7.1/§7.4：争议报告必须具备双侧 claim/evidence basis；缺失时只能 `blocked|incomplete`。
- L5 `acceptance-standards.md` §8.2：`final_claims -> relations -> controversies -> final_report` 必须是 same-code rerun 稳定视图。
- L6 `ClaimRelationBuild/index.md` §正式传递原则：`ReportAssemble` 只能消费正式 graph / relation / confidence 输出。
- L6 `ReportAssemble/index.md` §交付条件：报告层只能消费成功完成且可审查的上游正式对象。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务 / §质量要求 / §幂等设计：关系精判必须基于当前 pair 语义；相同 pair 重跑覆盖旧判断。
- L7 `ReportAssemble-{claim-cluster-building,controversy-report-writing,final-report-assembly}.md`：争议必须建立在冲突 claim/evidence 上；缺关键子结果必须 blocked。
- L7 `FinalClaimExtract-{review-application,semantic-deduplication}.md` §幂等设计：review/final set 重跑必须重建稳定 authoritative 视图。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/candidate_triage.py` | 修改 | 删除 glycemic-target topic tags / policy_position topic oracle | L5 §4.1/§4.2；L7 CrossPaperRelationJudgement | 206 | ✅ 安全 |
| `server/stages/claim_relation_build/boundary_comparison.py` | 修改 | 候选对与 same-question 改为 generic lexical/semantic anchor，不再用 topic tags | L5 §4.1/§4.2；L7 CrossPaperRelationJudgement | 451 | ✅ 安全 |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | 去除 shared_topic_tags 旁路并串行化 L2 pair judgement | L5 §4.1/§8.2；L7 CrossPaperRelationJudgement §幂等设计 | 217 | ✅ 安全 |
| `server/stages/claim_relation_build/l2_semantic_judgement.py` | 修改 | 删除 prompt/payload 中 glycemic-target prior | 用户约束；L5 §4.1/§7.3 | 203 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | 对 review 输入做稳定排序并串行化 L2 review 次序 | L5 §8.2；L7 ReviewApplication §幂等设计 | 809 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | 引入更稳定的 semantic group key 与 keeper 选择 | L5 §8.2；L7 SemanticDeduplication §幂等设计 | 311 | ✅ 安全 |
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | 为 controversy cluster 增加双侧 side-basis blocker | L5 §6.3/§6.4；L7 ClaimClusterBuilding | 498 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | one-sided / 无证据 controversy 改为 blocker，不再输出正式成功对象 | L5 §6.4；L7 ControversyReportWriting | 242 | ✅ 安全 |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | 将 cluster/controversy blockers 纳入 final report fail-close gate | L5 §7.1/§7.4；L7 FinalReportAssembly | 376 | ✅ 安全 |
| `server/stages/report_assemble/service.py` | 修改 | 传递 controversy fail-close blockers 到 final report assembly | L6 ReportAssemble §交付条件 | 110 | ✅ 安全 |
| `server/orchestrator/pipeline.py` | 修改 | 更新 blocked report builder 以适配新的 fail-close 参数 | L0 主链失败显式化；L7 FinalReportAssembly | 716 | ✅ 安全 |

## 4. PRD 对齐说明
- `ClaimRelationBuild` 改动：删除 `topic_tags/policy_position` 与 glycemic-target prompt prior，关系候选与 same-question 现在只消费 intervention / outcome / comparator / population / lexical anchor / 当前 pair 文本语义；对应用户约束与 L5 §4.1/§4.2。
- `ReportAssemble` 改动：争议正式成功条件改成双侧 claim/paper/evidence basis 都非空；否则生成 blocker 并由 `final_reports_final_report_assembly.report_status/failure_reason` 暴露失败；对应 L5 §6.4、L6 `ReportAssemble/index.md` §交付条件、L7 FinalReportAssembly §失败处理与恢复。
- `FinalClaimExtract` 改动：本轮只补了稳定排序、串行 L2 调用、稳定 keeper 选择，尝试压缩 rerun 漂移；这是为满足 L5 §8.2 的部分落地。PRD 没有规定具体 canonicalization 算法；本轮选择“稳定输入排序 + 稳定 dedup 选择”而非缓存回放，因为后者在现有 PRD/Schema 中没有正式对象承载。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `移除 ClaimRelationBuild 的 glycemic-target topic-specific priors...` | 删除 `glycemic_target_policy / individualized_target_policy / policy_position / tighter_control / individualized_or_current_goal` 这类 topic-specific 规则 | ✅ 已落地 | `candidate_triage.py`、`cross_paper_relation_judgement.py`、`l2_semantic_judgement.py` | - |
| group_1 | candidate pair / same_question / relation judgement 只来自通用 intervention/outcome/comparator/population/evidence 边界与当前 pair 语义 | ✅ 已落地 | `boundary_comparison.py`、`cross_paper_relation_judgement.py`、`l2_semantic_judgement.py` | - |
| group_1 | explanation/current_resolution 不得出现 topic-specific policy oracle 话术 | ✅ 已落地 | fresh rerun explanations/report 已无 `glycemic target policy`；代码路径为 `l2_semantic_judgement.py` + `explanation.py` | - |
| group_2 `把 controversy 的正式完成条件改成双侧必须各自至少有可回链的 claim/paper/evidence basis...` | `ClaimClusterBuilding` 不能把 contradiction cluster 只产出 side_a | ✅ 已落地 | `claim_cluster_building.py` 新增 `invalid_controversy_side_basis` blocker | - |
| group_2 | `ControversyReportWriting` 不能把空侧写成正式成功争议 | ✅ 已落地 | `controversy_report_writing.py` 新增 `controversy_report_blockers` 并停止输出正式 controversy row | - |
| group_2 | `FinalReportAssembly` 必须在 controversy 任一侧为空或 evidence refs 不足时输出 `blocked|incomplete` | ✅ 已落地 | `final_report_assembly.py` + `service.py` + `pipeline.py` | - |
| group_3 `把 authoritative final set 的形成改成 rerun-stable contract...` | 引入稳定排序 | ✅ 已落地 | `review_application.py` | - |
| group_3 | 引入稳定判定归一化 / 稳定 keeper 选择 | ⚠️ 部分落地 | `semantic_deduplication.py` | same-code full rerun 仍漂移，见 §12 |
| group_3 | 使同代码同 source-run 同 query rerun 形成同一批 `final_release_checks -> final_claims` 视图 | ❌ 未收敛 | fresh rerun `2b40761c...` vs `165f56c8...` 仍 `finals=12 vs 10` | live upstream/review 仍有漂移，见 §12 |

what_not_to_do 对账：
- group_1 `不要把中文短语删掉但保留英文/枚举型 glycemic-target oracle...` -> ✅ 未违反
- group_1 `不要把 topic-specific prior 挪到 boundary/explanation/quality_flags 里继续生效` -> ✅ 未违反
- group_1 `不要在 report 层改文案掩盖 relation 层先验` -> ✅ 未违反
- group_2 `不要只把 side_b 文案改得更好看` -> ✅ 未违反
- group_2 `不要保留 one-sided controversy 再靠报告注释解释` -> ✅ 未违反
- group_2 `不要把无对侧 basis 的 controversy 从报告中静默删除并继续 completed` -> ✅ 代码上未违反；synthetic fail-close 验证已阻断。fresh rerun 因无正式 controversy rows 未触发该 blocker。
- group_3 `不要通过放宽 audit 口径接受漂移` -> ✅ 未违反
- group_3 `不要只在 report/relation 层对齐签名而忽略 final_claims 本身漂移` -> ✅ 未违反

## 6. 文件结构确认
- `server/orchestrator/pipeline.py`：716 行，✅
- `server/stages/claim_relation_build/boundary_comparison.py`：451 行，✅
- `server/stages/claim_relation_build/candidate_triage.py`：206 行，✅
- `server/stages/claim_relation_build/cross_paper_relation_judgement.py`：217 行，✅
- `server/stages/claim_relation_build/l2_semantic_judgement.py`：203 行，✅
- `server/stages/final_claim_extract/review_application.py`：809 行，⚠️ 接近预算但未超 L4 1000 行上限
- `server/stages/final_claim_extract/semantic_deduplication.py`：311 行，✅
- `server/stages/report_assemble/claim_cluster_building.py`：498 行，✅
- `server/stages/report_assemble/controversy_report_writing.py`：242 行，✅
- `server/stages/report_assemble/final_report_assembly.py`：376 行，✅
- `server/stages/report_assemble/service.py`：110 行，✅

## 7. 验证结果
1. `python -m py_compile ...`
   - 结果：通过。
   - 覆盖：改动模块语法/导入链正确。
2. `python - <<'PY' ... scan relation code for glycemic-target priors ... PY`
   - 结果：`server/stages/claim_relation_build/*.py` 对 `glycemic_target_policy|individualized_target_policy|policy_position|tighter_control|individualized_or_current_goal|cautious_tightening|glycemic target policy` 无命中。
   - 覆盖：group_1 check 1。
3. `python scripts/run_authoritative_topic_acceptance.py --target-run-id 026cae27-... --mode full_acceptance`
   - 结果：`finals=11 relations=9 controversies=0 report_status=completed`。
4. `python scripts/run_authoritative_topic_acceptance.py --target-run-id 3514763e-... --mode full_acceptance`
   - 结果：`finals=14 relations=12 controversies=0 report_status=blocked failure_reason=representative_generation_failed`。
5. `python scripts/run_authoritative_topic_acceptance.py --target-run-id 2b40761c-... --mode full_acceptance`
   - 结果：`finals=12 relations=16 controversies=0 report_status=completed`。
6. `python scripts/run_authoritative_topic_acceptance.py --target-run-id 165f56c8-... --mode full_acceptance`
   - 结果：`finals=10 relations=6 controversies=0 report_status=blocked failure_reason=representative_generation_failed`。
7. `python - <<'PY' ... summarize rerun outputs and drift ... PY`
   - 关键输出：四次 fresh rerun explanations/report 均 `oracle_phrase=False`；但 last-two `finals=12 vs 10`、`relations=16 vs 6`、`intersection_last_two_finals=5`。
   - 覆盖：group_1 check 2；group_1/group_3 rerun stability check。
8. `python - <<'PY' ... synthetic one-sided controversy fail-close ... PY`
   - 关键输出：`controversies 0`、`blockers [... side_b_missing_claim_basis ...]`、`report_status=blocked`。
   - 覆盖：group_2 fail-close contract；证明不再允许 one-sided controversy 成为 completed report。

未覆盖项：fresh authoritative rerun 没有再形成正式 controversy row，因此 group_2 的“双侧 controversy 回链”只能通过 synthetic fail-close 与代码检查证明 fail-close，不能证明 query 下 controversy 已自动恢复涌现。

## 8. 链路回归结论
- group_1 链路 `final_claims -> candidate triage -> same-question judgement -> L2 relation -> explanation/report`
  - 代码扫描与 4 次 fresh rerun 均确认：不再出现 glycemic-target topic oracle 词条；`explanation/current_resolution/final_report` 无 `glycemic target policy`。✅
  - 但 rerun relation counts 仍 `9/12/16/6` 漂移，且 contradiction 目前坍塌为 `0`。❌ 未收敛。
- group_2 链路 `relations -> claim_clusters.side_basis -> controversy_reports -> final_report`
  - synthetic one-sided controversy 输入现在会生成 `controversy_report_blockers` 并令 final report `blocked`。✅
  - fresh rerun 不再产出 `side_b=0` controversy row；当前是 `controversies=0`。✅（原症状消失）
  - 但 query 级真实链路没有恢复可审查 controversy，full-chain 收敛仍未达成。❌ 未收敛。
- group_3 链路 `normalized_claims -> review_application -> final_release_checks -> semantic_deduplication -> final_claims`
  - 稳定排序与串行 L2 已落地；dedup keeper 选择也改为 deterministic。✅
  - fresh rerun 仍 `finals=11/14/12/10` 漂移，`report_status` 也在 `completed/blocked` 间漂移。❌ 未收敛。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `server/stages/claim_relation_build/` 内不再存在 glycemic-target-specific oracle 标记或 policy 立场硬编码 | ✅ | grep/代码扫描无命中 | - |
| group_1 | fresh same-chain rerun 的 explanation/current_resolution 不再出现 `glycemic target policy` 或等价 oracle 语句 | ✅ | 4 次 fresh rerun 均 `oracle_phrase=False` | - |
| group_1 | 同代码连续两次 rerun 中，relation count 与 stable controversy signature 集不能再因 topic-specific prior 漂移 | ❌ | latest rerun `relations=16 vs 6`；两次都 `controversies=0`，但 relation view 仍显著漂移 | rerun 稳定性未解决 |
| group_2 | 每条 controversy 都必须同时拥有非空 `side_a` / `side_b` claim/paper/evidence basis；否则不得作为正式成功对象输出 | ✅ | synthetic fail-close：one-sided input 输出 `controversies=0` 且 blocker=`side_b_missing_claim_basis` | - |
| group_2 | 若存在 one-sided controversy，`report_status` 必须 `blocked` 或 `incomplete` | ✅ | synthetic fail-close：`report_status=blocked`、`failure_reason=side_b_missing_claim_basis` | - |
| group_2 | fresh rerun 的最终 controversy 段落必须能回链到双方 final_claim_ids 与 evidence_refs | ❌ | latest fresh rerun `controversies=0` | query 级真实 controversy 未形成 |
| group_3 | 连续两次 authoritative rerun 的 `final_claims_semantic_deduplication` 数量与 stable claim signature 集完全一致 | ❌ | `2b40761c... finals=12` vs `165f56c8... finals=10`；交集仅 5 | rerun 稳定性未解决 |
| group_3 | 两次 rerun 的 `final_release_checks.ready_for_final/checks` 对同一 reviewed claim 不能前后矛盾 | ❌ | full-chain rerun 上游 `reviewed_claims/final_release_checks` 集合本身漂移，未形成一致对齐集 | rerun 稳定性未解决 |
| group_3 | 两次 rerun 的 `final_claims -> relations -> controversies -> final_report` 必须形成同一批 formal outputs | ❌ | `finals=12 vs 10`、`relations=16 vs 6`、`report_status=completed vs blocked` | rerun 稳定性未解决 |

## 10. commit 记录
- `3c6a280` — `remove relation oracle and fail-close controversy outputs`

## 11. 已解决的 blocking issues
- `A35-B1`：已解决。硬编码 glycemic-target topic oracle 已从 `ClaimRelationBuild` 候选门、same-question judgement、L2 prompt/payload 中移除；fresh rerun explanation/report 不再出现该 oracle 话术。
- `A35-B3`：**原始症状已解决**。fresh rerun 不再出现 `side_b=0 claims / 0 papers / 0 evidence refs` 的正式 controversy；代码层 synthetic fail-close 已证明 one-sided controversy 会被 blocker 阻断而非 completed。

## 12. 未解决的问题
- `A35-B2`：未解决。same-code full_acceptance rerun 仍显著漂移：`026cae27... finals=11/relations=9`、`3514763e... finals=14/relations=12`、`2b40761c... finals=12/relations=16`、`165f56c8... finals=10/relations=6`。
- query 级真实 controversy 目前没有自动恢复：4 次 fresh rerun 均 `controversies=0`，这说明虽然 topic-specific oracle 被移除、one-sided controversy 被 fail-close，但真正可审查的 controversy 仍未重新涌现。
- latest rerun 仍出现 `representative_generation_failed`（`3514763e...`、`165f56c8...`），使 final report 在 `completed/blocked` 间漂移。
- `review_application.py` 已到 809 行；虽未超 L4 上限，但若下一轮继续扩展 rerun-stability 逻辑，应优先拆分。

## 13. 分歧说明
- 与 diagnosis-v35 无实质方向分歧：仍按 group_1 -> group_2 -> group_3 落地。
- 本轮对 group_3 的实现选择是“稳定排序 + 串行 L2 + 稳定 dedup keeper”，而不是引入跨 run 历史回放缓存。原因：当前 PRD/Schema 明确注册了 authoritative current-run objects，但未注册“历史 rerun canonical replay object”；因此先选择不增加新的正式对象名。
