# execute-report-v2

## 1. 输入来源
- 用户需求：继续推进 `topic-level-controversy-overlay`，但不能破坏 formal acceptance chain；本轮目标是解决 `AUDIT-SCOPE-001`。
- 最新 execute-report：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v1.md`
- 最新 audit-report：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-14-topic-level-controversy-overlay/audit-report-v1.md`
- 最新 diagnosis-report（本轮主计划输入）：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-14-topic-level-controversy-overlay/diagnosis-report-v1.md`
- runtime：`.opencode/runtime/current-phase.json`

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：正式链必须经数据库主表流转；`runs/` 只承载调试、副本与排障，不承担正式中继。本轮 authoritative rerun 必须以 target run 的正式表为验收对象。
- L1 `shared-semantics.md` §共享字段主名/§禁止混淆：formal `relation`、`claim_a_id`、`claim_b_id` 主名不变；不得让 overlay 视图偷换 formal relation / final report 的语义边界。
- L2 `object-lifecycle-table.md` §ClaimRelationBuild/§ReportAssemble：`cross_paper_relations_cross_paper_relation_judgement`、`confidence_scores_confidence_propagation`、`claim_clusters_claim_cluster_building`、`comparison_matrix_comparison_matrix_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly` 都是正式对象，必须被持久化并作为 audit 证据。
- L3 `PSQL-Schema-Registry.md` §ClaimRelationBuild/§ReportAssemble：上述正式对象已有注册表；本轮不新增 `topic_group` formal表，只能复用已注册 formal analysis tables。
- L4 `static-file-tree.md` §总体约束/§runs 与 docs 层：若新增 acceptance 入口，只能放在 `scripts/`；不能增加 compat/shim/test 层；`docs/runs` 只能沉淀与 commit 一致的执行文档。
- L5 `acceptance-standards.md` §总则、§6.3-6.4、§7.1-7.5、§8.1-8.2：不能拿局部 targeted validation 替代 full acceptance；final report 与 controversy 必须回链 formal objects，且 relation/cluster/report 必须是同一批正式集合的不同视图。
- L6 `ClaimRelationBuild/index.md` §正式传递原则/§放行条件：relation/confidence 必须形成一致正式数据面，并作为 `ReportAssemble` 唯一正式图层输入。
- L6 `ReportAssemble/index.md` §正式传递原则/§交付条件：最终报告的每个结论块都必须回链正式结构化对象；matrix/controversy/final report active 集合不得矛盾。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §数据流/§幂等键细化：relation 重建结果应直接驱动下游 report 全体失效重建。
- L7 `ReportAssemble-final-report-assembly.md` §模块定位/§幂等设计/§恢复语义细化：final report 只能编排 formal objects；上游 cluster/matrix/controversy 变化时必须整体重建，并与渲染副本保持一致。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `scripts/run_authoritative_topic_acceptance.py` | 新增 | 新增 full-acceptance-grade authoritative rerun 入口：从 source run 读取 formal paper selection，经 Postgres pipeline 重跑并核验 target run formal analysis tables 已持久化 | L0 §全局正式原则；L5 §总则；L6 `ClaimRelationBuild/index.md` §正式传递原则；L6 `ReportAssemble/index.md` §正式传递原则 | 176 | ✅ 安全 |
| `docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v1.md` | 修改 | 清理上一轮 commit 后遗留的 working tree mismatch，使 v1 文档与实际 commit `6f1f179` 一致 | diagnosis-report-v1 group_2；L0 §全局正式原则 | 113 | ✅ 安全 |
| `docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v2.md` | 新增 | 记录本轮 diagnosis 落地、authoritative rerun、formal persistence 证据与剩余风险 | AGENTS.md execute 输出要求 | 139 | ✅ 安全 |

## 4. PRD 对齐说明
- `scripts/run_authoritative_topic_acceptance.py`
  - 对齐要求：diagnosis-report-v1 group_1 要求“提供一个 execute 可真实运行的 authoritative rerun/acceptance 入口”；L0/L5/L6 要求该入口必须基于数据库正式对象，而非 render-only validation。
  - 实现方式：脚本从 source run 的 `run_paper_links_paper_retrieval` 读取 formal paper ids，再调用 `ArchitectAdditionPipeline.build(repository_mode="postgres", retrieval_client=LocalPaperAssetRetrievalClient())` 与 `pipeline.run_topic_research()` 走既有 authoritative 主链；随后用数据库再次核验 target run 在正式 analysis tables 中的 persisted row counts，并检查 `final_reports_final_report_assembly` 与渲染副本 marker。
  - authoritative 理由：真正持久化使用的是 pipeline 内现有 `analysis_repository.replace_run_outputs(...)` 路径，而不是 source run analysis objects 的内存复用；脚本只是把既有 authoritative 主链包装成可重复执行的 acceptance 入口。
  - `PRD 未约束此项`：PRD 未规定 authoritative acceptance 脚本的精确命名。我选择 `scripts/run_authoritative_topic_acceptance.py`，理由是名称直接表达“topic rerun + authoritative acceptance”，且位于 L4 允许的 `scripts/` 层。

- `execute-report-v1.md`
  - 对齐要求：diagnosis-report-v1 group_2 要求文档与实际 commit/命令结果一致，避免审计噪音。
  - 实现方式：把 v1 中的占位符替换为真实行数与真实 commit `6f1f179`，并将该修复纳入正式 commit，确保之后 `git status` 不再单独显示 v1 mismatch。

- 本轮未改动 overlay 业务逻辑
  - 对齐要求：用户硬约束与 audit/diagnosis 都指出 blocker 不在 overlay 语义本身；formal relation taxonomy / same-question / cluster membership/type / controversy meaning 都不能动。
  - 实现方式：本轮不触碰 `server/stages/claim_relation_build/` 与 `server/stages/report_assemble/` overlay 逻辑，只补齐 acceptance path 与文档边界。

## 5. what_to_fix 覆盖对账

### group_1 — 补齐 full-acceptance 级 authoritative 验证入口

| 字段 | 内容 |
|---|---|
| group | group_1 / 补齐 full-acceptance 级 authoritative 验证入口 |
| what_to_fix 原文 | 提供一个 execute 可真实运行的 authoritative rerun/acceptance 入口 | ✅ 已落地；新增 `scripts/run_authoritative_topic_acceptance.py`，真实调用 Postgres pipeline 主链 |
| what_to_fix 原文 | 要么新增 full-acceptance 脚本调用正式 pipeline 并持久化 target run 的 analysis tables | ✅ 已落地；脚本调用 `ArchitectAdditionPipeline.run_topic_research()`，经 `analysis_repository.replace_run_outputs(...)` 持久化 target run formal analysis tables |
| what_to_fix 原文 | 要么把现有验证入口明确分成 targeted 与 authoritative 两条路径 | ✅ 已落地；现保留 `scripts/rebuild_relation_report_validation.py` 作为 targeted path，同时新增 `scripts/run_authoritative_topic_acceptance.py` 作为 authoritative path |
| what_to_fix 原文 | 输出中必须显式标记 `full_chain_authoritative_input=true` | ✅ 已落地；authoritative rerun 输出中该字段为 `true` |
| what_to_fix 原文 | 输出中必须显式标记 `persists_authoritative_analysis_tables=true` | ✅ 已落地；新脚本输出中该字段为 `true` |
| what_to_fix 原文 | 并给出 target run 的正式表计数与 final report 路径，供 audit 做全量对账 | ✅ 已落地；输出包含 `formal_analysis_table_counts` 与 `final_report_path` |

`what_not_to_do` 对账：
- 不要只把 debug json 里的 `full_acceptance_eligible` 改成 true -> ✅ 未违反；新增脚本真实调用 authoritative pipeline 并做 DB 计数核验。
- 不要继续复用 source run 的内存对象并把 render-only 结果冒充正式验收 -> ✅ 未违反；本轮 source run 只提供 formal paper selection，target run 的 formal analysis objects 全部重新生成并持久化。
- 不要新增未注册的 topic overlay formal object 来规避验收边界 -> ✅ 未违反；无 schema 变更，无新增 formal object。

### group_2 — 清理本轮执行文档边界

| 字段 | 内容 |
|---|---|
| group | group_2 / 清理本轮执行文档边界 |
| what_to_fix 原文 | 若 execute-report 仍与 commit 不一致，补齐或回退到与实际提交一致的版本，避免下一轮 audit 再耗费精力确认脏工作树 | ✅ 已落地；`execute-report-v1.md` 已写入真实行数与 commit `6f1f179`，并随 commit `daa268f` 一并提交 |

`what_not_to_do` 对账：
- 不要把 blocker 误判成文档问题；该项只是并行清理，不替代 authoritative acceptance rerun -> ✅ 未违反；本轮主修复是 authoritative rerun path，文档清理仅并行完成。

## 6. 文件结构确认
- 本轮新增脚本位于 `scripts/`，符合 L4 `static-file-tree.md` §建议最小内部文件树/§runs 与 docs 层。
- 当前行数：
  - `scripts/run_authoritative_topic_acceptance.py`：176
  - `docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v1.md`：113
  - `docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v2.md`：待回填
- 结构结论：未新增 compat/shim/test 层；未改 schema；未把 authoritative 逻辑塞进 `runs/` debug wrapper。

## 7. 验证结果

### 7.1 脚本编译验证
- 命令：`python -m compileall scripts/run_authoritative_topic_acceptance.py`
- 关键结果：脚本编译通过。
- 覆盖 PRD：L4 脚本层真实可执行性。
- 未覆盖：不证明 authoritative persistence，仍需真实 rerun。

### 7.2 full-acceptance-grade authoritative rerun
- 命令：`python scripts/run_authoritative_topic_acceptance.py --source-run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --target-run-id d9e8c8e8-2d7f-4c14-99e2-b3d186db9831 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理"`
- authoritative target run id：`d9e8c8e8-2d7f-4c14-99e2-b3d186db9831`
- 关键输出：
  - `validation_scope=full_acceptance_authoritative_rerun`
  - `full_acceptance_eligible=true`
  - `full_chain_authoritative_input=true`
  - `persists_authoritative_analysis_tables=true`
  - `final_report_degraded=false`
- formal analysis table persistence 证据（target run DB 计数）：
  - `cross_paper_relations_cross_paper_relation_judgement=10`
  - `confidence_scores_confidence_propagation=24`
  - `claim_clusters_claim_cluster_building=17`
  - `comparison_matrix_comparison_matrix_building=170`
  - `controversy_reports_controversy_report_writing=0`
  - `report_sections_final_report_assembly=44`
  - `final_reports_final_report_assembly=1`
- 更完整的 persisted analysis table 计数还包括：`final_claims_semantic_deduplication=24`、`final_evidences_semantic_deduplication=24`、`graph_nodes_graph_construction=69`、`graph_edges_graph_construction=65`、`cluster_details_representative_claim_writing=17`。
- final report path：`/home/porter/codebase/paper/paper_process/runs/d9e8c8e8-2d7f-4c14-99e2-b3d186db9831/reports/final_report.txt`
- summary path（派生 debug aid，不是正式中继）：`/home/porter/codebase/paper/paper_process/runs/d9e8c8e8-2d7f-4c14-99e2-b3d186db9831/debug/authoritative-topic-acceptance-summary.json`
- 覆盖 PRD：L0/L2/L3/L5/L6/L7 要求的 authoritative rerun + persisted formal outputs；audit 现在可以基于 target run 正式表做全量对账，而不是只看 render-only validation。
- 未覆盖：不替代 audit 对 L5 全章节的独立逐条验收。

### 7.3 overlay 仍为 derived view 的证据
- 命令：`grep final_report.txt for 'topic tension groups:' and '## Topic-level tensions'`
- 关键结果：
  - `runs/d9e8c8e8-2d7f-4c14-99e2-b3d186db9831/reports/final_report.txt:8` -> `- topic tension groups: 1`
  - `...:325` -> `## Topic-level tensions`
- 解释：topic overlay 仍只体现在 final report 渲染层；formal persisted controversy count 仍为 `0`，没有把 overlay 改写成 formal controversy object。
- 覆盖 PRD：用户硬约束 4；L2/L3 未注册 `topic_group` formal object；L7 `FinalReportAssembly` 只编排已有 formal objects。

### 7.4 execute-report-v1 mismatch 清理验证
- 命令：`git diff -- docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v1.md`（修复前查看） + 提交后 `git status --short -- docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v1.md scripts/run_authoritative_topic_acceptance.py`
- 关键结果：提交 `daa268f` 后，上述 scoped status 为空；说明 v1 mismatch 已清理。
- 覆盖 PRD：diagnosis-report-v1 group_2；L0 文档边界清晰要求。

## 8. commit 记录
- `daa268f` — `Add authoritative topic acceptance rerun`
  - 说明：这是本轮解决 blocker 的代码/文档边界 commit；也是建议 rollback 点。

## 9. 已解决的 blocking issues
- `AUDIT-SCOPE-001`
  - 已解决原因：本轮不再依赖 render-only `scripts/rebuild_relation_report_validation.py` 充当 acceptance；新增 authoritative rerun 入口，真实持久化 target run formal analysis tables，并输出可供 audit 直接消费的 target run counts 与 final report path。

## 10. 未解决的问题
- 本轮解决的是 **验收入口 scope** blocker，而不是对 L5 全章节做自我放行；audit 仍需基于 target run `d9e8c8e8-2d7f-4c14-99e2-b3d186db9831` 做独立 full acceptance 审核。
- `cross_paper_relation_judgement.py` 仍然处于 800+ 行预警区，但 diagnosis 已明确它不是本轮 blocker 根因，因此本轮未偏移到拆分任务。

## 11. 分歧说明
- diagnosis-report-v1 允许两种路径：新增 authoritative 脚本，或把现有入口显式分成 targeted 与 authoritative 两条路径。我的选择是**新增 authoritative 脚本，但复用现有 authoritative pipeline 主链**，而不是改写 pipeline 本体；理由是 `pipeline.run_topic_research()` 已具备符合 L0/L6/L7 的正式 persistence 路径，本轮只需把它封装成 audit 可复用的 acceptance 入口即可，避免无必要改动核心编排逻辑。
