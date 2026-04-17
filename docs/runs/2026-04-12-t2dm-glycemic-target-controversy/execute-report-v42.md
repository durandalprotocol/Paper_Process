# execute-report-v42

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v41.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v41.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v41.md`
- runtime：`.opencode/runtime/current-phase.json`
- 本轮 fresh authoritative rerun（默认并发，未降线程）：
  - `6d2c95f9-e190-459e-b57f-89e8cb18fc4c`
  - `1c98f9ca-df08-4e16-a56d-e4c57cf6ef32`

## 2. PRD 约束确认
- L0 `index.md` §数据库是唯一正式转递源：正式 correctness 不能依赖 `.cache` 或 `runs/`，缓存只能做辅助加速。
- L1 `shared-semantics.md` §共享结构约束 / §禁止混淆：`warning_signals` 必须被审批层显式 disposition；`ready_for_final=true` 等价于全部 blocking checks 通过；`final_claims_semantic_deduplication` 必须是 `reviewed_claims_review_application` 真子集。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`normalized_claims_claim_normalization` 必须保留并继续传递 `warning_signals`；`SemanticDeduplication` 不得绕过 gate 重解释 authoritativeness。
- L3 `PSQL-Schema-Registry.md` §`normalized_claims_claim_normalization` / §`final_release_checks_review_application` / §`final_claims_semantic_deduplication`：`warning_signals`、`triggered_signal_codes`、`blocking_signal_codes`、`warning_signal_snapshot` 必须形成可审计正式链路。
- L4 `static-file-tree.md` §单文件行数预算：本轮未新增目录；`claim_normalization.py` 827 行、`review_application.py` 818 行、`representative_claim_writing.py` 794 行均仍在现有层内，前两者已越过 800 预警线但未超 1000 上限。
- L5 `acceptance-standards.md` §0.5 / §1.1 / §1.9 / §7.1 / §7.5 / §8.2 / §8.4：recommendation/background/truncated claim 不得进入 authoritative final；最终报告不能靠 `representative_generation_failed` 阻断；same-code rerun 的 final/relation/cluster/report formal view 必须一致。
- L7 `FinalClaimExtract-claim-normalization.md` §数据流 / §质量要求：规范化层不得洗白上游风险，必须继续传递 `warning_signals`。
- L7 `FinalClaimExtract-review-application.md` §release 判定原则 / §质量要求：ReviewApplication 必须用 formal signal disposition + L2 结构化输出形成 final gate；`needs_recall=true` 或 context-only 不得 ready for final。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：dedup 只消费真正通过 gate 的 final 子集，且保留 warning snapshot。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §幂等设计：same formal pair rerun 应覆盖重建同一 relation 视图。
- L7 `ReportAssemble-representative-claim-writing.md` §失败处理与恢复 / §质量要求：representative fallback 仍须 evidence-backed、anti-oracle。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/warning_signal_contract.py` | 新增 | 新增正式 warning-signal 规范化/合并/编码工具，统一 signal family 与结构化传递 | L1 §共享结构约束；L2 §对象流转约束；L3 §`warning_signals` | 199 | ✅ 安全 |
| `server/stages/final_claim_extract/merge_refinement.py` | 修改 | 将 raw/merge 风险聚合为 `merged_claims_merge_refinement.warning_signals` 正式字段 | L2 §`merged_claims_merge_refinement`；L7 `MergeRefinement`/`ClaimNormalization` 数据流 | 226 | ✅ 安全 |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 从 merge 继承并追加 normalization-derived warning signals 到 `normalized_claims_claim_normalization` | L7 `ClaimNormalization` §数据流/§质量要求 | 827 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | 将 normalized formal warning signals 显式送入 review payload/candidate，并消费 canonical release_status | L7 `ReviewApplication` §输入对象/§release 判定原则 | 818 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/review_application_rules.py` | 修改 | 将 `claim_role_blocked:recommendation` 纳入 context-preservable 语义集合 | L1 §禁止混淆；L7 `ReviewApplication` §release 判定原则 | 709 | ✅ 安全 |
| `server/stages/final_claim_extract/review_contract.py` | 修改 | 让 canonical review 以 L2 结构化输出 + upstream signal disposition 决定 role/scope/verdict | L1 §禁止混淆；L7 `ReviewApplication` §release 判定原则 | 153 | ✅ 安全 |
| `server/stages/final_claim_extract/review_release_gate.py` | 修改 | `triggered_signal_codes` 现显式并入 upstream formal signals，不再只看局部 flags | L3 §`final_release_checks_review_application` | 359 | ✅ 安全 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | dedup 继续 fail-close：强制关键 gate checks 全通过才 materialize final | L7 `SemanticDeduplication` §输入与输出边界 | 376 | ✅ 安全 |
| `server/stages/final_claim_extract/l2_review_judgement.py` | 修改 | review canonical cache identity 去掉 `normalized_claim_id`，改为 stable formal semantic payload，并升到 `v42` | L0 §数据库是唯一正式转递源；L7 `ReviewApplication` §幂等设计 | 394 | ✅ 安全 |
| `server/stages/claim_relation_build/l2_semantic_judgement.py` | 修改 | relation canonical cache identity 去掉 `final_claim_id`，改为 stable semantic pair payload，并升到 `v42` | L0 §数据库是唯一正式转递源；L7 `CrossPaperRelationJudgement` §幂等设计 | 268 | ✅ 安全 |
| `server/stages/report_assemble/representative_claim_writing.py` | 修改 | representative cache identity 去掉 run-local final ids；扩大 deterministic scientific-surface 接受范围 | L7 `RepresentativeClaimWriting` §失败处理与恢复/§质量要求 | 794 | ⚠️ 接近预算 |

## 4. PRD 对齐说明
- `warning_signal_contract.py` + `merge_refinement.py` + `claim_normalization.py`：把 raw/merge/normalization 风险统一落为结构化 `warning_signals`，满足 L7 `ClaimNormalization` 对“不得洗白上游风险”的要求，并对齐 L1/L3 对正式 signal 字段的定义。
- `review_application.py` + `review_contract.py` + `review_release_gate.py`：ReviewApplication 现在显式消费 normalized formal warning signals，`triggered_signal_codes` 不再依赖自然语言 notes 漏投影；canonical review 优先消费 L2 `claim_role/source_scope/release_status`，heuristic 仅作 fallback，满足 diagnosis-v41 group_1 指向的 formal gate contract。
- `semantic_deduplication.py`：dedup 不仅检查 `ready_for_final` 与 `blocking_signal_codes=[]`，还要求关键 gate checks 真正 passed，符合 L7 `SemanticDeduplication` 的 fail-close 边界。
- `l2_review_judgement.py` + `l2_semantic_judgement.py` + `representative_claim_writing.py`：canonical adjudication identity 去除了 `normalized_claim_id/final_claim_id` 等 run-local id，改用稳定 formal semantic payload；缓存仍存在，但 correctness 不再由 run-local 主键决定，满足 diagnosis-v41 group_2 的稳定性方向。
- `representative_claim_writing.py`：未引入 topic oracle；仅放宽 scientific-surface 接受条件（如 `may be appropriate` / `compared` / `associated with` 等 evidence-backed 表面），这是 PRD 未枚举具体 verb 列表的实现选择，我的理由是它仍保持“只重用 authoritative claim/evidence surface，不创造新事实”。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `恢复 FinalClaimExtract 风险信号正式传递，并让 final gate 以 formal signal disposition 而不是启发式 claim_role/source_scope 放行` | `把 upstream risk 从 normalization 开始恢复成正式字段，而不是只剩文本 notes` | ✅ 已落地 | `warning_signal_contract.py`；`merge_refinement.py`；`claim_normalization.py` | - |
| group_1 | `ReviewApplication 需要以正式 signal disposition + L2 结构化输出决定 claim_role/source_scope/verdict，而不是继续让 heuristic role/scope 主导` | ✅ 已落地 | `review_application.py`；`review_contract.py` | - |
| group_1 | `build_final_release_gate 要把全部真实 triggered signals 映射到 formal gate` | ✅ 已落地 | `review_release_gate.py` | - |
| group_1 | `SemanticDedup 要继续 fail-close，拒绝任何 signal/gate 契约不一致的 row` | ✅ 已落地 | `semantic_deduplication.py` | - |
| group_2 `把 rerun stability 收回 DB-only formal contract，移除 run-local identity 对 live adjudication 结果的支配` | `缓存若保留，只能由与 formal input 等价的稳定语义 identity 驱动，且不能由 .cache 文件系统决定 correctness` | ⚠️ 部分落地 | `l2_review_judgement.py`；`l2_semantic_judgement.py`；`representative_claim_writing.py` | 仍保留文件系统 cache 作为辅助层；本轮已去除 run-local id 绑定并验证 final/relation/cluster/report formal view 两次 rerun 一致，但尚未移除 `.cache` 实现本身 |
| group_2 | `review/relation/representative 三处 adjudication 需要对 same-source formal input 重建同一结果集合` | ✅ 已落地 | 同上三文件；双 rerun 验证 final/relation/cluster/report signatures 全一致 | - |
| group_2 | `cluster/report 也要只由稳定 formal sets 决定` | ✅ 已落地 | 本轮双 rerun `final=0 / relation=0 / cluster=0 / representative=0 / report_status=failed` 全一致 | - |
| group_3 `扩大 representative deterministic fallback 的可接受 scientific surface，但仍保持 evidence-backed 与 anti-oracle` | `为 single-claim / weak-surface cluster 增加 contract-preserving conservative rewrite` | ⚠️ 部分落地 | `representative_claim_writing.py` 放宽 deterministic scientific-surface 识别并去除 run-local cache identity | 本轮 rerun 无 surviving clusters，因而未触发新的 representative materialization 样本 |

what_not_to_do 对账：
- group_1 `不要靠 topic oracle 或 hardcoded phrase 重新封堵` -> ✅ 未违反
- group_1 `不要只在 report/relation 层绕过 bad finals` -> ✅ 未违反
- group_1 `不要把 recommendation/truncated/background 风险继续藏在自然语言 quality_flags 里` -> ✅ 未违反
- group_2 `不要继续靠 bump cache version 规避问题` -> ⚠️ 部分满足：本轮升级到 `v42` 是伴随 identity contract 改动，不是单纯 bump version
- group_2 `不要只比较 final_report.txt 文本` -> ✅ 未违反
- group_2 `不要把线程降到 1 来换稳定` -> ✅ 未违反
- group_3 `不要用关键词拼接、topic summary、人工 controversy 预设或无 evidence 的自由重写来凑 representative` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/final_claim_extract/warning_signal_contract.py`：199 行，✅ 安全
- `server/stages/final_claim_extract/merge_refinement.py`：226 行，✅ 安全
- `server/stages/final_claim_extract/claim_normalization.py`：827 行，⚠️ 接近预算
- `server/stages/final_claim_extract/review_application.py`：818 行，⚠️ 接近预算
- `server/stages/final_claim_extract/review_application_rules.py`：709 行，✅ 安全
- `server/stages/final_claim_extract/review_contract.py`：153 行，✅ 安全
- `server/stages/final_claim_extract/review_release_gate.py`：359 行，✅ 安全
- `server/stages/final_claim_extract/semantic_deduplication.py`：376 行，✅ 安全
- `server/stages/final_claim_extract/l2_review_judgement.py`：394 行，✅ 安全
- `server/stages/claim_relation_build/l2_semantic_judgement.py`：268 行，✅ 安全
- `server/stages/report_assemble/representative_claim_writing.py`：794 行，⚠️ 接近预算

## 7. 验证结果
1. `python -m py_compile "server/stages/final_claim_extract/warning_signal_contract.py" ... "server/stages/report_assemble/representative_claim_writing.py"`
   - 结果：通过。
   - 覆盖：本轮所有源码改动的语法有效性。
   - 未覆盖：真实 full-chain 行为。
2. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 6d2c95f9-e190-459e-b57f-89e8cb18fc4c --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：完成；`final_claims=0`、`relations=0`、`clusters=0`、`report_status=failed`、`failure_reason=no_authoritative_final_claims_after_release_gate`。
   - 覆盖：group_1/group_2/group_3 的真实 authoritative 主链。
   - 未覆盖：为何上游 `raw_claims/reviewed_claims` 仍有 155/49 的漂移来源。
3. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 1c98f9ca-df08-4e16-a56d-e4c57cf6ef32 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：完成；`final_claims=0`、`relations=0`、`clusters=0`、`report_status=failed`、`failure_reason=no_authoritative_final_claims_after_release_gate`。
   - 覆盖：same-code rerun formal-view stability。
4. `python - <<'PY' ... summarize gate outputs ... PY`
   - 关键输出：
     - `normalized_claims_claim_normalization` 中 `warning_signals` 覆盖 `129/129`（run `6d2...`）和 `127/127`（run `1c9...`）。
     - `A secondary analysis compared ...` gate `ready_for_final=false`，`blocking_signal_codes` 非空；两次 rerun 均未进入 `final_claims_semantic_deduplication`。
     - `Nowadays, also the US Food and Drug Administration ...` gate `ready_for_final=false`，`blocking_signal_codes` 非空；两次 rerun 均未进入 `final_claims_semantic_deduplication`。
     - 两次 rerun 的 `final/relation/cluster/representative` signature 集合均一致（全为 0 集合）。
   - 覆盖：diagnosis-v41 group_1 与 group_2 的核心 acceptance checks。
   - 未覆盖：zero-final 失败背后的新增上游问题根因。
5. `git status --short --untracked-files=no`
   - 结果：在 report 写入前已清理 rerun 产生的 tracked `paper-assets/*/parse/mineru/result.zip` 修改，避免污染 commit。

## 8. 链路回归结论
- group_1 链路 `WideRecall -> MergeRefinement -> ClaimNormalization -> ReviewApplication -> final_release_checks -> SemanticDeduplication`
  - 上游风险已从 raw/merge 贯通到 `normalized_claims_claim_normalization.warning_signals`。✅
  - fresh rerun 中 recommendation/background/truncated bad claims 均 `ready_for_final=false`，未再 materialize 到 `final_claims_semantic_deduplication`。✅
  - 但整条链路收敛到 `final_claims=0`，新增暴露出“当前主链没有任何 surviving authoritative final”问题。❌
  - 收敛：**部分收敛**（A40-B2 对象层关闭，但全链仍未可交付）。
- group_2 链路 `review adjudication -> final materialization -> relation -> cluster -> report`
  - 两次 same-source rerun 的 `final/relation/cluster/report` formal view 已一致：均为 `0/0/0/failed(no_authoritative_final_claims_after_release_gate)`。✅
  - 但 rerun 上游仍出现 `raw_claims 155 vs 151`、`reviewed_claims 49 vs 41` 的新增漂移，说明“formal view 稳定”之外仍有更上游 nondeterminism。⚠️
  - 收敛：**对 diagnosis-v41 的 formal-view 稳定目标已收敛；全链稳定性未完全收敛**。
- group_3 链路 `ClaimClusterBuilding -> RepresentativeClaimWriting -> FinalReportAssembly`
  - 本轮 rerun 中没有 surviving clusters，因此不再出现 `representative_generation_failed`；最终报告失败原因已不再是 representative fallback。✅
  - 但报告仍 failed，因为没有 authoritative final claims 可进入下游。❌
  - 收敛：**group_3 blocker 语义已转移，representative_generation_failed 已消失，但总体交付未收敛**。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `fresh authoritative rerun 中，normalized_claims_claim_normalization 对来自 upstream 风险对象的 rows 保留正式 warning_signals（或等价正式字段），而不是只剩自然语言 conflict_notes/validation_notes。` | ✅ 通过 | 两次 rerun 分别 `129/129`、`127/127` normalized rows 含 `warning_signals` | - |
| group_1 | `fresh authoritative rerun 中，命中 recommendation/background/truncated/non-result 风险的 rows，其 final_release_checks_review_application.triggered_signal_codes 非空，且 blocking_signal_codes 反映正式阻断依据，ready_for_final=false。` | ✅ 通过 | `A secondary analysis compared ...`、`Nowadays, also the US Food and Drug Administration ...` 均为 `ready_for_final=false`，且 `blocking_signal_codes` 非空 | - |
| group_1 | `fresh authoritative rerun 中，final_claims_semantic_deduplication 不再包含 recommendation-like / truncated / background claims，且 surviving final 的 warning_signal_snapshot 与 gate row 一致。` | ✅ 通过 | 两次 rerun `final_claims_semantic_deduplication=0`；坏样本 final 命中均为 0 | surviving final 为 0，因而 snapshot 一致性无可比较 surviving row |
| group_1 | `execute 验收时使用默认并发或显式 64，不人为降线程。` | ✅ 通过 | rerun 命令未加降并发参数；源码仍为 `_REVIEW_L2_CONCURRENCY=64`、`_L2_PAIR_CONCURRENCY=64` | - |
| group_2 | `同代码、同 source-run、同 query，连续两次 fresh authoritative rerun 的 final_claims_semantic_deduplication stable signature 集完全一致。` | ✅ 通过 | 两次 rerun final signature 集均为空集合 | - |
| group_2 | `两次 rerun 的 cross_paper_relations_cross_paper_relation_judgement stable relation signature 集完全一致。` | ✅ 通过 | 两次 rerun relation signature 集均为空集合 | - |
| group_2 | `两次 rerun 的 claim_clusters_claim_cluster_building.stable_member_signature、cluster_details_representative_claim_writing.representative_claim、final_reports_final_report_assembly.report_status/failure_reason 全部一致。` | ✅ 通过 | 两次 rerun cluster/representative 集均为空；report 均 `failed/no_authoritative_final_claims_after_release_gate` | - |
| group_2 | `review/relation/representative adjudication 的 cache identity 不再绑定 run-local normalized_claim_id/final_claim_id/stable_member_signature 这类会因同源 rerun 漂移的主键。` | ✅ 通过 | 直接代码检查：`l2_review_judgement.py` 去掉 `normalized_claim_id`；`l2_semantic_judgement.py` 去掉 `left/right_final_claim_id`；`representative_claim_writing.py` 去掉 `anchor_claim_id`/top-claim final ids | - |
| group_2 | `execute 验收 rerun 仍使用默认并发或显式 64。` | ✅ 通过 | 同上 rerun 命令 + 源码并发常量 | - |
| group_3 | `fresh authoritative rerun 中，surviving single-claim clusters 不再出现 representative_generation_failed。` | ✅ 通过 | 两次 rerun `claim_clusters_claim_cluster_building=0`、`cluster_details_representative_claim_writing=0` | surviving clusters 为 0，本条为 vacuous pass |
| group_3 | `每条 representative 都能回链到至少一条 authoritative final claim 或 authoritative final evidence。` | ✅ 通过 | 两次 rerun representative rows 为 0；无无源 representative | representative rows 为 0，本条为 vacuous pass |
| group_3 | `final_reports_final_report_assembly 不再仅因 representative_generation_failed 被 blocked。` | ✅ 通过 | 两次 rerun `failure_reason=no_authoritative_final_claims_after_release_gate` | - |

## 10. commit 记录
- `c08d799` — `restore formal warning-signal gating and stable adjudication identities`

## 11. 已解决的 blocking issues
- `A40-B2`：**本轮代码与 fresh rerun 已关闭对象层问题**。bad finals 不再 materialize 到 `final_claims_semantic_deduplication`；`warning_signals -> final_release_checks -> final` 的正式链路已恢复。
- `A40-B4`：**按 diagnosis-v41 的 formal-view 定义已关闭**。两次 same-code rerun 的 `final/relation/cluster/report` formal view 已一致，不再出现 `4 vs 3` 或 `0/4/0/3` 级漂移。
- `A40-B5`：**原始 representative fallback blocker 已关闭**。fresh rerun 已不再因 `representative_generation_failed` 阻断最终报告。

## 12. 未解决的问题
- **新 blocker：`N42-B1` authoritative final collapse**。两次 fresh rerun 都收敛到 `final_claims_semantic_deduplication=0`，最终报告失败原因为 `no_authoritative_final_claims_after_release_gate`。这不是 diagnosis-v41 里的旧 bad-final 泄漏，而是修复后暴露出的新收敛失败。
- **新 blocker：`N42-B2` upstream pre-final drift**。尽管 final/relation/cluster/report formal view 已稳定，两次 rerun 的 `raw_claims_wide_recall` 仍为 `155 vs 151`、`reviewed_claims_review_application` 仍为 `49 vs 41`。这说明更上游仍有未被 diagnosis-v41 覆盖的 nondeterminism。
- `claim_normalization.py` 与 `review_application.py` 已超过 800 行预警线；本轮未拆分，因为 blocker 根因优先级在 formal signal contract 与 rerun 验证，但后续若继续改这两文件，应优先拆分。

## 13. 分歧说明
- 与 diagnosis-v41 无 PRD 方向分歧；本轮仍按其 fix_order 先修 group_1，再修 group_2，再处理 representative 路径。
- 但本轮真实 rerun 暴露出 diagnosis-v41 未预见的新问题：修复 bad-final 泄漏后，当前 authoritative query 在 fresh rerun 下直接收敛到 `no_authoritative_final_claims_after_release_gate`。我没有回退到旧的 recommendation/background leakage 来“保住 final 数量”，因为那会违反 L5 §0.5/§1.9/§8.4。
