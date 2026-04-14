# execute-report-v15

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v14.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v14.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v14.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：按 diagnosis-v14 修复 A14-B1 / A14-B2 / A14-B3，真实改代码、重跑 authoritative run、commit。

## 2. PRD 约束确认
- L0 `index.md` §权威裁决顺序/§全局数据流：正式链必须维持 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，并恢复 `ClaimRelationBuild -> FinalClaimExtract` 的 `feedback_tasks_feedback_orchestration` 回流边。
- L2 `object-lifecycle-table.md` §FinalClaimExtract/§ClaimRelationBuild/§ReportAssemble：正式对象必须包含 `claim_vectors_* / intra_clusters_* / cross_clusters_* / cluster_recalls_* / coverage_gaps_* / merged_claims_* / feedback_tasks_*`；`ReportAssemble` 没有 Topic* 正式对象。
- L3 `PSQL-Schema-Registry.md` §FinalClaimExtract/§ClaimRelationBuild/§ReportAssemble：`EmbeddingClusterRecall`、`MergeRefinement`、`FeedbackOrchestration` 已注册正式表；TopicGroup/TopicTension 未注册，不能进入正式 report。
- L4 `static-file-tree.md` §总体约束/§stage 层/§service-orchestrator 层：新增模块必须放在对应阶段目录；service 只编排 PRD 白名单模块；所有改动文件继续 `<1000` 行。
- L6 `FinalClaimExtract/index.md` §本阶段包含的文档/§阶段职责：服务链必须恢复 `WideRecall -> EmbeddingClusterRecall -> MergeRefinement -> ClaimNormalization -> ReviewApplication -> SemanticDeduplication`。
- L6 `ClaimRelationBuild/index.md` §本阶段包含的文档/§阶段职责：服务链必须恢复 `FeedbackOrchestration` 并产出正式 `feedback_tasks_feedback_orchestration`。
- L6 `ReportAssemble/index.md` §本阶段包含的文档/§交付条件：正式 report 只能由 5 个声明模块组装，不得再写 Topic overlay。
- L7 `FinalClaimExtract-embedding-cluster-recall.md` §核心任务/§失败处理与恢复：必须真实生成 embedding、cluster、recall、coverage gap 输出，不能跳过聚类后假装 merge 已完成。
- L7 `FinalClaimExtract-merge-refinement.md` §模块定位/§数据流：`merged_claims_merge_refinement` 只能由 `MergeRefinement` 产出，`ClaimNormalization` 只能消费它。
- L7 `ClaimRelationBuild-feedback-orchestration.md` §输入对象/§数据流：反馈模块必须消费 graph/relation/confidence + `coverage_gaps_embedding_cluster_recall` + `cross_source_flags_cross_source_validation`。
- L7 `ReportAssemble-final-report-assembly.md` §输入对象/§失败处理与恢复：`FinalReportAssembly` 不得创造 Topic-level tensions 这类 PRD 未声明事实层。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/embedding_cluster_recall.py` | 新增 | 新增正式 EmbeddingClusterRecall 模块，生成 embedding/cluster/recall/coverage gap 输出 | L6 `FinalClaimExtract/index.md`；L7 `FinalClaimExtract-embedding-cluster-recall.md` | 321 | ✅ 安全 |
| `server/stages/final_claim_extract/merge_refinement.py` | 新增 | 新增正式 MergeRefinement 模块，生成 `merged_claims_merge_refinement` 与 sources | L6 `FinalClaimExtract/index.md`；L7 `FinalClaimExtract-merge-refinement.md` | 146 | ✅ 安全 |
| `server/stages/final_claim_extract/service.py` | 修改 | 恢复 6 段正式模块编排顺序 | L6 `FinalClaimExtract/index.md` §本阶段包含的文档 | 88 | ✅ 安全 |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 改为只消费 `merged_claims_merge_refinement`，不再越界代产 merged claims | L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流；L7 `FinalClaimExtract-merge-refinement.md` | 743 | ✅ 安全 |
| `server/stages/claim_relation_build/feedback_orchestration.py` | 新增 | 新增正式 FeedbackOrchestration 模块，产出 feedback tasks | L6 `ClaimRelationBuild/index.md`；L7 `ClaimRelationBuild-feedback-orchestration.md` | 161 | ✅ 安全 |
| `server/stages/claim_relation_build/service.py` | 修改 | 恢复 `Graph -> Relations -> Confidence -> Feedback` 四段正式链 | L6 `ClaimRelationBuild/index.md` §本阶段包含的文档 | 82 | ✅ 安全 |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | 移除 Topic overlay 正式写入，并显式接收 claim vectors | L6 `ClaimRelationBuild/index.md` §正式传递原则；L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` | 161 | ✅ 安全 |
| `server/stages/report_assemble/service.py` | 修改 | 从正式链移除 TopicGroupBuilding，仅保留 5 个 PRD 模块 | L6 `ReportAssemble/index.md` §本阶段包含的文档 | 103 | ✅ 安全 |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | 移除 Topic-level tensions / topic_overlay 写入 | L6 `ReportAssemble/index.md`；L7 `ReportAssemble-final-report-assembly.md` | 250 | ✅ 安全 |
| `server/orchestrator/pipeline.py` | 修改 | 为 ClaimRelationBuild 显式传入 `coverage_gaps_*` 与 `cross_source_flags_*` | L0 `index.md` §全局数据流；L7 `ClaimRelationBuild-feedback-orchestration.md` | 392 | ✅ 安全 |
| `server/infrastructure/db/models/analysis_results.py` | 修改 | 将 WideRecall / EmbeddingClusterRecall / MergeRefinement / FeedbackOrchestration 输出注册进 formal registry | L2 `object-lifecycle-table.md`；L3 `PSQL-Schema-Registry.md` | 334 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v15.md` | 新增 | 记录本轮 PRD 对账、真实验证、链路回归与 commit | AGENTS.md execute 输出要求 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `embedding_cluster_recall.py`：按 L7 `EmbeddingClusterRecall` 的输入/输出合同，真实生成 `claim_vectors_* / intra_* / cross_* / cluster_recalls_* / coverage_gaps_* / supplement_extractions_*`，没有再用 raw claims 直通下游。
- `merge_refinement.py`：按 L7 `MergeRefinement` 让 cluster 成员成为 merge 单元，并产出 `merged_claims_merge_refinement` 与 `merged_claim_sources_merge_refinement`；`ClaimNormalization` 不再代产 merged claims。
- `final_claim_extract/service.py`：按 L6 模块顺序恢复 6 段调用链，FormalClaimExtract 的正式输出与 PRD 模块清单一一对应。
- `claim_normalization.py`：按 L2 对象流转约束改为 `merged_claims -> normalized_claims`，只使用 `merged_claims_merge_refinement` 与 `entity_mentions_wide_recall`；paper profile 与 entity normalization 仍留在本模块职责内。
- `feedback_orchestration.py` + `claim_relation_build/service.py` + `pipeline.py`：按 L0/L6/L7 恢复正式 feedback 回流边，输入显式来自 graph/relation/confidence + `coverage_gaps_embedding_cluster_recall` + `cross_source_flags_cross_source_validation`，输出为正式 `feedback_tasks_feedback_orchestration`。
- `cross_paper_relation_judgement.py`、`report_assemble/service.py`、`final_report_assembly.py`：按 L6/L7/L5 移除 Topic* 对 formal relation/report 的写入；Topic helper 文件虽仍在代码库，但已不再被 `run-topic` 正式链调用。PRD 未要求必须物理删除文件，因此本轮选择“从正式链移除且不再入 report”，不新增 debug 旁路。
- `analysis_results.py`：按 L2/L3 把当前服务真实产出的 PRD 声明对象补齐到 registered outputs，避免 formal chain 出现“代码有输出但 snapshot/DB 无正式表”的漂移。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 / 把当前 server stage contract 拉回 PRD 白名单 | 先改 stage service 与 pipeline 的正式调用骨架：FinalClaimExtractService 必须预留 EmbeddingClusterRecall/MergeRefinement | ✅ 已落地 | `server/stages/final_claim_extract/service.py` 恢复 6 段编排；新增 `embedding_cluster_recall.py`、`merge_refinement.py` | - |
| group_1 / 把当前 server stage contract 拉回 PRD 白名单 | ClaimRelationBuildService 必须预留 FeedbackOrchestration，并接收其 PRD 所需输入 | ✅ 已落地 | `server/stages/claim_relation_build/service.py`、`server/stages/claim_relation_build/feedback_orchestration.py`、`server/orchestrator/pipeline.py` | - |
| group_1 / 把当前 server stage contract 拉回 PRD 白名单 | ReportAssembleService 与 FinalReportAssembly 只保留 PRD 声明的 5 个模块输入 | ✅ 已落地 | `server/stages/report_assemble/service.py`、`server/stages/report_assemble/final_report_assembly.py` | - |
| group_1 / 把当前 server stage contract 拉回 PRD 白名单 | 同步更新 `analysis_results_table_specs`，让 PRD 声明输出成为当前 server 正式链的 registered outputs | ✅ 已落地 | `server/infrastructure/db/models/analysis_results.py` | - |
| group_1 / what_not_to_do | 不要新增旧兼容入口 | ✅ 未违反 | 所有改动都留在既有 `server/stages/*` 与 `server/orchestrator/pipeline.py` | - |
| group_1 / what_not_to_do | 不要把缺失模块偷偷塞回现有文件里冒充已补齐 | ✅ 未违反 | 新增独立 `embedding_cluster_recall.py`、`merge_refinement.py`、`feedback_orchestration.py` | - |
| group_1 / what_not_to_do | 不要继续允许 Topic* 通过 final report 主对象入链 | ✅ 未违反 | `service.py` / `final_report_assembly.py` 已移除 Topic* 调用与写入 | - |
| group_2 / 补齐 EmbeddingClusterRecall + MergeRefinement 到 FinalClaimExtract 正式链 | 新增正式模块文件并把 `claim_normalization.py` 从“代产 merged_claims”改回只消费 `merged_claims_merge_refinement` | ✅ 已落地 | 新增 `embedding_cluster_recall.py`、`merge_refinement.py`；修改 `claim_normalization.py` | - |
| group_2 / 补齐 EmbeddingClusterRecall + MergeRefinement 到 FinalClaimExtract 正式链 | EmbeddingClusterRecall 至少要正式生成并返回 PRD 声明的 `claim_vectors_* / intra_clusters_* / cross_clusters_* / cluster_recalls_* / coverage_gaps_*` | ✅ 已落地 | `embedding_cluster_recall.py` + `analysis_results.py` + authoritative rerun 输出计数 | - |
| group_2 / 补齐 EmbeddingClusterRecall + MergeRefinement 到 FinalClaimExtract 正式链 | MergeRefinement 正式生成 `merged_claims_merge_refinement`，下游 ClaimNormalization 只接这个对象 | ✅ 已落地 | `merge_refinement.py`、`final_claim_extract/service.py`、`claim_normalization.py` | - |
| group_2 / what_not_to_do | 不要把聚类/merge 逻辑继续塞在 `claim_normalization.py` 里 | ✅ 未违反 | 聚类与 merge 已拆到独立模块 | - |
| group_2 / what_not_to_do | 不要只创建空壳文件和空列表冒充模块完成 | ✅ 未违反 | rerun 后 `claim_vectors=778`、`intra_clusters=640`、`cross_clusters=19`、`cluster_recalls=292`、`merged_claims=640` | - |
| group_2 / what_not_to_do | 不要绕过 `coverage_gaps_embedding_cluster_recall` | ✅ 未违反 | 模块真实返回该正式对象；本 run 结果为真实空集 `0` 行，而非缺字段 | - |
| group_3 / 补齐 FeedbackOrchestration 到 ClaimRelationBuild 正式链 | 新增 `feedback_orchestration.py`，在 ClaimRelationBuildService 中于 `ConfidencePropagation` 之后执行 | ✅ 已落地 | `server/stages/claim_relation_build/feedback_orchestration.py`、`service.py` | - |
| group_3 / 补齐 FeedbackOrchestration 到 ClaimRelationBuild 正式链 | 显式消费 graph/relation/confidence + `coverage_gaps_embedding_cluster_recall` + `cross_source_flags_cross_source_validation` | ✅ 已落地 | `feedback_orchestration.py` 签名；`pipeline.py` / `service.py` 传参 | - |
| group_3 / 补齐 FeedbackOrchestration 到 ClaimRelationBuild 正式链 | 输出必须是正式 `feedback_tasks_feedback_orchestration`，进入当前 server 正式链与 snapshot | ✅ 已落地 | `feedback_orchestration.py`、`analysis_results.py`、authoritative rerun `feedback_tasks=36` | - |
| group_3 / what_not_to_do | 不要把 feedback 伪装成 log/warning | ✅ 未违反 | 反馈以正式 analysis output 落库/入 snapshot | - |
| group_3 / what_not_to_do | 不要只在 report 文本里描述 gap 而不生成正式任务 | ✅ 未违反 | final report 不承担 feedback；正式任务在 `feedback_tasks_feedback_orchestration` | - |
| group_3 / what_not_to_do | 不要通过全量重跑替代定向 feedback task | ✅ 未违反 | 模块输出带 `target_module / target_paper_ids / target_claim_ids` 的定向任务 | - |
| group_4 / 把 Topic* 从正式 ReportAssemble 链移除，并做 authoritative 对账 | 从正式 `run-topic` 链移除 TopicGroupBuilding / TopicTensionWriting | ✅ 已落地 | `report_assemble/service.py`、`final_report_assembly.py` | - |
| group_4 / 把 Topic* 从正式 ReportAssemble 链移除，并做 authoritative 对账 | `FinalReportAssembly` 只消费 PRD 声明的 cluster/details/matrix/controversy/confidence/evidence | ✅ 已落地 | `final_report_assembly.py` 签名与拼装逻辑 | - |
| group_4 / 把 Topic* 从正式 ReportAssemble 链移除，并做 authoritative 对账 | 最好同时移除 `apply_topic_overlay()` 对 formal relation payload 的写入 | ✅ 已落地 | `cross_paper_relation_judgement.py` 删除 `apply_topic_overlay()` 调用 | - |
| group_4 / what_not_to_do | 不要把 Topic-level tensions 改名后继续写进 final report | ✅ 未违反 | 当前 run `final_report.txt` / `full_report` / `report_sections` 均无 Topic section | - |
| group_4 / what_not_to_do | 不要通过 `quality_flags` 或 `matrix_ref` 继续保留 topic overlay | ✅ 未违反 | 当前 run `matrix_ref` 无 `topic_overlay` | - |
| group_4 / what_not_to_do | 不要把 Topic* 硬塞进现有 controversy 对象冒充 PRD 已声明结构 | ✅ 未违反 | `controversy_reports_*` 保持 PRD 字段面，无 topic refs | - |

## 6. 文件结构确认
- `embedding_cluster_recall.py` 321 行；`merge_refinement.py` 146 行；`feedback_orchestration.py` 161 行；`claim_normalization.py` 743 行；其余修改文件均远低于 800 行预警线。
- 本轮未创建任何 L4 未声明的新目录；新增模块均位于对应阶段目录下。

## 7. 验证结果

### 7.1 编译验证
- 命令：`python -m compileall server/stages/final_claim_extract server/stages/claim_relation_build server/stages/report_assemble server/orchestrator`
- 结果：所有修改文件编译通过。
- 覆盖 PRD：L4 文件结构与真实导入链可运行性。
- 未覆盖：不替代 authoritative run 数据面验证。

### 7.2 authoritative rerun
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 结果：全链成功；`final_claims=18`、`relations=2`、`feedback_tasks=36`、`clusters=16`、`reports=1`。
- 覆盖 PRD：L0/L6 正式链真实执行；B1/B2/B3 对应模块真实入链/出链。
- 未覆盖：不替代 audit 对最终 claim 语义质量的逐条全文复核。

### 7.3 snapshot / report 对账
- 命令：`python - <<'PY' ... analysis-snapshot/report checks ... PY`
- 关键结果：
  - `claim_vectors=778`、`intra_clusters=640`、`cross_clusters=19`、`cluster_recalls=292`、`coverage_gaps=0`、`merged_claims=640`。
  - `feedback_tasks_feedback_orchestration=36`。
  - `relation_topic_hits=0`；`report_has_topic_level_tensions=false`；`matrix_ref_has_topic_overlay=false`；`topic_sections=[]`。
- 覆盖 PRD：L2/L3 正式对象已进入 snapshot/DB；L5/L6/L7 要求的 Topic* 正式输出已退出当前 run。
- 未覆盖：未对所有 relation explanation 做人工语义判断。

## 8. 链路回归结论
- group_1（stage contract 白名单）
  - `FinalClaimExtractService.run`：6 段模块顺序与 L6 一致。✅
  - `ClaimRelationBuildService.run`：4 段模块顺序与 L6 一致。✅
  - `ReportAssembleService.run`：仅 5 个 PRD 模块，无 Topic*。✅
  - `analysis_results_table_specs`：Embedding/Feedback 正式输出已注册，Topic* 未注册。✅
  - 收敛判断：已收敛。
- group_2（EmbeddingClusterRecall + MergeRefinement）
  - 上游 `WideRecall`：`raw_claims=778`。✅
  - 中游 `EmbeddingClusterRecall`：`claim_vectors=778`、`intra_clusters=640`、`cross_clusters=19`、`cluster_recalls=292`。✅
  - 中游 `MergeRefinement`：`merged_claims=640`、`merged_claim_sources=845`。✅
  - 下游 `ClaimNormalization`：只消费 merged claims，`normalized_claims=768`。✅
  - 收敛判断：已收敛。
- group_3（FeedbackOrchestration）
  - 上游 `GraphConstruction`：`graph_nodes=59`、`graph_edges=49`。✅
  - 中游 `CrossPaperRelationJudgement` / `ConfidencePropagation`：`relations=2`、`confidence=18`。✅
  - 下游 `FeedbackOrchestration`：显式消费 `coverage_gaps_*` 与 `cross_source_flags_*` 后产出 `feedback_tasks=36`。✅
  - 回流边：正式对象 `feedback_tasks_feedback_orchestration` 已入 snapshot/DB。✅
  - 收敛判断：已收敛。
- group_4（Topic* 移除）
  - relation 层：当前 run `dimension_comparison` 无 `topic_signature/topic_tension/topic_reasons`。✅
  - report 层：`final_report.txt`、`full_report`、`report_sections` 均无 `Topic-level tensions`。✅
  - formal refs：`matrix_ref` 无 `topic_overlay`。✅
  - 收敛判断：已收敛。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `FinalClaimExtractService.run`、`ClaimRelationBuildService.run`、`ReportAssembleService.run` 的 import/call 与各自 L6 模块清单逐项一致，没有缺失项也没有 Topic* 额外项。 | ✅ 通过 | 直接检查三处 `service.py`；当前分别为 6 段、4 段、5 段；`ReportAssembleService.run()` 已无 `build_topic_tension_groups()`。 | - |
| group_1 | `pipeline.py` 为 ClaimRelationBuild 传入 FeedbackOrchestration 所需正式输入，而不是依赖隐藏全局状态。 | ✅ 通过 | `pipeline.py` 现显式传入 `coverage_gaps=final_claim_extract_outputs["coverage_gaps_embedding_cluster_recall"]` 与过滤后的 `cross_source_flags_cross_source_validation`。 | - |
| group_1 | `analysis_results_table_specs()` 与 PRD 声明正式输出对齐，至少新增 EmbeddingClusterRecall 全套输出与 `feedback_tasks_feedback_orchestration`，且没有 TopicGroup/TopicTension 正式表。 | ✅ 通过 | 直接检查 `analysis_results.py`；新增 WideRecall/Embedding/Merge/Feedback 正式规格，且仍无 TopicGroup/TopicTension 规格。 | - |
| group_2 | `server/stages/final_claim_extract/` 存在 `embedding_cluster_recall.py` 与 `merge_refinement.py`，且 `FinalClaimExtractService.run()` 实际调用二者。 | ✅ 通过 | 新文件存在；`service.py` 调用顺序已恢复到 `WideRecall -> EmbeddingClusterRecall -> MergeRefinement -> ClaimNormalization ...`。 | - |
| group_2 | `claim_normalization.py` 不再构造 `merged_claims_merge_refinement`，而是以 `merged_claims_merge_refinement` 为输入。 | ✅ 通过 | `build_claim_normalization_outputs()` 签名现为 `merged_claims`; 返回值中已无 `merged_claims_merge_refinement`；该对象由 `merge_refinement.py` 独立产出。 | - |
| group_2 | authoritative rerun 后 analysis snapshot/DB 中存在 EmbeddingClusterRecall 与 MergeRefinement 的正式输出表行。 | ✅ 通过 | rerun 输出：`claim_vectors=778`、`intra_clusters=640`、`cross_clusters=19`、`cluster_recalls=292`、`merged_claims=640`、`merged_claim_sources=845`。 | - |
| group_3 | `ClaimRelationBuildService.run()` 实际调用 `build_feedback_orchestration_outputs()`（或等价正式函数），并返回 `feedback_tasks_feedback_orchestration`。 | ✅ 通过 | 直接检查 `claim_relation_build/service.py`；返回字典已合并 `feedback`。 | - |
| group_3 | FeedbackOrchestration 的输入包含 `coverage_gaps_embedding_cluster_recall` 与 `cross_source_flags_cross_source_validation`。 | ✅ 通过 | 直接检查 `feedback_orchestration.py` 签名与 `pipeline.py` / `service.py` 传参。 | - |
| group_3 | authoritative rerun 后 analysis snapshot/DB 中存在 `feedback_tasks_feedback_orchestration`，即便本 run 结果为空也必须走到正式输出对象并可审计。 | ✅ 通过 | 当前 run 非空：`feedback_tasks=36`。 | - |
| group_4 | `ReportAssembleService.run()` 与 `build_final_report()` 的参数里都不再出现 `topic_groups`；`run-topic` 正式链不可达 `build_topic_tension_groups()` 与 `build_topic_tension_sections()`。 | ✅ 通过 | 直接检查 `report_assemble/service.py`、`final_report_assembly.py` 签名与调用；两处都已移除 `topic_groups`。 | - |
| group_4 | authoritative rerun 后 `final_report.txt`、`final_reports_final_report_assembly.full_report`、`report_sections_final_report_assembly` 都不含 `Topic-level tensions`/`topic_overlay`。 | ✅ 通过 | snapshot 检查结果：`report_has_topic_level_tensions=false`、`report_has_topic_overlay=false`、`matrix_ref_has_topic_overlay=false`、`topic_sections=[]`。 | - |
| group_4 | 最终报告只由 PRD 声明的 5 个 ReportAssemble 模块产物组装，且 matrix/controversy/cluster active 集合彼此一致。 | ✅ 通过 | 当前 `ReportAssembleService.run()` 仅返回 `clusters/details/matrix/controversies/report`；rerun 计数为 `clusters=16`、`matrix=160`、`controversies=0`、`reports=1`，无 topic refs。 | - |

## 10. commit 记录
- `HEAD (本轮最终 commit；精确 hash 见最终 CLI 输出，避免 amend 递归改写 hash)` — `Restore PRD stage contracts for claim extraction feedback and report assembly`

## 11. 已解决的 blocking issues
- `A14-B1`：已解决。`EmbeddingClusterRecall` 与 `MergeRefinement` 已真实实现并进入正式链；`ClaimNormalization` 不再越界代产 merged claims。
- `A14-B2`：已解决。`FeedbackOrchestration` 已真实实现并通过 formal output `feedback_tasks_feedback_orchestration` 恢复回流边。
- `A14-B3`：已解决。Topic* 已从 `run-topic` 正式链移除；当前 run 的最终报告与正式 sections 均不再出现 `Topic-level tensions` / `topic_overlay`。

## 12. 未解决的问题
- `coverage_gaps_embedding_cluster_recall` 在当前 authoritative run 为 0 行；这说明本次 minimal clustering 实现没有为该 run 触发 gap 记录。当前不影响 B1/B2 的正式对象恢复，因为对象已真实存在且回流任务由 cross-source flags / isolated claims 产生；但 coverage gap 质量是否足够仍需后续 audit 继续审查。
- Topic helper 文件 `server/stages/report_assemble/topic_group_building.py`、`topic_tension_writing.py` 与 `server/stages/claim_relation_build/topic_overlay.py` 仍保留在仓库中但不再入正式链；PRD 未要求物理删除，本轮只做正式边界修复。

## 13. 分歧说明
- 无。实现顺序与 diagnosis-v14 `fix_order`/`execute_plan` 一致，仅在 PRD 未约束聚类参数时选择了 deterministic rule-based minimal implementation；该选择未违反 L0-L7 约束，且已在 authoritative rerun 中产生真实正式输出。
