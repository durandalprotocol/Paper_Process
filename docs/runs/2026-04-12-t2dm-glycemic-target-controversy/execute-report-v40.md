# execute-report-v40

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v39.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v39.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v39.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户绑定约束：`“强化降糖 vs 个体化管理”` 仅是 human shorthand/test oracle，authoritative path 禁止硬编码，controversy 必须从文献语义自动涌现。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则 / §全局数据流：数据库是唯一正式转递源；正式主链必须保持 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`。
- L1 `shared-semantics.md` §共享结构约束 / §禁止混淆：`final_release_checks_review_application` 必须输出 `triggered_signal_codes / blocking_signal_codes / checks[].name/category/blocking/passed/detail`；`ready_for_final=true` 等价于全部 blocking checks 通过；`quality_flags` 不能替代阻断。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`paper_profiles_document_typing -> review -> final_release_checks -> final/context -> final_claims_semantic_deduplication`；`ClaimRelationBuild` 只能消费 `final_claims_semantic_deduplication`。
- L3 `PSQL-Schema-Registry.md` §`paper_profiles_document_typing` / §`reviewed_claims_review_application` / §`final_release_checks_review_application` / §`final_claims_semantic_deduplication`：DocumentTyping 为独立正式对象；reviewed_claims 必须保留 `claim_family_id / granularity_level / raw_claim_ids`；final 必须保留 `warning_signal_snapshot`。
- L4 `static-file-tree.md` §总体约束 / §stage 层：独立子语义应拆成独立模块；单文件接近 800 行应主动拆分。
- L5 `acceptance-standards.md` §0.5 / §1.1 / §1.9 / §8.4：non-authoritative / background / recommendation-like claim 不得进 final；warning 不能替代阻断。
- L5 `acceptance-standards.md` §4.1 / §6.3 / §6.4 / §8.2：关系解释必须可复核；重要争议必须进入 controversy；final/relation/cluster/controversy/report 必须是同一 active formal view。
- L7 `FinalClaimExtract-document-typing.md` / `FinalClaimExtract-review-application.md` / `FinalClaimExtract-semantic-deduplication.md` / `ClaimRelationBuild-cross-paper-relation-judgement.md` / `ReportAssemble-{claim-cluster-building,controversy-report-writing,representative-claim-writing,final-report-assembly}.md`：按 diagnosis-v39 fix_order 实施 group_1~group_6。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/document_typing.py` | 新增 | 落地独立 `DocumentTyping` 模块，单独生成 `paper_profiles_document_typing` | L6 `FinalClaimExtract/index.md`；L7 `FinalClaimExtract-document-typing.md` §模块定位/§数据流 | 200 | ✅ 安全 |
| `server/stages/final_claim_extract/review_release_gate.py` | 新增 | 抽出 final gate schema/materialization，避免 `review_application.py` 继续膨胀 | L4 `static-file-tree.md` §拆分原则；L7 `ReviewApplication` §release 判定原则 | 270 | ✅ 安全 |
| `server/stages/final_claim_extract/service.py` | 修改 | 编排显式改成 `DocumentTyping -> ClaimNormalization -> ReviewApplication` | L2 对象流转约束；L7 `DocumentTyping` §数据流 | 114 | ✅ 安全 |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 移除内联 paper profile 生产，只消费上游 `paper_profiles_document_typing`，并稳定 entity/link ids | L7 `DocumentTyping` §模块边界；L7 `ClaimNormalization`；L5 §8.2 | 798 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | reviewed/gate 输出补齐 lineage 与正式 gate 顶层结构，并对缺失 profile fail-close | L1 §共享结构约束；L3 §reviewed_claims/final_release_checks；L7 `ReviewApplication` §release 判定原则 | 803 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/review_application_rules.py` | 修改 | 把 free-text negative reasons 归一成正式 signal codes/blockers | L1 §warning_signals / §禁止混淆；L5 §0.5/§8.4 | 707 | ✅ 安全 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | final 继承 reviewed/gate lineage 与 `warning_signal_snapshot`，blocking checks 全通才入 final | L3 §final_claims_semantic_deduplication；L7 `SemanticDeduplication` §输入与输出边界 | 366 | ✅ 安全 |
| `server/stages/final_claim_extract/wide_recall.py` | 修改 | raw/evidence/entity/stat ids 改为稳定签名；保留 warning_signals | L5 §8.2；L7 `WideRecall` §质量要求/§幂等设计 | 474 | ✅ 安全 |
| `server/stages/final_claim_extract/embedding_cluster_recall.py` | 修改 | cluster/vector/recall/gap/supplement ids 改为稳定签名 | L5 §8.2；L7 `EmbeddingClusterRecall` / diagnosis-v39 group_3 | 340 | ✅ 安全 |
| `server/stages/final_claim_extract/l2_review_judgement.py` | 修改 | review canonical adjudication cache 升级到 `v40` | L5 §8.2；L7 `ReviewApplication` §幂等设计 | 379 | ✅ 安全 |
| `server/stages/claim_relation_build/l2_semantic_judgement.py` | 修改 | relation canonical adjudication cache 升级到 `v40` | L5 §8.2；L7 `CrossPaperRelationJudgement` §幂等设计 | 262 | ✅ 安全 |
| `server/stages/claim_relation_build/explanation.py` | 修改 | 修复 `INDEPENDENT` explanation 与 `different_question` 自相矛盾文案 | L5 §4.1；L7 `CrossPaperRelationJudgement` §质量要求 | 35 | ✅ 安全 |
| `server/stages/report_assemble/claim_cluster_building.py` | 修改 | controversy cluster 不再只由 `CONTRADICT` 触发；支持 `REFINE + directional tension` | L5 §6.3；L7 `ClaimClusterBuilding` §质量要求 | 547 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | controversy writer 不再只消费 `CONTRADICT`；可消费 auditable controversy-worthy `REFINE` | L5 §6.3/§6.4；L7 `ControversyReportWriting` §质量要求 | 278 | ✅ 安全 |
| `server/stages/report_assemble/representative_claim_writing.py` | 修改 | 放宽 authoritative fallback 的实体契约，保留 deterministic fallback 并升级 representative cache 版本 | L7 `RepresentativeClaimWriting` §核心任务/§质量要求 | 691 | ✅ 安全 |

## 4. PRD 对齐说明
- `document_typing.py` + `service.py`：按 L7 `FinalClaimExtract-document-typing.md` 把 `paper_profiles_document_typing` 从 `claim_normalization.py` 中拆出，形成独立模块和独立编排入口，修复 A39-B1 的真实边界缺失。
- `review_application.py` + `review_release_gate.py` + `review_application_rules.py`：把 review/gate 输出恢复到 L1/L3 formal contract；`checks[]` 全部落成 `name/category/blocking/passed/detail`，并把 `triggered_signal_codes/blocking_signal_codes` 作为正式顶层字段输出；任何 free-text 已明确否定 final 资格的场景都被归一为 fail-close blocker。
- `review_application.py`：`reviewed_claims_review_application` 现在正式写出 `claim_family_id / granularity_level / raw_claim_ids`，且 profile 缺失时不再默认 `clinical_research/abstract_only`，而是通过 gate fail-close。
- `semantic_deduplication.py`：只继承 reviewed/gate 的 formal lineage，不再重发明 family/granularity；同时保留 `warning_signal_snapshot`，满足 L3 与 L7 `SemanticDeduplication` 要求。
- `wide_recall.py` + `embedding_cluster_recall.py` + cache `v40`：把稳定契约上移到 raw/intermediate/materialization 层，避免 rerun 仅稳定 provider cache 而上游 id 仍漂移；这直接对齐 diagnosis-v39 group_3。
- `explanation.py` + `claim_cluster_building.py` + `controversy_report_writing.py`：修 relation explanation 的 formal-boundary 文案矛盾，并把 controversy entry 从“仅 CONTRADICT”扩到“auditable contradiction + auditable strong refine disagreement”；仍未引入任何 topic-specific oracle。
- `representative_claim_writing.py`：没有硬改 report 占位文本，而是在 authoritative representative fallback 上放宽实体契约，保持“必须能回链 claim/evidence”的 PRD 要求。PRD 未规定唯一 rewrite 算法；本轮选择继续走 deterministic authoritative fallback，而不是注入 topic-specific summary oracle。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `收紧 FinalClaimExtract authoritative-final contract，并补齐 review/gate/final 的正式 schema 与 lineage 字段` | `ReviewApplication 要把 candidate signals 和 free-text negative reasons 正式归并为 triggered_signal_codes/blocking_signal_codes 与 blocking checks` | ✅ 已落地 | `review_application.py` + `review_release_gate.py` + `review_application_rules.py` | - |
| group_1 | `任何 detail 已明确否定 final 资格的 check 必须 passed=false` | ✅ 已落地 | `review_release_gate.py` 统一 blocking checks；`review_application_rules.py` 归一 negative reasons | - |
| group_1 | `reviewed_claims 要补齐 family/granularity/raw lineage` | ✅ 已落地 | `review_application.py` 写入 `claim_family_id / granularity_level / raw_claim_ids` | - |
| group_1 | `SemanticDeduplication 只能继承而不能重发明这些正式字段，并必须保留 warning snapshot` | ✅ 已落地 | `semantic_deduplication.py` | - |

what_not_to_do 对账：
- `不要只在 report/relation 层绕过 bad finals` -> ✅ 未违反
- `不要继续用 quality_flags 暗示问题但让 ready_for_final=true` -> ✅ 代码层已修正为 gate fail-close；但 fresh authoritative rerun 尚未完成，故结果层仍待验证
- `不要在 dedup 层重新定义 gate 语义或洗掉上游 signals` -> ✅ 未违反

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_2 `把 DocumentTyping 从 ClaimNormalization 中拆成真实独立模块与独立编排边界` | `新增独立 document_typing.py，由 FinalClaimExtractService 显式先跑 paper-level typing，再把 paper_profiles_document_typing 传给 ReviewApplication` | ✅ 已落地 | `document_typing.py` + `service.py` | - |
| group_2 | `ClaimNormalization 不再承担 paper profile 生产` | ✅ 已落地 | `claim_normalization.py` | - |
| group_2 | `ReviewApplication 对缺失 profile 必须显式 failed/blocked，而不是默认 clinical_research` | ✅ 已落地 | `review_application.py` | - |

what_not_to_do 对账：
- `不要只是把现有函数改名后继续留在 claim_normalization.py` -> ✅ 未违反
- `不要让 ReviewApplication 在 profile 缺失时静默回退默认 genre` -> ✅ 未违反

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_3 `补 rerun-stable formal materialization contract，而不是只缓存 provider judgement` | `raw/intermediate/final/pair/member 等对象都要使用稳定签名与覆盖语义` | ✅ 已落地 | `wide_recall.py` + `embedding_cluster_recall.py` + existing stable final ids | - |
| group_3 | `provider cache 只能作为辅助，formal object 稳定性必须由 stage 内 stable identity + overwrite contract 保证` | ✅ 已落地 | stable ids + cache version bump `v40` in review/relation/representative adjudication modules | - |
| group_3 | `不要引入 topic-oracle 来人为收敛结果` | ✅ 已落地 | authoritative path 无 query-oracle 注入 | - |

what_not_to_do 对账：
- `不要只稳定 UUID 排序或 final_report.txt` -> ✅ 未违反
- `不要继续把 .cache 文件缓存当成 formal contract 的替代` -> ✅ 未违反
- `不要引入 topic-oracle 来人为收敛结果` -> ✅ 未违反

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_4 `修 relation explanation 与 controversy formation 的独立下游语义缺陷` | `先修 relation explanation 的自相矛盾模板` | ✅ 已落地 | `claim_relation_build/explanation.py` | - |
| group_4 | `不能只把 CONTRADICT 当作唯一争议入口；需要让重要 unresolved/strong-refine disagreement 在 cluster 与 controversy writer 两层都有正式可审查落点` | ✅ 已落地 | `report_assemble/claim_cluster_building.py` + `controversy_report_writing.py` | - |

what_not_to_do 对账：
- `不要通过 topic-specific query phrase 直接制造 controversy` -> ✅ 未违反
- `不要把无关 pair 夸大成争议以追求 controversy 数量` -> ✅ 仅对 `REFINE + directional tension` 开放 controversy-worthy 路径，未把普通 `REFINE` 全量升级

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_5 `补 surviving single-claim cluster 的 representative deterministic fallback robustness` | `当原 claim/evidence 是 current-paper authoritative finding 但 provider 给出 non-scientific 输出时，模块仍要能落一条可回链的科学 representative` | ⚠️ 部分落地 | `representative_claim_writing.py` 放宽 fallback 的实体契约并保留 authoritative passthrough | 本轮未新增独立 conservative rewrite 句法器；仍依赖 authoritative claim/evidence surface 足够可发布 |

what_not_to_do 对账：
- `不要把成员列表或关键词堆砌冒充 representative` -> ✅ 未违反
- `不要在没有 claim/evidence 回链的情况下自造新事实` -> ✅ 未违反

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_6 `keep anti-hardcoding / anti-oracle guardrail throughout` | `authoritative path 当前未注入 强化降糖 / 个体化管理，下一轮 execute 仍必须证明 controversy 来源于文献语义，而不是 query phrase/oracle` | ✅ 已落地 | authoritative path code search 仍无 shorthand 注入 | fresh full_acceptance rerun 未完成，fresh outputs 侧证据暂缺 |

what_not_to_do 对账：
- `Do not hardcode the controversy phrase or inject topic-specific priors/oracles.` -> ✅ 未违反
- `Do not relax fail-close semantics.` -> ✅ 未违反
- `Do not patch report text only.` -> ✅ 未违反
- `Do not bypass schema/lineage requirements to make audit easier.` -> ✅ 未违反
- `Keep DB-only formal handoff.` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/final_claim_extract/document_typing.py`：200 行，✅
- `server/stages/final_claim_extract/review_release_gate.py`：270 行，✅
- `server/stages/final_claim_extract/service.py`：114 行，✅
- `server/stages/final_claim_extract/claim_normalization.py`：798 行，⚠️ 接近预算
- `server/stages/final_claim_extract/review_application.py`：803 行，⚠️ 接近预算（已拆出 `review_release_gate.py`，但仍需继续关注）
- `server/stages/final_claim_extract/review_application_rules.py`：707 行，✅
- `server/stages/final_claim_extract/semantic_deduplication.py`：366 行，✅
- `server/stages/final_claim_extract/wide_recall.py`：474 行，✅
- `server/stages/final_claim_extract/embedding_cluster_recall.py`：340 行，✅
- `server/stages/final_claim_extract/l2_review_judgement.py`：379 行，✅
- `server/stages/claim_relation_build/explanation.py`：35 行，✅
- `server/stages/claim_relation_build/l2_semantic_judgement.py`：262 行，✅
- `server/stages/report_assemble/claim_cluster_building.py`：547 行，✅
- `server/stages/report_assemble/controversy_report_writing.py`：278 行，✅
- `server/stages/report_assemble/representative_claim_writing.py`：691 行，✅

## 7. 验证结果
1. `python -m py_compile ...`
   - 结果：通过。
   - 覆盖：全部改动文件的语法/导入/模块可加载性。
   - 未覆盖：真实 authoritative 数据行为。
2. `python - <<'PY' ... build_document_typing_outputs / build_final_release_gate ... PY`
   - 结果：`paper_profiles_document_typing` 成功产出；gate smoke 验证 `triggered_signal_codes / blocking_signal_codes / checks[].name/category/blocking/passed/detail` 全部存在，且 `not_current_paper_primary_finding` 能转成正式 blocker，`ready_for_final=False`。
   - 覆盖：A39-B1 的独立模块存在性；A39-B2/A39-B3 的 formal gate schema 与 fail-close 逻辑。
   - 未覆盖：真实 DB 产物是否在 fresh full_acceptance rerun 中全部满足。
3. `python - <<'PY' ... build_relation_explanation / build_claim_clusters / build_controversy_reports ... PY`
   - 结果：`INDEPENDENT` explanation 不再使用 same-question 文案；`REFINE + supportive/contradictory` pair 可生成 `cluster_type=controversy` 且 writer 形成正式 controversy output。
   - 覆盖：A39-B6 的 explanation 和 downstream controversy semantics 回归。
   - 未覆盖：真实 rerun 中 relation/controversy 质量与数量是否达标。
4. `grep` authoritative path `server/stages/final_claim_extract`, `claim_relation_build`, `report_assemble` for `强化降糖|个体化管理`
   - 结果：无命中。
   - 覆盖：group_6 anti-hardcoding / anti-oracle guardrail（代码面）。
   - 未覆盖：fresh authoritative outputs 面的同名扫描。
5. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 18632b2a-e21c-4316-891a-b35cf6ac8240 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：1800000ms 后超时，未产出完成 summary。
   - 覆盖：真实 fresh full_acceptance authoritative rerun 尝试已发起。
   - 未覆盖：完整 fresh output 验证，因为 rerun 未完成。
6. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 8a9f328b-b6ca-40ee-82aa-b35edcceadcd --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance > /tmp/execute_v40_full_acceptance.log 2>&1 &`
   - 结果：后台 fresh full_acceptance rerun 已启动；`ps -ef` 可见进程仍在运行；截至本报告落盘时 `authoritative-topic-acceptance-summary.json` 仍未生成。
   - 覆盖：真实 rerun 已再次发起。
   - 未覆盖：完整结果尚未返回，因此无法据此宣称 blocker 收敛。

## 8. 链路回归结论
- group_1 链路 `DocumentTyping -> ReviewApplication -> SemanticDeduplication`
  - 模块边界与 gate schema smoke 通过；reviewed/final lineage 字段在代码中已补齐。✅
  - fresh full_acceptance rerun 尚未完成，无法证明 bad final 样本已在真实 authoritative run 中彻底消失。❌
  - 收敛结论：**未收敛**。
- group_2 链路 `FinalClaimExtractService.run -> document_typing.py -> ReviewApplication`
  - 独立模块与独立编排入口已落地，`claim_normalization.py` 不再生成 `paper_profiles_document_typing`。✅
  - fresh rerun 产物尚未完成，因此 `(run_id,paper_id)` 的真实落库与下游消费仍待验证。❌
  - 收敛结论：**未收敛**。
- group_3 链路 `WideRecall/EmbeddingClusterRecall stable ids -> review/relation/representative cache -> downstream formal views`
  - 稳定 id/materialization contract 已上移到 raw/intermediate 层，cache 版本已升级。✅
  - 连续 completed rerun 对比尚无新结果，A39-B4 不能关闭。❌
  - 收敛结论：**未收敛**。
- group_4 链路 `CrossPaperRelationJudgement -> ClaimClusterBuilding -> ControversyReportWriting`
  - relation/controversy smoke 通过，`INDEPENDENT` 文案与 controversy-worthy `REFINE` 路径已修复。✅
  - fresh real run 尚未完成，仍无法证明真实 relation/controversy 输出满足 PRD。❌
  - 收敛结论：**未收敛**。
- group_5 链路 `RepresentativeClaimWriting -> FinalReportAssembly`
  - fallback 契约已增强，但 only-partial；真实 `representative_generation_failed` 是否清除仍未知。⚠️
  - fresh real run 未完成，因此 A39-B5 不能关闭。❌
  - 收敛结论：**未收敛**。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `fresh authoritative rerun 中，每条 final_release_checks_review_application 顶层都存在 triggered_signal_codes、blocking_signal_codes，且 checks[] 每项都存在 name/category/blocking/passed/detail。` | ❌ 未通过 | code-level gate smoke 已验证 shape；fresh full_acceptance rerun 尚未完成 | 无 fresh authoritative output |
| group_1 | `reviewed_claims_review_application 每条都具备 claim_family_id、granularity_level、raw_claim_ids 正式字段。` | ❌ 未通过 | 代码已落地；fresh rerun 未完成 | 无 fresh authoritative output |
| group_1 | `final_claims_semantic_deduplication 每条都保留 warning_signal_snapshot，且 family/granularity/lineage 与上游一致继承。` | ❌ 未通过 | 代码已落地；fresh rerun 未完成 | 无 fresh authoritative output |
| group_1 | `fresh rerun 中 4149a21c... / dcd0f4d1... 同型非-authoritative claim 不再进入 final_claims_semantic_deduplication。` | ❌ 未通过 | 尚无 fresh completed rerun 可核对 | 无 fresh authoritative output |
| group_2 | `代码中存在独立 server/stages/final_claim_extract/document_typing.py，且 FinalClaimExtractService.run() 显式调用它。` | ✅ 通过 | 直接检查 `document_typing.py` 与 `service.py` | - |
| group_2 | `claim_normalization.py 不再生成 paper_profiles_document_typing。` | ✅ 通过 | 直接检查 `claim_normalization.py` 返回对象 | - |
| group_2 | `fresh rerun 中 paper_profiles_document_typing 仍按 (run_id,paper_id) 产出，且 ReviewApplication 只消费该独立模块产物。` | ❌ 未通过 | 代码已落地；fresh rerun 未完成 | 无 fresh authoritative output |
| group_3 | `连续两次 authoritative rerun 的 final_claims_semantic_deduplication stable signature 集完全一致。` | ❌ 未通过 | 本轮无两次 completed fresh rerun | full_acceptance rerun 未完成 |
| group_3 | `两次 rerun 的 cross_paper_relations_cross_paper_relation_judgement stable relation signature 集完全一致。` | ❌ 未通过 | 同上 | full_acceptance rerun 未完成 |
| group_3 | `两次 rerun 的 claim_clusters_claim_cluster_building stable_member_signature 集与 final_reports.report_status/failure_reason 完全一致。` | ❌ 未通过 | 同上 | full_acceptance rerun 未完成 |
| group_3 | `authoritative path 与 fresh outputs 中仍不出现 强化降糖 / 个体化管理 注入。` | ❌ 未通过 | authoritative path 代码 grep 通过，但 fresh outputs 未生成 | 无 fresh authoritative output |
| group_4 | `fresh rerun 中任一 relation explanation 不再同时出现 different_question 与 stay aligned on the same formal question 这类自相矛盾表述。` | ❌ 未通过 | direct function smoke 通过；fresh rerun 未完成 | 无 fresh authoritative output |
| group_4 | `当 relation 层存在重要冲突/争议组时，claim_clusters_claim_cluster_building 能形成对应 controversy-worthy cluster 或等价正式争议分组基础。` | ❌ 未通过 | direct function smoke 通过；fresh rerun 未完成 | 无 fresh authoritative output |
| group_4 | `controversy_reports_controversy_report_writing 对所有重要争议组形成正式输出，不再出现 relations present but controversies=0 的长期漏报。` | ❌ 未通过 | direct function smoke 通过；fresh rerun 未完成 | 无 fresh authoritative output |
| group_4 | `controversy 文本仍不出现 强化降糖 / 个体化管理 human shorthand 注入。` | ❌ 未通过 | code grep 通过；fresh outputs 未生成 | 无 fresh authoritative output |
| group_5 | `fresh rerun 中 surviving single-claim cluster 不再出现 representative_generation_failed。` | ❌ 未通过 | representative fallback only-partial；fresh rerun 未完成 | 无 fresh authoritative output |
| group_5 | `若 provider 返回 non-scientific 输出，最终 representative 仍可回链到 authoritative claim/evidence。` | ❌ 未通过 | code-level fallback strengthened；未有 fresh rerun 证据 | 无 fresh authoritative output |
| group_5 | `final_reports_final_report_assembly 不再仅因 representative_generation_failed 被 blocked。` | ❌ 未通过 | 无 fresh completed report row | 无 fresh authoritative output |
| group_5 | `representative / report 输出仍不出现 强化降糖 / 个体化管理 注入。` | ❌ 未通过 | code grep 通过；fresh outputs 未生成 | 无 fresh authoritative output |

## 10. commit 记录
- `ddeb0e0` — `restore final-claim contracts and controversy semantics per PRD`

## 11. 已解决的 blocking issues
- `A39-B1`：**代码层已解决**。独立 `DocumentTyping` 模块与独立编排入口已落地，`claim_normalization.py` 不再内联产出 `paper_profiles_document_typing`。
- `A39-B2`：**代码层已解决**。`final_release_checks_review_application`、`reviewed_claims_review_application`、`final_claims_semantic_deduplication` 的 formal schema/lineage contract 已补齐。

## 12. 未解决的问题
- `A39-B3`：未确认解决。代码已收紧 fail-close，但 fresh full_acceptance rerun 未完成，无法证明同型非-authoritative claims 已从 real final set 消失。
- `A39-B4`：未确认解决。稳定 id/materialization 已落地，但没有两次 completed rerun 来验证 formal view 收敛。
- `A39-B5`：未解决。representative fallback 仅部分增强；fresh authoritative report 尚未生成，无法关闭 `representative_generation_failed`。
- `A39-B6`：未确认解决。relation/controversy 代码层缺陷已修正并有函数级 smoke，但缺 fresh full_acceptance rerun 输出做最终验收。
- fresh rerun 状态：`18632b2a-e21c-4316-891a-b35cf6ac8240` 在 1800000ms 超时未完成；`8a9f328b-b6ca-40ee-82aa-b35edcceadcd` 已后台启动但截至本报告落盘仍未完成。

## 13. 分歧说明
- 与 diagnosis-v39 的 fix order 无分歧；本轮按 `group_1 -> group_2 -> group_3 -> group_4 -> group_5 -> group_6` 实施代码修改。
- `group_5` 的 PRD 未规定唯一 representative rewrite 算法；本轮选择继续强化 deterministic authoritative fallback 与实体契约，而没有引入新的 topic-specific rewrite/oracle。该选择符合用户 anti-oracle 约束与 L7 `RepresentativeClaimWriting` 的“必须可回链、不造新事实”要求。
