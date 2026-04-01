---
id: static_file_tree
label: 静态文件树
order: 10
parent_id: architecture_root
stage_type: control
main_semantic: StaticFileTree
sub_semantic: ProgramScriptLayout
---

# 程序脚本静态文件树

本文件描述的不是文档目录，而是**建议实现的程序脚本文件树**。它的目标是把系统拆到足够细，避免任何一个脚本膨胀成几千行的巨型文件。

---

## 总体约束

### 1. 单文件最大行数

- 任意 `.py` / `.ts` / `.tsx` / `.sql` / `.sh` / `.ps1` 脚本文件**最多 1000 行**。
- 若一个文件接近 800 行，就应当主动拆分，不允许等到 1200~3000 行后再补救。
- 任何核心业务模块都不能以“先写进一个大文件里，后面再拆”为默认策略。

### 2. 拆分原则

- 一个文件只承载一个稳定职责。
- API 路由、编排、领域对象、数据库、provider、worker、规则函数、prompt 模板必须分开。
- 若同一阶段下存在多种对象处理路径，必须拆成多个脚本，而不是塞进一个“万能 service”。

### 3. 正式数据边界

- 数据库是唯一正式转递源。
- `runs/` 只用于调试、副本、核查、排障。
- `paper-assets/` 承担可复用资产缓存，但结构化正式状态仍需回写数据库。

---

## 建议程序文件树

```text
project-root/
├─ app/
│  └─ main.py                                  # 兼容入口，仅负责暴露 app
├─ backend/
│  ├─ api/
│  │  ├─ app_factory.py                        # create_app / middleware / router mount
│  │  ├─ dependencies/
│  │  │  ├─ db_session.py                      # DB session 注入
│  │  │  ├─ request_context.py                 # request_id / run_id / auth context
│  │  │  └─ services.py                        # service locator / DI glue
│  │  ├─ routes/
│  │  │  ├─ health_routes.py                   # /health
│  │  │  ├─ run_routes.py                      # /runs create/status/retry/cancel
│  │  │  ├─ run_paper_routes.py                # /runs/{id}/papers / extraction / summary
│  │  │  ├─ paper_asset_routes.py              # /papers/{paper_id} / claims / relations
│  │  │  └─ debug_routes.py                    # debug / internal only
│  │  └─ presenters/
│  │     ├─ run_presenter.py                   # run response shaping
│  │     ├─ paper_presenter.py                 # paper asset response shaping
│  │     └─ report_presenter.py                # report / matrix / controversy response shaping
│  ├─ application/
│  │  ├─ orchestrator/
│  │  │  ├─ run_orchestrator.py                # 总编排入口
│  │  │  ├─ phase_gatekeeper.py                # 阶段放行 / blocked 检查
│  │  │  └─ rerun_planner.py                   # paper 级 / run 级重跑规划
│  │  ├─ services/
│  │  │  ├─ intake/
│  │  │  │  ├─ paper_retrieval_service.py      # PaperIntake + PaperRetrieval
│  │  │  │  ├─ content_acquisition_service.py  # PaperIntake + ContentAcquisition
│  │  │  │  └─ query_builder.py                # retrieval query build / normalization
│  │  │  ├─ plugin_preprocess/
│  │  │  │  ├─ asset_normalization_service.py  # PluginPreprocess + AssetNormalization
│  │  │  │  ├─ pdf_inspector.py                # PDF existence / shape / checksum
│  │  │  │  └─ parse_reuse_decider.py          # parse reuse or rerun decision
│  │  │  ├─ parse/
│  │  │  │  ├─ mineru_parse_service.py         # PaperParse + MineruStructuredExtraction
│  │  │  │  ├─ parse_manifest_builder.py       # parse_artifact_manifest build
│  │  │  │  └─ parse_bundle_validator.py       # bundle completeness validation
│  │  │  ├─ structured_preprocess/
│  │  │  │  ├─ physical_splitting_service.py   # StructuredPreprocess + PhysicalSplitting
│  │  │  │  ├─ text_cleaning_service.py        # StructuredPreprocess + TextCleaning
│  │  │  │  ├─ image_understanding_service.py  # StructuredPreprocess + ImageUnderstanding
│  │  │  │  ├─ table_structuring_service.py    # StructuredPreprocess + TableStructuring
│  │  │  │  ├─ chunk_fusion_service.py         # StructuredPreprocess + ChunkFusion
│  │  │  │  └─ cross_source_validation_service.py # StructuredPreprocess + CrossSourceValidation
│  │  │  ├─ final_claim_extract/
│  │  │  │  ├─ wide_recall_service.py          # FinalClaimExtract + WideRecall
│  │  │  │  ├─ embedding_cluster_recall_service.py # FinalClaimExtract + EmbeddingClusterRecall
│  │  │  │  ├─ merge_refinement_service.py     # FinalClaimExtract + MergeRefinement
│  │  │  │  ├─ claim_normalization_service.py  # FinalClaimExtract + ClaimNormalization
│  │  │  │  ├─ review_application_service.py   # FinalClaimExtract + ReviewApplication
│  │  │  │  └─ semantic_deduplication_service.py # FinalClaimExtract + SemanticDeduplication
│  │  │  ├─ claim_relation_build/
│  │  │  │  ├─ graph_construction_service.py   # ClaimRelationBuild + GraphConstruction
│  │  │  │  ├─ cross_paper_relation_service.py # ClaimRelationBuild + CrossPaperRelationJudgement
│  │  │  │  ├─ confidence_propagation_service.py # ClaimRelationBuild + ConfidencePropagation
│  │  │  │  └─ feedback_orchestration_service.py # ClaimRelationBuild + FeedbackOrchestration
│  │  │  └─ report_assemble/
│  │  │     ├─ claim_cluster_building_service.py # ReportAssemble + ClaimClusterBuilding
│  │  │     ├─ representative_claim_writing_service.py # ReportAssemble + RepresentativeClaimWriting
│  │  │     ├─ comparison_matrix_service.py    # ReportAssemble + ComparisonMatrixBuilding
│  │  │     ├─ controversy_report_service.py   # ReportAssemble + ControversyReportWriting
│  │  │     └─ final_report_assembly_service.py # ReportAssemble + FinalReportAssembly
│  │  ├─ rules/
│  │  │  ├─ latex_cleaning_rules.py            # LaTeX / OCR / token cleaning rules
│  │  │  ├─ section_classification_rules.py    # 章节识别规则
│  │  │  ├─ table_linearization_rules.py       # 表格转文本规则
│  │  │  ├─ figure_slot_rules.py               # 图片 / 图注 slot 对齐规则
│  │  │  └─ confidence_rules.py                # confidence rule priors / penalties
│  │  └─ prompts/
│  │     ├─ wide_recall_prompts.py             # wide recall prompts
│  │     ├─ merge_refinement_prompts.py        # merge refinement prompts
│  │     ├─ review_prompts.py                  # review prompts
│  │     ├─ relation_judge_prompts.py          # relation judge prompts
│  │     └─ report_writer_prompts.py           # report writing prompts
│  ├─ domain/
│  │  ├─ enums/
│  │  │  ├─ claim_enums.py                     # claim_type / direction / strength
│  │  │  ├─ evidence_enums.py                  # evidence stance / source type
│  │  │  ├─ relation_enums.py                  # agree / contradict / refine / independent
│  │  │  └─ quality_enums.py                   # quality flags / blocked reasons
│  │  ├─ models/
│  │  │  ├─ paper_models.py                    # paper / content / parse domain models
│  │  │  ├─ preprocess_models.py               # block / table / image / chunk models
│  │  │  ├─ claim_models.py                    # claim / evidence / entity models
│  │  │  ├─ graph_models.py                    # graph / relation / confidence models
│  │  │  └─ report_models.py                   # cluster / matrix / controversy / final report models
│  │  └─ contracts/
│  │     ├─ intake_contracts.py                # intake I/O contracts
│  │     ├─ parse_contracts.py                 # parse manifest / parse file contracts
│  │     ├─ preprocess_contracts.py            # preprocess outputs contracts
│  │     ├─ claim_contracts.py                 # claim/evidence contracts
│  │     ├─ relation_contracts.py              # relation/confidence contracts
│  │     └─ report_contracts.py                # report output contracts
│  ├─ infrastructure/
│  │  ├─ db/
│  │  │  ├─ base.py                            # SQLAlchemy base / metadata
│  │  │  ├─ session.py                         # async session factory
│  │  │  ├─ models/
│  │  │  │  ├─ run_models.py                   # runs / run_events / run_paper_links
│  │  │  │  ├─ paper_models.py                 # papers / paper_contents / paper_parses
│  │  │  │  ├─ preprocess_models.py            # text_blocks / raw_tables / raw_images / clean_* / fused_chunks
│  │  │  │  ├─ claim_models.py                 # raw_claims / final_claims / evidences / entities / dedup_*
│  │  │  │  ├─ relation_models.py              # graph_* / cross_paper_relations / confidence_scores
│  │  │  │  └─ report_models.py                # claim_clusters / comparison_matrix / controversy_reports / final_reports
│  │  │  ├─ repositories/
│  │  │  │  ├─ run_repository.py               # run state read/write
│  │  │  │  ├─ paper_repository.py             # paper asset read/write
│  │  │  │  ├─ preprocess_repository.py        # preprocess objects read/write
│  │  │  │  ├─ claim_repository.py             # claim/evidence/entity read/write
│  │  │  │  ├─ relation_repository.py          # graph/relation/confidence read/write
│  │  │  │  └─ report_repository.py            # cluster/matrix/report read/write
│  │  │  └─ migrations/
│  │  │     ├─ versions/
│  │  │     └─ env.py
│  │  ├─ clients/
│  │  │  ├─ pubmed_client.py                   # PubMed search / summary / abstract
│  │  │  ├─ pmc_client.py                      # PMC mapping / pdf fetch
│  │  │  ├─ mineru_client.py                   # MinerU upload / poll / download
│  │  │  ├─ embedding_client.py                # embedding provider
│  │  │  └─ llm_client.py                      # LLM provider wrapper
│  │  ├─ storage/
│  │  │  ├─ workspace_fs.py                    # runs / paper-assets file layout helpers
│  │  │  ├─ parse_asset_store.py               # parse bundle save/load
│  │  │  ├─ report_asset_store.py              # report outputs save/load
│  │  │  └─ checksum_store.py                  # asset checksum / reuse cache helpers
│  │  └─ queue/
│  │     ├─ celery_app.py                      # celery app init
│  │     ├─ routing.py                         # task routing / queue names
│  │     └─ retry_policy.py                    # retry / backoff rules
│  ├─ workers/
│  │  ├─ tasks/
│  │  │  ├─ intake_tasks.py                    # retrieval / content tasks
│  │  │  ├─ parse_tasks.py                     # plugin_pre / parse tasks
│  │  │  ├─ preprocess_tasks.py                # preprocess tasks
│  │  │  ├─ claim_tasks.py                     # claim extraction tasks
│  │  │  ├─ relation_tasks.py                  # relation/confidence tasks
│  │  │  └─ report_tasks.py                    # cluster/report tasks
│  │  └─ task_entrypoints/
│  │     ├─ run_task_entry.py                  # run pipeline entry
│  │     ├─ paper_task_entry.py                # single paper entry
│  │     └─ rerun_task_entry.py                # rerun / partial rebuild entry
│  └─ core/
│     ├─ config.py                             # settings / env
│     ├─ logging.py                            # structured logging helpers
│     ├─ validation.py                         # contract validation
│     ├─ line_budget.py                        # 单文件行数预算检查规则
│     └─ errors.py                             # shared exception taxonomy
├─ scripts/
│  ├─ check_line_budget.py                     # 检查脚本文件是否超过 1000 行
│  ├─ export_openapi.py                        # 导出 openapi
│  ├─ rebuild_report_snapshot.py               # 重建报告副本
│  └─ verify_parse_bundle.py                   # 校验 parse bundle 完整性
├─ tests/
│  ├─ unit/
│  │  ├─ intake/
│  │  ├─ parse/
│  │  ├─ preprocess/
│  │  ├─ claim/
│  │  ├─ relation/
│  │  └─ report/
│  ├─ integration/
│  │  ├─ intake_flow_test.py
│  │  ├─ parse_flow_test.py
│  │  ├─ preprocess_flow_test.py
│  │  ├─ claim_flow_test.py
│  │  ├─ relation_flow_test.py
│  │  └─ report_flow_test.py
│  └─ regression/
│     ├─ end_to_end_report_test.py
│     └─ structured_lineage_test.py
├─ openapi/
│  └─ openapi.yaml
├─ schemas/
│  ├─ run_create_request.json
│  ├─ paper_asset_response.json
│  ├─ claim_response.json
│  ├─ relation_response.json
│  └─ report_response.json
├─ paper-assets/
│  └─ {paper_id}/
│     ├─ content/
│     ├─ parse/
│     ├─ claims/
│     └─ reports/
├─ runs/
│  └─ {run_id}/
│     ├─ logs/
│     ├─ papers/
│     ├─ summary/
│     └─ debug/
└─ docs/
   ├─ shared/
   ├─ api/
   └─ runs/
```

---

## 静态树约束细化

### 1. service 层约束
- 任一 `*_service.py` 最多 1000 行。
- 若某阶段逻辑超过 1000 行，必须继续拆成：
  - orchestration service
  - normalizer / builder / validator
  - rule helpers
  - prompt / render helpers

### 2. repository 层约束
- 任一 repository 文件只处理一个稳定对象域。
- 不允许一个 `repository.py` 同时塞 run、paper、claim、graph、report 全部读写。

### 3. db models 层约束
- ORM model 必须按对象域拆分。
- 不允许把所有表都写进一个 `models.py` 里。

### 4. worker 层约束
- task 文件按阶段拆分。
- 不允许一个 `tasks.py` 串起 intake、parse、preprocess、claim、relation、report 全链路。

### 5. tests 层约束
- 单测按阶段与对象域拆分。
- integration 测试按链路拆分。
- regression 测试只放跨阶段闭环验证，不承载细碎单元逻辑。

### 6. line budget 强制检查
- 项目应提供 `scripts/check_line_budget.py`。
- CI 或本地验收必须检查脚本文件行数是否超过 1000 行。
- 超过上限的文件默认视为结构设计失败，而不是“后面再整理”。

---

## 与正式数据边界的关系

- `backend/infrastructure/db/models/*` 与 `repositories/*` 对应正式结构化数据面。
- `paper-assets/` 保存可复用的大对象资产。
- `runs/` 只保存调试副本、日志、导出快照和排障信息。
- 后续阶段之间的正式传递，一律以 DB 主表为准，不能绕过 DB 直接串 `runs/` 文件。

## authority 来源

- `./index.md`
- `../architecturePRD.md`
- `../20260328-quality_/architecturePRD-v3.md`
- `../20260328-quality_/StorgePRD-v2.md`
- `../../old/Server/Medical/backtend/README.md`
- `../../old/Server/Medical/backtend/backend/`
