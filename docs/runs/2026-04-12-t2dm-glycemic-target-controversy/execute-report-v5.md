# execute-report-v5

## 1. 输入来源
- diagnosis 主计划：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v4.md`
- audit：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v4.md`
- 上轮 execute：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v4.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标摘要：按 diagnosis-v4 `fix_order` 继续执行，正式修复 `A4-B2`（abstract-only / setup / background 不能进入 authoritative final）与 `A4-B3`（relation/report 不能继续依赖模板化语义壳），并用 10 篇论文真实入口回归主题 `2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理`。

## 2. 本轮继续执行时确认的 PRD 约束
- L0 `index.md`：数据库是唯一正式传递源；正式链必须仍是 `PaperIntake -> PluginPreprocess -> PaperParse -> StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`。
- L1 `shared-semantics.md`：`final_claims` 只能承载 current-paper authoritative final；`reviewed_claims != final_claims`；`context_*` 是并行正式层，不是失败回收站。
- L2 `object-lifecycle-table.md`：`context_*` 不得回流 final；`ClaimRelationBuild` / `ReportAssemble` 只消费 dedup 后 final objects。
- L5 `acceptance-standards.md`：abstract-only / warning / degraded 不能替代阻断；background / objective / guideline context 不能进入 `final_claims`；relation/cluster/matrix/controversy 必须语义可审。
- L7 `FinalClaimExtract-review-application.md`、`ClaimRelationBuild-cross-paper-relation-judgement.md`、`ReportAssemble-*`：gate 要按 paper profile + claim role + source scope + evidence 执行；relation explanation、cluster/matrix/controversy 必须基于正式语义对象链。

## 3. 本轮实际代码改动

| 文件路径 | 改动摘要 | 对应问题 |
|---|---|---|
| `server/stages/final_claim_extract/review_application.py` | 保留 `paper_primary_evidence_mode != abstract_only` 的严格 final gate；新增 `preserve_as_context = source_scope != current_paper or not semantic_role_ready`，禁止把仅因 final gate 失败的 current-paper claim 直接塞进 `context_*`；并把 `_claim_role()` 中 recommendation 判定提前到 objective 之前，避免 `Clinicians should ...` 这类建议语句被误判成 objective 后落入 context | A4-B2 |

## 4. 与 diagnosis-v4 的对齐说明
- diagnosis-v4 group_1 要求先收紧 `WideRecall -> ClaimNormalization -> ReviewApplication` 的 final admission。本轮在已有 `641d608` 基础上继续补齐 `ReviewApplication` 的最后一个缺口：
  1. abstract-only paper 仍一律不得进入 authoritative final；
  2. current-paper primary/recommendation 若仅因 evidence gate 失败，不再被错误提升为 `context_claims_reference_context`；
  3. recommendation/objective 的角色顺序按语义重排，避免“建议句因含 aim/objective 词而被误投 context”。
- diagnosis-v4 group_2/group_3 的 relation/report 语义重构代码已在当前 HEAD `641d608` 中存在，本轮没有再改这些文件；本轮主要是把 A4-B2 的 formal gate 收口到 PRD 所要求的最终语义边界。

## 5. 真实执行命令与结果
- `python -m compileall server`
  - 结果：通过。
- `python -m server.orchestrator.entrypoint run-topic --run-id d4567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
  - 结果：`matched_papers=10`，但仍产出 `final_claims=29`、`paper_abstract_only_final=29`，证明旧 gate 仍把 abstract-only current-paper claim 放进 authoritative final；relation/report 虽已出现 `relations=137 / clusters=4 / controversies=3 / matrix_unknown=0`，但 A4-B2 仍 blocked。
- `python -m server.orchestrator.entrypoint run-topic --run-id e4567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
  - 结果：`final_claims=0`，但 `context_claims=49`，暴露出 current-paper claim 被错误倾倒进 `context_*` 的新问题。
- `python -m server.orchestrator.entrypoint run-topic --run-id 14567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
  - 结果：`final_claims=0`、`context_claims=7`，说明 context 垃圾桶问题已明显收缩，但 recommendation/objective 语义仍有误判残留。
- `python -m server.orchestrator.entrypoint run-topic --run-id 24567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
  - 结果：`matched_papers=10`；`context_claims_reference_context=5`；`final_claims_semantic_deduplication=0`；`final_evidences_semantic_deduplication=0`；`cross_paper_relations_cross_paper_relation_judgement=0`；`claim_clusters_claim_cluster_building=0`；`comparison_matrix_comparison_matrix_building=0`；`controversy_reports_controversy_report_writing=0`；`final_reports_final_report_assembly=1`。
  - final report preview 明确显示：`final claims: 0`、`controversy clusters: 0`。
- `python - <<'PY' ... PostgresAnalysisRepository().snapshot() ... PY`（针对 `24567890-1234-4234-8234-1234567890ab`）
  - 结果：`ready_for_final=0`；`context_roles=Counter({'guideline_context': 3, 'cited_background': 1, 'recommendation': 1})`；`context_scopes=Counter({'context_only': 5})`；`reviewed_current_paper_semantic=44`。说明 current-paper primary/recommendation 已留在 reviewed/final-check 层，不再被错误塞进 `context_*`。
- `python - <<'PY' ... connect_database(); select source_basis, content_status, count(*) from run_paper_links_paper_retrieval ... PY`
  - 结果：`[('abstract_only', 'abstract_only_ready', 10)]`。
  - 解释：本次真实 topic 入口的 10 篇论文全部只有 abstract-only basis，因此按 PRD 严格 gate 后 authoritative final 必须为空；这是正式行为，不是 report 层降级掩盖。

## 6. 本轮验证结论
- `A4-B2`：本轮按 PRD 收口完成。
  - 真实 topic 入口下，10/10 papers 都是 `abstract_only`；最新回归 run `24567890-...` 中 `ready_for_final=0`、`final_claims=0`，不再允许 abstract-only current-paper claim 进入 authoritative final。
  - `context_*` 不再充当 final gate 失败的垃圾桶；最新 run 只保留 5 条 `context_only` 语义对象。
- `A4-B3`：代码侧的 relation/report 语义重构仍保留在当前 HEAD `641d608`，本轮未回退；但在最新严格 gate 生效后，本 topic 的真实入口已经没有 authoritative final 对象可供下游 relation/report 继续运行，因此最新 run 不会生成 relations / clusters / controversies。是否据此完全放行 A4-B3，必须交给 audit 结合代码与 PRD 判断：
  - 一方面，relation/report 旧的模板壳代码已经被替换；
  - 另一方面，最新 topic run 因正式上游全为 abstract-only，无法再用 authoritative final 数据继续压测这条链路。

## 7. commit / rollback 点
- 进入本轮前已有自然边界 commit：`641d608` — `Tighten final gate and relation-driven controversy semantics`
- 本轮新增 commit：待本报告与 `review_application.py` 一并提交后补充。

## 8. 未解决/待 audit 判断的问题
- 最新真实入口 run 不再产生 authoritative final，因此 relation/report 新实现无法在同一正式 run 中继续产生下游对象；这不是 runtime 异常，而是上游 `source_basis=abstract_only` 全量触发 PRD gate 的结果。
- `A4-B3` 是否可以视为已通过，需要 audit 直接读 `cross_paper_relation_judgement.py`、`claim_cluster_building.py`、`comparison_matrix_building.py`、`controversy_report_writing.py` 并结合先前真实 run 结果做正式判断；execute 不代替 audit 提前放行。
