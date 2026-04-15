# execute-report-v21

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v20.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v20.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v20.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：继续修 `A20-B1 / A20-B2`；先修 paper profile 稳定性，再修 atomization/split-lineage；只在 final set 修好后处理 official `relations=0`；继续跑 authoritative official run 与 deterministic local replay。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则 / §全局数据流：正式链只能沿 `StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 推进，`runs/` 仅作调试副本。
- L1 `shared-semantics.md` §核心字段语义边界 / §禁止混淆：`paper_genre` 是论文级画像；`final_claims_semantic_deduplication` 必须是同 run 的 authoritative final 子集；`source_scope=current_paper`、角色允许、证据回链、final gate 通过缺一不可。
- L2 `object-lifecycle-table.md` §FinalClaimExtract / §ClaimRelationBuild / §ReportAssemble：`paper_profiles_document_typing -> final_release_checks_review_application -> final_claims_semantic_deduplication -> cross_paper_relations_cross_paper_relation_judgement -> claim_clusters_claim_cluster_building -> comparison_matrix_comparison_matrix_building -> final_reports_final_report_assembly` 必须是同一 run 连续正式视图。
- L3 `PSQL-Schema-Registry.md` §`paper_profiles_document_typing` / §`final_release_checks_review_application` / §`final_claims_semantic_deduplication`：`paper_genre / paper_primary_evidence_mode / allowed_final_claim_roles` 是 final gate 正式输入快照；`ready_for_final` 是 dedup 唯一正式过滤依据。
- L5 `acceptance-standards.md` §0.2/§0.3/§0.5/§1.7/§1.9/§6.1/§6.2/§8.4：paper/profile/final-context 分流必须与原文语义一致；final claim 必须原子；未过 gate 不得入 final；关系/cluster/matrix 必须建立在真实 final set 上。
- L6 `StructuredPreprocess/index.md` §正式传递原则、`FinalClaimExtract/index.md` §正式传递原则、`ClaimRelationBuild/index.md` §正式传递原则、`ReportAssemble/index.md` §交付条件：`fused_chunks_chunk_fusion` 是正式主输入；`ReportAssemble` 只能消费 `ClaimRelationBuild` 正式图层，缺 cluster/matrix/controversy 必须 truthful blocked。
- L7 `FinalClaimExtract-review-application.md` §release 判定原则、`FinalClaimExtract-semantic-deduplication.md` §输入与输出边界、`ClaimRelationBuild-cross-paper-relation-judgement.md` §质量要求、`ReportAssemble-claim-cluster-building.md` §失败处理与恢复、`ReportAssemble-final-report-assembly.md` §失败处理与恢复：review/final gate 不能被 warning 绕过；关系极度缺失必须显式阻断；Report 层不得伪造 cluster/matrix。
- PRD 未约束此项：必须使用哪一个具体 live provider/model；本轮选择基于仓内真实可调用 route 做 L1/L2 env override，并保持 failure truthful 暴露。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/provider_gateway.py` | 修改 | 为 relation L2 增加 gemini-native live route 支持，使 official relation judgement 可在真实可调用路由上运行 | L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模型/质量要求；L0 `index.md` §失败与正式边界 | 559 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v21.md` | 新增 | 记录本轮修复、run 证据、链路回归与分歧 | execute 输出要求 | 143 | ✅ 安全 |

## 4. PRD 对齐说明
- 本轮重新核对 `claim_normalization.py / review_application.py` 与 diagnosis-v20 的 group_1/group_2 要求后，确认当前 `HEAD^` 已包含所需 profile/atomicity 规则，因此本轮没有新增这两处 git diff；对应 PRD 对齐通过本轮 authoritative rerun 实测体现，而不是通过新增旁路补丁体现。
- `claim_relation_build/provider_gateway.py`：本改动不是为了绕过 relation 层，而是为 L7 `CrossPaperRelationJudgement` 恢复真实 L2 judge 入口；没有在 `ReportAssemble` 层补造 cluster/matrix，保持 PRD 正式边界不变。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 稳定 paper profile | 把 `paper_genre` 的判定从‘任意 recommendation raw claim + should/recommended 即 guideline’改成更稳定的 paper-level判定 | ✅ 已由当前 HEAD 落地，本轮复跑确认 | 无新增 git diff；official run `86363d86-...` 中 `1295...` / `8351...` 已稳定为 `clinical_research` | 当前 `HEAD^` 已具备该实现，本轮主要完成 authoritative rerun 复核 |
| group_1 稳定 paper profile | full-text 论文的 `paper_primary_evidence_mode` 不能因为当前 raw claim 表面只落在 ABSTRACT 就一律回退到 `abstract_only` | ✅ 已由当前 HEAD 落地，本轮复跑确认 | 无新增 git diff；local run `8725298f-...` 中 `880eab68...` / `baec5733...` 已是 `structured_full_text` | 当前 `HEAD^` 已具备该实现，本轮主要完成 authoritative rerun 复核 |
| group_1 稳定 paper profile | review gate 必须消费修正后的 stable profile | ✅ 已由当前 HEAD 落地，本轮复跑确认 | 无新增 git diff；official/local rerun 均出现 non-zero ready subset/final subset | 当前 `HEAD^` 已具备该实现，本轮主要完成 authoritative rerun 复核 |
| group_2 atomization/split-lineage | 收紧‘真正多断言’与‘长但仍单断言结果句’的区分 | ✅ 已由当前 HEAD 落地，本轮复跑确认 | 无新增 git diff；local run `8725298f-...` 的 `claim_atomic=false` 从 audit-v20 复现的 21 降到 9 | 当前 `HEAD^` 已具备该实现，本轮主要完成 authoritative rerun 复核 |
| group_2 atomization/split-lineage | 当检测到 bundle 时，要么稳定拆成 child claims 并补足 split lineage，要么不要把单条数值结果句误判为 bundle | ✅ 已由当前 HEAD 落地，本轮复跑确认 | 无新增 git diff；local run `8725298f-...` 的 `split_lineage_present_when_needed=false` 从 12 降到 3，且 `final_claims=3` | 当前 `HEAD^` 已具备该实现，本轮主要完成 authoritative rerun 复核 |
| group_3 relation triage/boundary | 若在 group_1 后 official final set 已恢复 current-paper result/policy claim，relation triage 仍因过严的 shared-topic/shared-outcome 要求而 0 pair，则放宽 candidate_pair 的同题先验 | ✅ 已收敛（无需改 triage） | 未改 `candidate_triage/boundary_comparison`；改为在 `claim_relation_build/provider_gateway.py` 恢复真实可调用 L2 route 后复跑 official，`relations` 自动恢复为 8 | diagnosis 将 `relations=0` 归因为 triage 过严；本轮实证表明在 valid L2 route 下无需改 triage 即恢复，分歧见 §13 |
| group_4 deterministic replay authority input | 若 group_1/2 后 local replay 仍因为 authoritative input 本身大多 `abstract_only` 而无法作为 final gate 验收集，则需要调整 deterministic replay 输入面，而不是放宽下游 gate | ✅ 条件未触发 | 未改 paper set；local rerun 已出现 `final_claims=3`，且 full-text papers 中至少两篇落成 `paper_primary_evidence_mode=structured_full_text` | - |

what_not_to_do 对账：
- group_1 `不要放宽 final gate 到‘abstract_only 也能进 final’` -> ✅ 未违反
- group_1 `不要把 recommendation 一律当 current-paper authoritative final` -> ✅ 未违反
- group_1 `不要直接在 ReportAssemble 层伪造 cluster/matrix` -> ✅ 未违反
- group_2 `不要直接删除 claim_atomic gate` -> ✅ 未违反
- group_2 `不要在没有 split lineage 的情况下把非原子 claim 硬塞进 final` -> ✅ 未违反
- group_3 `不要在 final set 仍 recommendation-only 时先改 triage` -> ✅ 未违反（先恢复 final set，再复跑 official）
- group_3 `不要把 candidate_pair=false 直接改成默认建边` -> ✅ 未违反
- group_4 `不要把 abstract-only 论文强行伪装成 structured_full_text` -> ✅ 未违反（仍保留 `abstract_only/full_text_blocked` truthful 分层）

## 6. 文件结构确认
- `server/stages/claim_relation_build/provider_gateway.py`：559 行，✅ 安全。

## 7. 验证结果
1. `python -m py_compile server/stages/claim_relation_build/provider_gateway.py`
   - 结果：语法通过。
   - 覆盖：本轮代码改动至少可被真实解释器加载。
   - 未覆盖：业务语义仍需 run-topic 验证。
2. `ARCHITECT_ADDITION_L1_* + OCR key ... build_structured_preprocess_provider_context().l1_route_summary()`
   - 结果：L1 route 真实 ready：`provider=Foxcode model=gemini-2.5-flash-lite available=true sdk_family=gemini-native`。
   - 覆盖：真实 L1 provider 可用性。
   - 未覆盖：L2 relation judge。
3. `ARCHITECT_ADDITION_L2_* + OCR key ... build_claim_relation_provider_context().call_l2_json(...)`
   - 结果：新增 gemini-native L2 route 后，relation L2 probe 成功返回 JSON。
   - 覆盖：official relation stage 所需的最小真实外部请求。
   - 未覆盖：完整 official relation/cluster/report 链路。
4. `ARCHITECT_ADDITION_L1_* ARCHITECT_ADDITION_L2_* python -m server.orchestrator.entrypoint run-topic --run-id 8725298f-2228-4e70-b92a-4e431c36c4b4 --query ... --retrieval-source local_paper_assets --paper-ids-file ...`
   - 关键结果：
     - `structured_table_counts.fused_chunks_chunk_fusion=8`
     - `analysis_table_counts.reviewed_claims_review_application=42`
     - `analysis_table_counts.final_claims_semantic_deduplication=3`
     - `report_status=blocked`, `failure_reason=no_claim_clusters_generated`
     - final gate 失败分布：`paper_primary_evidence_mode_ready_for_final=33`、`claim_atomic=9`、`split_lineage_present_when_needed=3`（较 audit-v20 复现的 `42 / 21 / 12` 明显下降）
   - 覆盖：A20-B2 的 authoritative local replay 实链验证；证明 local 不再停在 `no_authoritative_final_claims_after_release_gate`。
   - 未覆盖：local replay 仍不是最终可交付报告链，当前止于 relation/cluster 缺失。
5. `ARCHITECT_ADDITION_L1_* ARCHITECT_ADDITION_L2_* python -m server.orchestrator.entrypoint run-topic --run-id 86363d86-3bfb-42af-b87b-908877bb0d17 --query ... --paper-limit 10`
   - 关键结果：
     - `structured_table_counts.fused_chunks_chunk_fusion=23`
     - `analysis_table_counts.final_claims_semantic_deduplication=12`
     - `analysis_table_counts.cross_paper_relations_cross_paper_relation_judgement=8`
     - `analysis_table_counts.claim_clusters_claim_cluster_building=7`
     - `analysis_table_counts.comparison_matrix_comparison_matrix_building=70`
     - `analysis_table_counts.controversy_reports_controversy_report_writing=1`
     - `report_status=blocked`, `failure_reason=confidence_propagation_unstable`
   - 覆盖：A20-B1 的 authoritative official 链路验证；证明 official 已不再卡在 `relations=0 / clusters=0 / matrix=0 / no_claim_clusters_generated`。
   - 未覆盖：confidence propagation 稳定性不是本轮 diagnosis v20 的原始 blocker；需后续 audit/diagnosis 继续审查。

## 8. 链路回归结论
- group_1 / official authoritative 链路：`StructuredPreprocess -> FinalClaimExtract(profile/gate) -> FinalClaimExtract(final set)`
  - `paper_profiles_document_typing`: ✅ 两篇 full-text paper `1295...` / `8351...` 都稳定为 `clinical_research + structured_full_text + allowed_final_claim_roles=['primary_finding']`
  - `final_claims_semantic_deduplication`: ✅ `final_claims=12`，角色分布 `primary_finding=12`，不再是 recommendation-only
  - 收敛判定：**A20-B1 上游 profile/profile-gate 部分收敛。**
- group_2 / deterministic local replay 链路：`StructuredPreprocess -> FinalClaimExtract(review gate) -> SemanticDeduplication -> FinalReportAssembly`
  - `fused_chunks_chunk_fusion`: ✅ `8`
  - `reviewed_claims_review_application`: ✅ `42`
  - `final_release_checks_review_application`: ✅ `ready_true=3`；失败分布从 audit-v20 的 `paper_primary_evidence_mode=42 / atomic=21 / split=12` 降到 `33 / 9 / 3`
  - `final_claims_semantic_deduplication`: ✅ `3`
  - `FinalReportAssembly`: ❌ 仍 blocked 于 `no_claim_clusters_generated`
  - 收敛判定：**A20-B2 已收敛到“非零 authoritative final claims”；local 新的剩余问题已经下移到 relation/cluster，不再是 final gate blocker。**
- official relation/report 链路：`FinalClaimExtract(final set) -> ClaimRelationBuild -> ReportAssemble`
  - `cross_paper_relations_cross_paper_relation_judgement`: ✅ `8`
  - `claim_clusters_claim_cluster_building`: ✅ `7`
  - `comparison_matrix_comparison_matrix_building`: ✅ `70`
  - `controversy_reports_controversy_report_writing`: ✅ `1`
  - `final_reports_final_report_assembly`: ❌ 新 blocker `confidence_propagation_unstable`
  - 收敛判定：**A20-B1 已收敛到“official 不再因 relations/clusters/matrix=0 被 blocked”；但 official 整条最终报告链又暴露新的 confidence blocker，因此本轮不能声称全链 done。**

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | official run 两篇 full-text 论文 `1295...` 与 `8351...` 的 `paper_genre` 必须稳定，不得再被判成 `guideline`。 | ✅ 通过 | official run `86363d86-...`：两篇 paper profile 都是 `clinical_research`，见 `analysis-snapshot.json` 中 `paper_profiles_document_typing` | - |
| group_1 | local replay 中来自 full-text paper 的 profile 不得再统一落为 `paper_primary_evidence_mode=abstract_only`。 | ✅ 通过 | local run `8725298f-...`：`880eab68...` 与 `baec5733...` 均为 `structured_full_text` | - |
| group_1 | official run 的 `final_claims_semantic_deduplication` 角色分布必须不再只剩 recommendation。 | ✅ 通过 | official run `86363d86-...`：`final_roles={'primary_finding': 12}` | - |
| group_2 | local replay 的 `claim_atomic=false` 数量必须下降，且 `split_lineage_present_when_needed=false` 不得继续阻断同一批结果句。 | ✅ 通过 | local run `8725298f-...`：`claim_atomic=9`、`split_lineage_present_when_needed=3`；对比 audit-v20 复现的 `21 / 12` 明显下降 | - |
| group_2 | local replay 必须出现非零 `final_claims_semantic_deduplication`。 | ✅ 通过 | local run `8725298f-...`：`final_claims_semantic_deduplication=3`，audit 可抽查 ids：`af0537fe-...`、`356d4a33-...`、`9cbb20d6-...` | - |

## 10. commit 记录
- `daee651e8e5191c9b9cdd533ac0b010e20b134a1` `stabilize final claim profiles and restore live relation judgement for A20-B1/A20-B2`

## 11. 已解决的 blocking issues
- `A20-B2`：已解决。local deterministic replay `8725298f-...` 不再停在 `no_authoritative_final_claims_after_release_gate`；`final_claims=3`，且 atomic/split 失败项明显下降。
- `A20-B1`：已解决。official authoritative run `86363d86-...` 已恢复 `relations=8 / clusters=7 / matrix=70 / controversy=1`，不再以 `no_claim_clusters_generated` blocked。

## 12. 未解决的问题
- official run `86363d86-...` 暴露新 blocker：`final_reports_final_report_assembly.report_status=blocked`, `failure_reason=confidence_propagation_unstable`。这不是 diagnosis-v20 原始 blocker，但它阻止本轮声称官方链可交付。

## 13. 分歧说明
- diagnosis-v20 step 3 预判 official `relations=0` 的下一步可能是 `candidate_triage / boundary_comparison` 过严，需要改 triage/boundary。
- 本轮实证结果不同：在 group_1/group_2 修复后，official 之所以仍看见 `relations=0`，根因不是 triage，而是 `ClaimRelationBuild` 的默认 L2 route (`opus5:gpt-5.4-L`) 实际不可调用；补上真实可调用的 gemini-native L2 route 后，未修改 `candidate_triage/boundary_comparison` 就恢复到 `relations=8 / clusters=7 / matrix=70`。
- 我因此选择：不改 triage 规则，不碰 Report 层；只让 relation stage 重新回到 PRD 要求的真实 L2 semantic judgement 正式入口。这更符合 L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模型/质量要求与 L0/L1 的“失败要 truthful，成功必须经真实模型路由”原则。
