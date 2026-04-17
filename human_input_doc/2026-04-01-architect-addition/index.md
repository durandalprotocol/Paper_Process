---
id: architecture_root
label: 全局架构总控
order: 0
parent_id: root
stage_type: control
main_semantic: ArchitectureRoot
sub_semantic: OrchestrationIndex
outputs:
  - ordered_document_index
  - data_transfer_principles
  - authority_contract
---

# 全局架构总控

本目录按**纯语义命名**组织，所有文档的顺序只由头部元数据 `order` 与 `branch` 决定。除了本文件，其他文档都不再用抽象编号编排；本文件负责把所有细分文档完整编排出来。

## 全局正式原则

### 数据库是唯一正式转递源
- 所有阶段之间的正式数据传递都必须经过数据库主表。
- 文件系统资产目录只承担被数据库索引的正式大对象资产存储、结果缓存与调试副本职责。
- `runs/` 只保留为调试、核查、回放与排障入口，不承担正式业务中继。

### 文档引用规则
- 文档中只按“主语义 + 子语义”引用其他模块。
- 提到上游模块或下游模块时，必须附上跨目录 md 链接。
- 抽象执行位只保留在本文件的编排表里，不进入其他文档正文命名。

### 对象命名规则
- 正式对象统一按 `主对象_阶段子语义` 命名。
- 同一个正式对象在全文中只允许出现一个正式主名；正文、表格、流程、示意结构、放行条件、质量要求中一律直接使用正式对象全名。
- 不允许简称，不允许括号别名，不允许裸名、旧名、临时名与正式主名并列出现。
- 同一对象若在同一文档中出现两种以上叫法，视为文档不合格。
- 对象生命周期必须在《对象周期表》中统一维护，并在各 stage `index.md` 中显式回指。

### 权威裁决顺序
- [index.md](./index.md) 负责全局架构、阶段顺序与正式传递边界。
- [shared-semantics.md](./shared-semantics.md) 负责跨阶段共享字段主名、共享状态语义与通用契约。
- [object-lifecycle-table.md](./object-lifecycle-table.md) 负责正式对象主名、正式/中间/辅助属性与生命周期。
- [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md) 负责唯一正式 schema。
- [acceptance-standards.md](./acceptance-standards.md) 负责结果验收能力下限。
- 各阶段 `index.md` 与模块文档全部视为派生说明，不得再单独定义与上述文档冲突的正式对象主名或共享字段主名。

### Parse 大对象资产原则
- `full.md`
- `content_list_v2.json`
- `*_content_list.json`
- `layout.json`
- `*_model.json`
- `images/`

以上对象共同构成由 `paper_parses_mineru_structured_extraction` 与 `parse_bundles_mineru_structured_extraction` 索引的正式 parse 大对象资产。其中 `content_list_v2.json` 负责阅读顺序骨架，`*_content_list.json` 负责扁平对账与补充索引，`layout.json` 负责 block / line / span provenance，`*_model.json` 负责表图 caption / footnote / ref_text 补丁，`full.md` 仅作为渲染与回查辅助层。数据库仍是唯一正式转递源；任何后续阶段都必须先通过正式对象定位该资产，再读取资产内容，且不得再把 `full.md` 当成唯一主消费面；`full.md` 缺失也不得被解释为结构化 authority 必然失败。

### MinerU 初始产物原则
- MinerU 的正式初始产物目录形态以 `paper-assets/{paper_id}/parse/mineru/` 为准。
- `PaperParse` 首次生产时就必须直接输出这种目录结构，而不是先落临时结构再由下游整理。
- 后续阶段必须先通过 `paper_parses_mineru_structured_extraction` 与 `parse_bundles_mineru_structured_extraction` 定位该目录，再消费其中的 `full.md / content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/`。

## 全文档编排索引（按 order 排序）

| order | 主语义 + 子语义 | md 链接 | 作用 |
|---|---|---|---|
| 10 | StaticFileTree + ProgramScriptLayout | [static-file-tree.md](./static-file-tree.md) | 程序脚本静态文件树与拆分约束 |
| 14 | SharedSemantics + UnifiedFieldContract | [shared-semantics.md](./shared-semantics.md) | 共享字段主名与跨阶段通用语义契约 |
| 15 | ObjectLifecycleTable + UnifiedObjectLifecycle | [object-lifecycle-table.md](./object-lifecycle-table.md) | 正式对象、生命周期与阶段归属统一口径 |
| 16 | PSQLSchemaRegistry + UnifiedDatabaseContract | [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md) | PostgreSQL / PSQL schema 统一注册口径 |
| 20 | AcceptanceStandards + NaturalLanguageRubric | [acceptance-standards.md](./acceptance-standards.md) | 文档集自然语言验收标准 |
| 100 | PaperIntake + Index | [PaperIntake/index.md](./PaperIntake/index.md) | 论文入口准备总控 |
| 101 | PaperIntake + PaperRetrieval | [PaperIntake/PaperIntake-paper-retrieval.md](./PaperIntake/PaperIntake-paper-retrieval.md) | 检索候选论文并 canonical 化 |
| 102 | PaperIntake + ContentAcquisition | [PaperIntake/PaperIntake-content-acquisition.md](./PaperIntake/PaperIntake-content-acquisition.md) | 获取全文或保留 abstract_only |
| 150 | PluginPreprocess + Index | [PluginPreprocess/index.md](./PluginPreprocess/index.md) | 插件预处理总控 |
| 151 | PluginPreprocess + AssetNormalization | [PluginPreprocess/PluginPreprocess-asset-normalization.md](./PluginPreprocess/PluginPreprocess-asset-normalization.md) | 解析前资产标准化 |
| 200 | PaperParse + Index | [PaperParse/index.md](./PaperParse/index.md) | P2 解析总控 |
| 201 | PaperParse + MineruStructuredExtraction | [PaperParse/PaperParse-mineru-structured-extraction.md](./PaperParse/PaperParse-mineru-structured-extraction.md) | MinerU 结构化解析 |
| 300 | StructuredPreprocess + Index | [StructuredPreprocess/index.md](./StructuredPreprocess/index.md) | 结构化预处理总控 |
| 301 | StructuredPreprocess + PhysicalSplitting | [StructuredPreprocess/StructuredPreprocess-physical-splitting.md](./StructuredPreprocess/StructuredPreprocess-physical-splitting.md) | 多源融合骨架建立 |
| 302a | StructuredPreprocess + TextCleaning | [StructuredPreprocess/StructuredPreprocess-text-cleaning.md](./StructuredPreprocess/StructuredPreprocess-text-cleaning.md) | 文本清洗 |
| 302b | StructuredPreprocess + ImageUnderstanding | [StructuredPreprocess/StructuredPreprocess-image-understanding.md](./StructuredPreprocess/StructuredPreprocess-image-understanding.md) | 图像理解 |
| 302c | StructuredPreprocess + TableStructuring | [StructuredPreprocess/StructuredPreprocess-table-structuring.md](./StructuredPreprocess/StructuredPreprocess-table-structuring.md) | 表格结构化 |
| 303 | StructuredPreprocess + ChunkFusion | [StructuredPreprocess/StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess/StructuredPreprocess-chunk-fusion.md) | 统一分块融合 |
| 304 | StructuredPreprocess + CrossSourceValidation | [StructuredPreprocess/StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess/StructuredPreprocess-cross-source-validation.md) | 跨源校验 |
| 400 | FinalClaimExtract + Index | [FinalClaimExtract/index.md](./FinalClaimExtract/index.md) | 最终论点提取总控 |
| 400a | FinalClaimExtract + DocumentTyping | [FinalClaimExtract/FinalClaimExtract-document-typing.md](./FinalClaimExtract/FinalClaimExtract-document-typing.md) | 论文级文档类型判定 |
| 401a | FinalClaimExtract + WideRecall | [FinalClaimExtract/FinalClaimExtract-wide-recall.md](./FinalClaimExtract/FinalClaimExtract-wide-recall.md) | 宽口径召回 |
| 401b | FinalClaimExtract + EmbeddingClusterRecall | [FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md](./FinalClaimExtract/FinalClaimExtract-embedding-cluster-recall.md) | 向量聚类召回 |
| 402 | FinalClaimExtract + MergeRefinement | [FinalClaimExtract/FinalClaimExtract-merge-refinement.md](./FinalClaimExtract/FinalClaimExtract-merge-refinement.md) | 归并精炼 |
| 403 | FinalClaimExtract + ClaimNormalization | [FinalClaimExtract/FinalClaimExtract-claim-normalization.md](./FinalClaimExtract/FinalClaimExtract-claim-normalization.md) | 论点规范化 |
| 404 | FinalClaimExtract + ReviewApplication | [FinalClaimExtract/FinalClaimExtract-review-application.md](./FinalClaimExtract/FinalClaimExtract-review-application.md) | 审核放行 |
| 405 | FinalClaimExtract + SemanticDeduplication | [FinalClaimExtract/FinalClaimExtract-semantic-deduplication.md](./FinalClaimExtract/FinalClaimExtract-semantic-deduplication.md) | 语义去重 |
| 500 | ClaimRelationBuild + Index | [ClaimRelationBuild/index.md](./ClaimRelationBuild/index.md) | 论点关系建模总控 |
| 501 | ClaimRelationBuild + GraphConstruction | [ClaimRelationBuild/ClaimRelationBuild-graph-construction.md](./ClaimRelationBuild/ClaimRelationBuild-graph-construction.md) | 图构建 |
| 502 | ClaimRelationBuild + CrossPaperRelationJudgement | [ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md](./ClaimRelationBuild/ClaimRelationBuild-cross-paper-relation-judgement.md) | 跨论文关系精判 |
| 503 | ClaimRelationBuild + ConfidencePropagation | [ClaimRelationBuild/ClaimRelationBuild-confidence-propagation.md](./ClaimRelationBuild/ClaimRelationBuild-confidence-propagation.md) | 置信度传播 |
| 504 | ClaimRelationBuild + FeedbackOrchestration | [ClaimRelationBuild/ClaimRelationBuild-feedback-orchestration.md](./ClaimRelationBuild/ClaimRelationBuild-feedback-orchestration.md) | 反馈编排 |
| 600 | ReportAssemble + Index | [ReportAssemble/index.md](./ReportAssemble/index.md) | 报告聚合输出总控 |
| 601 | ReportAssemble + ClaimClusterBuilding | [ReportAssemble/ReportAssemble-claim-cluster-building.md](./ReportAssemble/ReportAssemble-claim-cluster-building.md) | 论点簇构建 |
| 602 | ReportAssemble + RepresentativeClaimWriting | [ReportAssemble/ReportAssemble-representative-claim-writing.md](./ReportAssemble/ReportAssemble-representative-claim-writing.md) | 代表表述写作 |
| 603 | ReportAssemble + ComparisonMatrixBuilding | [ReportAssemble/ReportAssemble-comparison-matrix-building.md](./ReportAssemble/ReportAssemble-comparison-matrix-building.md) | 对比矩阵构建 |
| 604 | ReportAssemble + ControversyReportWriting | [ReportAssemble/ReportAssemble-controversy-report-writing.md](./ReportAssemble/ReportAssemble-controversy-report-writing.md) | 争议报告写作 |
| 605 | ReportAssemble + FinalReportAssembly | [ReportAssemble/ReportAssemble-final-report-assembly.md](./ReportAssemble/ReportAssemble-final-report-assembly.md) | 最终报告拼装 |

## 全局数据流

```text
PaperIntake
  -> PluginPreprocess
  -> PaperParse
  -> StructuredPreprocess（先融合 parse 多源工件，再清洗并形成 `fused_chunks_chunk_fusion`）
  -> FinalClaimExtract
  -> ClaimRelationBuild
  -> ReportAssemble
FinalClaimExtract
  -> ReportAssemble（通过 `context_claims_reference_context / context_evidences_reference_context` 提供背景/引文保留层）
ClaimRelationBuild
  -> FinalClaimExtract（通过 `feedback_tasks_feedback_orchestration` 定向回流）
```

## 全局正式表分层

全局正式对象、对象生命周期与阶段归属统一收敛到 [object-lifecycle-table.md](./object-lifecycle-table.md)。本节不再重复维护独立对象清单，避免与各阶段 `outputs`、模块 `数据库写入` 和审计口径发生漂移。

- 正式对象命名以《对象周期表》为唯一口径。
- 共享字段主名、`active/current` 语义与失败/阻断记录约束以 [shared-semantics.md](./shared-semantics.md) 为唯一口径。
- 文档中凡声明为 `L1 / L2 / OCR` 的模块，只有模型成功执行时才能产出正式对象；失败只能记录为 `failed / blocked / provider_unavailable / cannot_judge / incomplete`，不得存在任何替代成功路径。
- 各阶段 `index.md` 只保留本阶段重点对象引用，不再重复展开生命周期表。
- 各模块 `数据库写入` 只保留写入范围、字段建议与幂等约束；对象归属与正式性统一回指《对象周期表》。
- PostgreSQL / PSQL schema 的正式表与字段定义统一以 [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md) 为准。
- 本节不再保留任何独立的对象枚举或表名列表。

## 补充文档

- [shared-semantics.md](./shared-semantics.md)
- [object-lifecycle-table.md](./object-lifecycle-table.md)
- [PSQL-Schema-Registry.md](./PSQL-Schema-Registry.md)
- [static-file-tree.md](./static-file-tree.md)
- [acceptance-standards.md](./acceptance-standards.md)

## authority 来源

- `../architecturePRD.md`
- `../20260328-quality_/architecturePRD-v3.md`
- `../20260328-quality_/StorgePRD-v2.md`
- `../20260328-quality_/20260328-quality-v4.md`
- `../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md`
- `../20260328-quality_/phase1_human_review_checklist_v1.md`
- `../LLM_rules.txt`
- `../OCR.txt`
- `../../old/Server/Medical/backtend/README.md`
- `../../old/Server/Medical/backtend/backend/application/services/retrieval_service.py`
- `../../old/Server/Medical/backtend/backend/application/services/content_service.py`
- `../../old/Server/Medical/backtend/backend/application/services/parsing_service.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/clients/mineru_client.py`
