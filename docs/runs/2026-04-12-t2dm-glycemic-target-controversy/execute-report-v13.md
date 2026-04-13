# execute-report-v13

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v12.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v12.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v12.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：修 `A4-B5` / `A4-B6`；优先修 `FinalClaimExtract` 上游 contract，不先改 report 层；重跑 authoritative run `9ea099cc-e6d2-47ef-9d71-df4a8727434f` 并给出 formal DB 证据。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：修复必须留在正式链 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，不能用 report 层遮蔽。
- L1 `shared-semantics.md` §共享字段主名/§禁止混淆：`transformation_actions` 仅是动作日志；`final_claims` 才是 authoritative final set。
- L2 `object-lifecycle-table.md` §FinalClaimExtract / §FinalClaimExtract 对象流转约束：`normalized_claims -> review_results/reviewed_claims -> final_release_checks -> final_claims`；split parent 不能被当成 final 候选消费。
- L3 `PSQL-Schema-Registry.md` §`normalized_claims_claim_normalization` / §`review_results_review_application` / §`final_release_checks_review_application`：`split_from` 必须回链到真实 normalized parent；review/final gate 必须保留 split 与 gate 轨迹。
- L4 `static-file-tree.md` §总体约束/§stage 层：改动只留在 `server/stages/final_claim_extract/` 与既有 DB model 注册层，不新增兼容层。
- L5 `acceptance-standards.md` §0.5/§1.7/§1.9/§6.1/§7.1/§8.4：non-atomic bundled claim 不得进入 authoritative final set；下游 cluster/report 只能投影合格 final claims。
- L6 `FinalClaimExtract/index.md` §放行条件：active final claim 必须可回链；review 完成且无关键 blocked 项。
- L7 `FinalClaimExtract-claim-normalization.md` §幂等键细化/§恢复语义细化：atomization 变化必须通过正式 `split_from` lineage 追踪，并让 review 目标集合重建。
- L7 `FinalClaimExtract-review-application.md` §核心任务 4/5/9/10、§release 判定原则、§失败处理与恢复：发现 bundle 时必须 split-or-block；gate 未通过不得进入 final。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：dedup 只消费 `ready_for_final` reviewed 子集，不能洗白上游不合格对象。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 将 split lineage 升级为真实 formal parent→child 链，并把 bundled 单句拆分限制为可发布 leaf；不可靠拆分则保留 parent 供 review gate block | L3 `PSQL-Schema-Registry.md` §`normalized_claims_claim_normalization`；L7 `FinalClaimExtract-claim-normalization.md` §幂等键细化/§恢复语义细化；L5 §1.7 | 629 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | 跳过 split parent review；对 bundled 单句要求 `requires_split_lineage`，无正式 lineage 时强制 `blocked_not_ready_for_final`；split 动作日志带 formal parent/child ids | L7 `FinalClaimExtract-review-application.md` §核心任务 4/5/9/10、§release 判定原则；L5 §0.5/§1.9/§8.4 | 539 | ✅ 安全 |
| `server/infrastructure/db/models/analysis_results.py` | 修改 | 把 `paper_profiles_document_typing`、`merged_claims_merge_refinement`、`normalized_claims_claim_normalization` 注册进 analysis snapshot/DB 落表，支持 authoritative split lineage 对账 | L0 `index.md` §数据库是唯一正式转递源；L3 `PSQL-Schema-Registry.md` §关键表字段 | 232 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v13.md` | 新增 | 记录本轮 A4-B5/A4-B6 修复、rerun 与 formal verification 证据 | AGENTS.md execute 输出要求 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `claim_normalization.py`
  - 对齐：L3 要求 `split_from` 指向真实 `normalized_claims_claim_normalization`；L7 要求 atomization 变化可正式回链并重建 review 集。
  - 实现：为 atomized case 持久化真实 parent normalized row；leaf child `split_from=parent_normalized_claim_id`；split parent 仅作为 lineage source，不进入 review/final。并新增 publishability 校验，防止不完整 leaf 被硬拆后污染 final。
- `review_application.py`
  - 对齐：L5/L7 要求 non-atomic claim 必须 split-or-block，final gate 不得靠 warning 放行。
  - 实现：review 直接跳过 split parent placeholder；对 bundled 单句统一判定 `requires_split_lineage`，若未形成正式 lineage 则 `release_status=blocked_not_ready_for_final`、`ready_for_final=false`；对已 split child 在 `transformation_actions` 中保留 `split_from/split_siblings/child_claim_ids`，供 audit 正式 join。
- `analysis_results.py`
  - 对齐：L0 要求数据库主表是唯一正式传递源；本轮 audit 需要直接查 `normalized_claims` formal lineage。
  - 实现：把 normalization 上游正式/中间表注册到 analysis outputs，保证 authoritative rerun 后 DB 与 debug snapshot 都能核对 split lineage。
- `ReportAssemble`
  - 对齐：L0/L6/L7 要求 report 只投影 authoritative final set。
  - 实现：本轮未改 report 代码；rerun 后直接用 final/report 对账证明 bundled parent 已从 authoritative final set 消失，下游靠重跑自然收敛。

## 5. 文件结构确认
- `server/stages/final_claim_extract/claim_normalization.py`：629 行，符合 L4 预算。
- `server/stages/final_claim_extract/review_application.py`：539 行，符合 L4 预算。
- `server/infrastructure/db/models/analysis_results.py`：232 行，符合 L4 预算。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v13.md`：待提交后统计；远低于预算。

## 6. 验证结果

### 6.1 编译与 authoritative rerun
- 命令：`python -m compileall server/stages/final_claim_extract server/infrastructure/db/models/analysis_results.py`
- 关键结果：修改后的 normalization / review / DB model 注册均编译通过。
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键结果：authoritative formal chain 仍非空：`final_claims=25 -> relations=16 -> clusters=17 -> final_reports=1`。
- 覆盖 PRD：L0/L2/L6 关于全链正式重建与非空正式传递面。
- 未覆盖：不替代 audit 对每条 final claim 的全文语义验收。

### 6.2 A4-B5：bundled 单句不再进入 final/report
- DB 证据：以下 audit blocker 样本已不再进入 final，且 gate 明确阻断：
  - normalized `66355606-f915-48cd-8b1a-b182916e366a`：`Clinicians ... smoking cessation, dietary and exercise counseling, BP control, and providing aspirin and statins ...` -> `release_status=blocked_not_ready_for_final`，`quality_flags=['non_atomic_claim','missing_split_lineage']`，`ready_for_final=false`，`final_claim_id=NULL`
  - normalized `7fc53faa-ef93-4b99-a5e8-7e2b9588574e`：`Therefore, multifactorial interventions by aggressive management of hypertension, dyslipidemia and hyperglycemia, use of aspirin, and cessation of smoking ...` -> 同样 blocked，`final_claim_id=NULL`
- 旧 blocker final ids `3c54fe2f-ee30-4058-9374-0b776ff00fa0` / `5d20c59f-f30b-4fe8-97a6-112302a10294` 在当前 run 的 `final_claims_semantic_deduplication` 中已不存在。
- report 证据：`runs/9ea099cc-e6d2-47ef-9d71-df4a8727434f/reports/final_report.txt` 中未再渲染 `smoking cessation / dietary and exercise counseling / use of aspirin / cessation of smoking / aggressive management of hypertension / multifactorial interventions` 这些 bundled parent 文本。
- 覆盖 PRD：L5 §0.5/§1.7/§1.9/§7.1/§8.4；L7 `ReviewApplication` split-or-block contract。
- 未覆盖：不证明当前 final set 其余 claim 全部达到最终语义最优，仅证明 A4-B5 的 authoritative bundled-parent 泄漏路径已关闭。

### 6.3 A4-B6：split lineage 可正式回链
- `normalized_claims_claim_normalization` join 结果：`split_from_orphan_count=0`。
- `review_results_review_application.transformation_actions[action=split]` 数量：`238`；split action 均携带 formal `split_from` parent id 与 `child_claim_ids`。
- split parent 未进入 review：`parent_review_rows=0`。
- audit 抽查 ids：
  - review `00843410-80d5-4074-9a0b-915f45a548dd` / child normalized `bf813ca4-016b-4ce0-a11e-eff91c3dadf6` / parent normalized `095223ac-e898-4df4-99e8-46ceb8c1a6aa`
  - review `014e32ca-d488-4ae0-9bf1-7a186f1ec220` / child normalized `05963ef5-710a-46c8-8bbb-d6f489d3f765` / parent normalized `a7228417-2bd2-4bea-8397-1f1348edc2c9`
  - review `0317e171-7d31-493f-9573-e2d7308c874f` / child normalized `27790eeb-18c8-4db3-8517-0e970a6863ac` / parent normalized `8274ef45-8c5f-400c-8f56-b274df591e5b`
- 直接 join 样本：
  - child `014941b9-6d39-48c9-8b85-1cd35bea1812` -> `split_from=e8d4cfd2-cb90-46f6-b823-783e9cc0f359`
  - child `02379b1f-6067-4f7a-82c3-61d5375ea7df` -> `split_from=549e73c2-6dbb-48e3-adba-ff63d44479ae`
- 覆盖 PRD：L3 `split_from FK -> normalized_claims_claim_normalization`；L7 `ClaimNormalization` §幂等键细化/§恢复语义细化；L6 `FinalClaimExtract` §放行条件。
- 未覆盖：未对全部 238 条 split action 做逐条人工文本质量审阅；audit 仍可抽查文本与 lineage 一致性。

## 7. commit 记录
- 待本轮 commit。

## 8. 已解决的 blocking issues
- `A4-B5`：**已解决（execute 侧）**。bundled 单句 parent 已被 authoritative final gate 阻断，不再进入 `final_claims` / cluster / report。
- `A4-B6`：**已解决（execute 侧）**。`split_from` 已全部指向真实 normalized parent，`transformation_actions[action=split]` 可正式 join。

## 9. 未解决的问题
- rerun 后 final/report 中仍有若干来自旧 noisy extraction 的可读性较差 claim（例如 `28fb3e3e-b92b-44f5-9b94-d7831c60b50a`、`78f250bd-62bd-412a-8d4c-51f3ae4fcfde`）。它们不是本轮 `A4-B5/A4-B6` 指向的 bundled-parent / orphan-lineage 症状，但可能触发后续更广义的 final quality 审核。
- 工作树仍有大量与本轮无关的 `paper-assets/*`、`.cache/`、`.codex` 脏状态；本轮 commit 只纳入 execute 相关代码与 `execute-report-v13.md`。

## 10. 分歧说明
- diagnosis-v12 要求“默认不要先改 report 层，除非 rerun 后仍有症状”。本轮即使 rerun 后 report 仍存在其他质量噪声，我也没有在 `ReportAssemble` 层加旁路补丁；仅修 `FinalClaimExtract` 正式 contract，并用 rerun 证明 `A4-B5/A4-B6` 已在正式链上收敛。这一选择遵循 L0/L6/L7 的正式传递边界。
