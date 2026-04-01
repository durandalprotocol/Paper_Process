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
- 文件系统资产目录只承担大文件存储、结果缓存与调试副本职责。
- `runs/` 只保留为调试、核查、回放与排障入口，不承担正式业务中继。

### 文档引用规则
- 文档中只按“主语义 + 子语义”引用其他模块。
- 提到上游模块或下游模块时，必须附上跨目录 md 链接。
- 抽象执行位只保留在本文件的编排表里，不进入其他文档正文命名。

### Parse authority 原则
- `full.md`
- `content_list_v2.json`
- `layout.json`
- `*_model.json`
- `images/`

以上对象共同构成正式 parse authority，任何后续阶段都不得只消费 `full.md` 并忽略 structured artifacts。

## 全文档编排索引（按 order 排序）

| order | 主语义 + 子语义 | md 链接 | 作用 |
|---|---|---|---|
| 10 | StaticFileTree + FilesystemLayout | [static-file-tree.md](./static-file-tree.md) | 程序脚本静态文件树与拆分约束 |
| 20 | AcceptanceStandards + NaturalLanguageRubric | [acceptance-standards.md](./acceptance-standards.md) | 文档集自然语言验收标准 |
| 100 | PaperIntake + Index | [PaperIntake/index.md](./PaperIntake/index.md) | 论文入口准备总控 |
| 101 | PaperIntake + PaperRetrieval | [PaperIntake/PaperIntake-paper-retrieval.md](./PaperIntake/PaperIntake-paper-retrieval.md) | 检索候选论文并 canonical 化 |
| 102 | PaperIntake + ContentAcquisition | [PaperIntake/PaperIntake-content-acquisition.md](./PaperIntake/PaperIntake-content-acquisition.md) | 获取全文或保留 abstract_only |
| 150 | PluginPreprocess + Index | [PluginPreprocess/index.md](./PluginPreprocess/index.md) | 插件预处理总控 |
| 151 | PluginPreprocess + AssetNormalization | [PluginPreprocess/PluginPreprocess-asset-normalization.md](./PluginPreprocess/PluginPreprocess-asset-normalization.md) | 解析前资产标准化 |
| 200 | PaperParse + Index | [PaperParse/index.md](./PaperParse/index.md) | P2 解析总控 |
| 201 | PaperParse + MineruStructuredExtraction | [PaperParse/PaperParse-mineru-structured-extraction.md](./PaperParse/PaperParse-mineru-structured-extraction.md) | MinerU 结构化解析 |
| 300 | StructuredPreprocess + Index | [StructuredPreprocess/index.md](./StructuredPreprocess/index.md) | 结构化预处理总控 |
| 301 | StructuredPreprocess + PhysicalSplitting | [StructuredPreprocess/StructuredPreprocess-physical-splitting.md](./StructuredPreprocess/StructuredPreprocess-physical-splitting.md) | 物理切分 |
| 302a | StructuredPreprocess + TextCleaning | [StructuredPreprocess/StructuredPreprocess-text-cleaning.md](./StructuredPreprocess/StructuredPreprocess-text-cleaning.md) | 文本清洗 |
| 302b | StructuredPreprocess + ImageUnderstanding | [StructuredPreprocess/StructuredPreprocess-image-understanding.md](./StructuredPreprocess/StructuredPreprocess-image-understanding.md) | 图像理解 |
| 302c | StructuredPreprocess + TableStructuring | [StructuredPreprocess/StructuredPreprocess-table-structuring.md](./StructuredPreprocess/StructuredPreprocess-table-structuring.md) | 表格结构化 |
| 303 | StructuredPreprocess + ChunkFusion | [StructuredPreprocess/StructuredPreprocess-chunk-fusion.md](./StructuredPreprocess/StructuredPreprocess-chunk-fusion.md) | 统一分块融合 |
| 304 | StructuredPreprocess + CrossSourceValidation | [StructuredPreprocess/StructuredPreprocess-cross-source-validation.md](./StructuredPreprocess/StructuredPreprocess-cross-source-validation.md) | 跨源校验 |
| 400 | FinalClaimExtract + Index | [FinalClaimExtract/index.md](./FinalClaimExtract/index.md) | 最终论点提取总控 |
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
  -> StructuredPreprocess
  -> FinalClaimExtract
  -> ClaimRelationBuild
  -> ReportAssemble
```

## 全局正式表分层

### 入口与内容层
- `papers`
- `run_paper_links`
- `paper_contents`
- `paper_parses`
- `plugin_prepared_assets`

### 结构化预处理层
- `text_blocks`
- `raw_tables`
- `raw_images`
- `block_index`
- `clean_texts`
- `clean_tables`
- `clean_images`
- `fused_chunks`
- `cross_source_flags`

### 论点与证据层
- `raw_claims`
- `claim_statistics`
- `entities`
- `claim_vectors`
- `intra_clusters`
- `cross_clusters`
- `cluster_recalls`
- `coverage_gaps`
- `merged_claims`
- `merged_claim_sources`
- `normalized_claims`
- `review_results`
- `review_notes`
- `final_claims`
- `final_evidences`
- `dedup_candidates`
- `dedup_groups`
- `dedup_removals`

### 图与报告层
- `graph_nodes`
- `graph_edges`
- `cross_paper_relations`
- `confidence_scores`
- `claim_clusters`
- `comparison_matrix`
- `controversy_reports`
- `final_reports`

## 补充文档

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
