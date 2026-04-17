---
id: psql_schema_registry
label: PSQL Schema Registry
order: 16
parent_id: architecture_root
stage_type: control
main_semantic: PSQLSchemaRegistry
sub_semantic: UnifiedDatabaseContract
outputs:
  - unified_psql_schema_registry
---

# PSQL Schema Registry

本文档是项目内 PostgreSQL / PSQL schema 的唯一正式口径，用于统一维护正式落库表、关键字段、类型、约束、JSONB 承载、审计字段与主要上下游用途。各对象的生命周期、正式/中间属性与阶段归属统一以《对象周期表》为准；共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [shared-semantics.md](./shared-semantics.md) 为准。

约束说明：
- 各阶段 `index.md`、各模块 `数据库写入 / 数据库细化` 章节只保留写入范围、状态回写、幂等与恢复语义。
- 若模块文档中的表名、字段名、是否正式落库、是否“建议新增”与本文冲突，以本文为准。
- 本文是文档层的 schema 注册表，不等同于完整 SQL DDL；字段子表优先覆盖关键正式表，其他辅助表在阶段总表中统一收敛。
- 辅助索引表、向量表、统计表、成员映射表允许不带阶段后缀，但必须在表级总表的说明列中标注其所附属的主表。
- 共享业务字段必须优先复用 [shared-semantics.md](./shared-semantics.md) 中的正式主名，不得在不同阶段重复引入同义字段名。
- 本文只做**注册**：登记表、字段、类型、键和主要上下游用途；不在此定义 review gate、final gate、对象消费边界等业务规则。
- 业务约束优先查阅 [shared-semantics.md](./shared-semantics.md)、[object-lifecycle-table.md](./object-lifecycle-table.md) 与对应模块文档。

## PaperIntake

### 表级总表

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `papers_paper_retrieval` | `paper_id, pmid, pmcid, doi, title, abstract, journal, publication_date, canonical_key, dedup_hash, metadata_status, created_at, updated_at` | `UUID, TEXT, TIMESTAMPTZ` | `PK paper_id; UNIQUE canonical_key; pmid/pmcid/doi 可空` | 论文主记录 | `PaperIntake` | 上游 PubMed；下游 `run_paper_links_paper_retrieval` / `paper_contents_content_acquisition` |
| `run_paper_links_paper_retrieval` | `id, run_id, paper_id, source, source_id, retrieval_rank, selection_status, source_basis, content_status, parse_status, extraction_status, score_snapshot, asset_reuse_status, created_at, updated_at` | `UUID, TEXT, INT, JSONB, TIMESTAMPTZ` | `PK id; UNIQUE(run_id, paper_id); FK run_id/paper_id` | run 级候选关联与状态跟踪 | `PaperIntake` | 上游 retrieval；下游 content / parse 状态回写 |
| `paper_contents_content_acquisition` | `id, paper_id, source_basis, abstract_text, oa_url, pdf_object_key, xml_object_key, fetch_status, provider, provider_payload_ref, created_at, updated_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK id; UNIQUE paper_id; FK paper_id` | 解析前内容资产状态 | `PaperIntake` | 上游 OA/PMC provider；下游 `PluginPreprocess` / `PaperParse` |

### 关键表字段：`papers_paper_retrieval`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `paper_id` | `UUID` | `PK` | 论文稳定主键 |
| `pmid / pmcid / doi` | `TEXT` | `NULLABLE` | 外部来源标识 |
| `title` | `TEXT` | `NOT NULL` | 论文标题 |
| `abstract` | `TEXT` | `NULLABLE` | 摘要文本 |
| `canonical_key` | `TEXT` | `NOT NULL, UNIQUE` | 去重主键 |
| `dedup_hash` | `TEXT` | `NULLABLE` | 辅助去重签名 |
| `metadata_status` | `TEXT` | `NOT NULL` | 元数据完备度状态 |
| `created_at / updated_at` | `TIMESTAMPTZ` | `audit` | 审计字段 |

### 关键表字段：`paper_contents_content_acquisition`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `UUID` | `PK` | 记录主键 |
| `paper_id` | `UUID` | `FK -> papers_paper_retrieval, UNIQUE` | 对应论文 |
| `source_basis` | `TEXT` | `CHECK full_text/abstract_only` | 正式内容来源路径 |
| `abstract_text` | `TEXT` | `NULLABLE` | 摘要文本 |
| `pdf_object_key / xml_object_key` | `TEXT` | `NULLABLE` | 资产存储定位 |
| `fetch_status` | `TEXT` | `NOT NULL` | 内容抓取状态 |
| `provider` | `TEXT` | `NULLABLE` | provider 名称 |
| `provider_payload_ref` | `JSONB` | `NULLABLE` | provider 原始响应索引 |
| `created_at / updated_at` | `TIMESTAMPTZ` | `audit` | 审计字段 |

## PluginPreprocess

### 表级总表

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `plugin_prepared_assets_asset_normalization` | `id, run_id, paper_id, normalized_pdf_path, normalized_asset_root, pdf_ready, parse_reuse_candidate, reuse_decision, preprocess_flags, issue_flags, input_manifest, created_at, updated_at` | `UUID, TEXT, BOOLEAN, JSONB, TIMESTAMPTZ` | `PK id; UNIQUE(run_id, paper_id); FK run_id/paper_id` | 解析前稳定资产对象 | `PluginPreprocess` | 上游 content 资产；下游 parse 执行 |
| `plugin_preprocess_jobs_asset_normalization` | `preprocess_job_id, run_id, paper_id, inspection_status, reuse_decision, issue_flags, notes, completed_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK preprocess_job_id; UNIQUE(run_id, paper_id); FK run_id/paper_id` | 预处理检查与决策日志 | `PluginPreprocess` | 下游编排器 / 审计 |
| `parse_input_manifests_asset_normalization` | `input_manifest_id, run_id, paper_id, normalized_pdf_path, normalized_asset_root, parse_reuse_candidate, manifest_payload, created_at, updated_at` | `UUID, TEXT, BOOLEAN, JSONB, TIMESTAMPTZ` | `PK input_manifest_id; UNIQUE(run_id, paper_id); FK run_id/paper_id` | MinerU 输入 manifest | `PluginPreprocess` | 下游 `PaperParse` |

### 关键表字段：`parse_input_manifests_asset_normalization`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `input_manifest_id` | `UUID` | `PK` | manifest 主键 |
| `run_id / paper_id` | `UUID` | `FK` | 所属运行与论文 |
| `normalized_pdf_path` | `TEXT` | `NULLABLE` | 归一化 PDF 路径 |
| `normalized_asset_root` | `TEXT` | `NULLABLE` | 归一化资产根目录 |
| `parse_reuse_candidate` | `BOOLEAN` | `NOT NULL` | 是否允许复用历史 parse |
| `manifest_payload` | `JSONB` | `NOT NULL` | parser 输入详情 |
| `created_at / updated_at` | `TIMESTAMPTZ` | `audit` | 审计字段 |

## PaperParse

### 表级总表

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `paper_parses_mineru_structured_extraction` | `id, paper_id, parse_provider, parse_task_id, parse_batch_id, parse_markdown_ready, parse_structured_ready, workspace_ref, created_at, updated_at` | `UUID, TEXT, BOOLEAN, TIMESTAMPTZ` | `PK id; UNIQUE paper_id; FK paper_id` | parse 元信息与 bundle 索引 | `PaperParse` | 上游 parse 执行；下游 `StructuredPreprocess` |
| `parse_bundles_mineru_structured_extraction` | `paper_id, parse_provider, parse_task_id, parse_batch_id, parse_markdown_ready, parse_structured_ready, result_zip_path, workspace_path, files, structured_files, image_count, table_object_count, block_object_count` | `UUID, TEXT, BOOLEAN, TEXT[], JSONB, INT` | `UNIQUE paper_id; FK paper_id` | MinerU 多源 parse 大对象资产索引与文件清单 | `PaperParse` | 下游 `PhysicalSplitting` / 审计 |

### 关键表字段：`parse_bundles_mineru_structured_extraction`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `paper_id` | `UUID` | `FK -> papers_paper_retrieval, UNIQUE` | 对应论文 |
| `parse_provider` | `TEXT` | `NOT NULL` | 解析 provider |
| `parse_task_id / parse_batch_id` | `TEXT` | `NULLABLE` | 任务标识 |
| `parse_markdown_ready / parse_structured_ready` | `BOOLEAN` | `NOT NULL` | 产物可用状态 |
| `result_zip_path / workspace_path` | `TEXT` | `NULLABLE` | 产物路径定位 |
| `files` | `TEXT[]` | `NOT NULL` | bundle 文件清单 |
| `structured_files` | `JSONB` | `NULLABLE` | 结构化文件索引；建议显式区分 `markdown / content_list_v2 / flat_content_lists / layout / model_jsons / images_dir` |
| `image_count / table_object_count / block_object_count` | `INT` | `NULLABLE` | 结构化对象统计 |

## StructuredPreprocess

### 表级总表

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `canonical_text_nodes_physical_splitting` | `canonical_text_node_id, run_id, paper_id, page_index, node_order, node_type, raw_text, bbox_norm, line_spans, source_refs, linked_table_bundle_ids, linked_image_bundle_ids, created_at` | `UUID, TEXT, INT, JSONB, TIMESTAMPTZ` | `PK canonical_text_node_id; UNIQUE(run_id, paper_id, page_index, node_order, node_type); FK run_id/paper_id` | parse 多源融合后的文本骨架 | `StructuredPreprocess` | 下游 text cleaning |
| `canonical_table_bundles_physical_splitting` | `canonical_table_bundle_id, run_id, paper_id, page_index, table_order, raw_html, caption_text, footnote_text, image_path, bbox_norm, source_refs, linkage_status, created_at` | `UUID, TEXT, INT, JSONB, TIMESTAMPTZ` | `PK canonical_table_bundle_id; UNIQUE(run_id, paper_id, page_index, table_order); FK run_id/paper_id` | parse 多源融合后的表格 bundle | `StructuredPreprocess` | 下游 table structuring |
| `canonical_image_bundles_physical_splitting` | `canonical_image_bundle_id, run_id, paper_id, page_index, image_order, image_path, caption_text, footnote_text, bbox_norm, nearby_text_refs, source_refs, linkage_status, created_at` | `UUID, TEXT, INT, JSONB, TIMESTAMPTZ` | `PK canonical_image_bundle_id; UNIQUE(run_id, paper_id, page_index, image_order); FK run_id/paper_id` | parse 多源融合后的图像 bundle | `StructuredPreprocess` | 下游 image understanding |
| `block_index_physical_splitting` | `id, run_id, paper_id, ref_type, ref_id, position, page_index, bbox_norm, source_refs` | `UUID, TEXT, INT, JSONB` | `PK id; UNIQUE(run_id, paper_id, ref_type, ref_id); FK run_id/paper_id` | canonical 对象顺序与 lineage 索引 | `StructuredPreprocess` | 下游 chunk fusion |
| `clean_texts_text_cleaning` | `clean_text_id, run_id, paper_id, canonical_text_node_id, cleaned_text, section_type, analytical_value, content_nature, table_slots, figure_slots, created_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK clean_text_id; UNIQUE(run_id, canonical_text_node_id); FK canonical_text_node_id` | 文本清洗结果 | `StructuredPreprocess` | 下游 chunk / recall / cross-source |
| `clean_tables_table_structuring` | `clean_table_id, run_id, paper_id, canonical_table_bundle_id, table_type, caption, summary, structured_data, key_datapoints, text_rendering, created_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK clean_table_id; UNIQUE(run_id, canonical_table_bundle_id); FK canonical_table_bundle_id` | 表格结构化结果 | `StructuredPreprocess` | 下游 chunk / recall / validation |
| `table_vectors` | `id, run_id, clean_table_id, embedding` | `UUID, VECTOR` | `PK id; UNIQUE(run_id, clean_table_id); FK clean_table_id` | 表格向量层，附属于 `clean_tables_table_structuring` | `StructuredPreprocess` | 下游向量召回 |
| `clean_images_image_understanding` | `clean_image_id, run_id, paper_id, canonical_image_bundle_id, figure_type, has_data, description, structured_data, key_datapoints, text_rendering, extraction_confidence, created_at` | `UUID, TEXT, BOOLEAN, JSONB, REAL, TIMESTAMPTZ` | `PK clean_image_id; UNIQUE(run_id, canonical_image_bundle_id); FK canonical_image_bundle_id` | 图像理解结果 | `StructuredPreprocess` | 下游 chunk / recall / validation |
| `image_vectors` | `id, run_id, clean_image_id, embedding` | `UUID, VECTOR` | `PK id; UNIQUE(run_id, clean_image_id); FK clean_image_id` | 图像向量层，附属于 `clean_images_image_understanding` | `StructuredPreprocess` | 下游向量召回 |
| `fused_chunks_chunk_fusion` | `chunk_id, run_id, paper_id, chunk_order, chunk_type, chunk_text, section_type, priority, has_stats, source_text_node_ids, source_table_bundle_ids, source_image_bundle_ids, provenance_refs, created_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK chunk_id; UNIQUE(run_id, paper_id, chunk_order); FK run_id/paper_id` | 统一 chunk 主输入层 | `StructuredPreprocess` | 下游 `FinalClaimExtract` |
| `chunk_vectors` | `id, run_id, chunk_id, embedding` | `UUID, VECTOR` | `PK id; UNIQUE(run_id, chunk_id); FK chunk_id` | chunk 向量层，附属于 `fused_chunks_chunk_fusion` | `StructuredPreprocess` | 下游 recall / clustering |
| `cross_source_flags_cross_source_validation` | `flag_id, run_id, paper_id, chunk_ref, text_node_refs, table_bundle_refs, image_bundle_refs, data_point, text_value, table_value, figure_value, status, note, created_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK flag_id; 建议 UNIQUE(run_id, chunk_ref, data_point, status)` | 跨源冲突与风险标记 | `StructuredPreprocess` | 下游 review / feedback / audit |

### 关键表字段：`fused_chunks_chunk_fusion`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `chunk_id` | `UUID` | `PK` | chunk 主键 |
| `run_id / paper_id` | `UUID` | `FK` | 所属运行与论文 |
| `chunk_order / chunk_type` | `INT / TEXT` | `NOT NULL` | chunk 顺序与类型 |
| `chunk_text` | `TEXT` | `NOT NULL` | 统一主消费文本 |
| `section_type / priority / has_stats` | `ENUM/TEXT / INT / BOOLEAN` | `NOT NULL` | 结构化分类与优先级 |
| `source_text_node_ids / source_table_bundle_ids / source_image_bundle_ids` | `UUID[]` | `NULLABLE` | canonical 文本 / 表格 / 图像来源 |
| `provenance_refs` | `JSONB` | `NOT NULL` | 回链所需 provenance |
| `created_at` | `TIMESTAMPTZ` | `audit` | 审计字段 |

### 关键表字段：`cross_source_flags_cross_source_validation`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `flag_id` | `UUID` | `PK` | 风险标记主键 |
| `run_id / paper_id` | `UUID` | `FK` | 所属运行与论文 |
| `chunk_ref` | `UUID` | `FK -> fused_chunks_chunk_fusion` | 关联 chunk |
| `text_node_refs / table_bundle_refs / image_bundle_refs` | `UUID[] / JSONB` | `NULLABLE` | 参与比对的 canonical 来源 |
| `data_point` | `TEXT` | `NOT NULL` | 被比较的数据点 |
| `text_value / table_value / figure_value` | `TEXT` | `NULLABLE` | 各来源值 |
| `status` | `cross_source_status` | `NOT NULL` | 冲突状态 |
| `note` | `TEXT` | `NULLABLE` | 解释说明 |
| `created_at` | `TIMESTAMPTZ` | `audit` | 审计字段 |

## FinalClaimExtract

### 表级总表

> 本节只登记 FinalClaimExtract 阶段有哪些表以及字段形状；review verdict、final release、context/final 分流等规则定义不在本节展开。

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `raw_claims_wide_recall` | `raw_claim_id, run_id, paper_id, chunk_id, claim_text, claim_type, direction, sig_flag, exact_quote, section_type, provider_tier, warning_signals, quality_flags, created_at` | `UUID, TEXT, BOOLEAN, JSONB, TIMESTAMPTZ` | `PK raw_claim_id; FK run_id/paper_id/chunk_id` | 宽口径 claim 候选 | `FinalClaimExtract` | 下游 embedding / merge / review |
| `evidence_candidates_wide_recall` | `evidence_id, run_id, paper_id, raw_claim_id, chunk_id, content, exact_quote, source_type, source_id, evidence_type, stance, stats, strength, provenance_refs, warning_signals, quality_flags` | `UUID, TEXT, REAL, JSONB` | `PK evidence_id; FK raw_claim_id/chunk_id` | evidence 候选 | `FinalClaimExtract` | 下游 merge / review |
| `entity_mentions_wide_recall` | `mention_id, run_id, paper_id, raw_claim_id, surface_form, canonical_name, entity_type, chunk_id, warning_signals, quality_flags` | `UUID, TEXT, JSONB` | `PK mention_id; FK raw_claim_id/chunk_id` | 实体 mention 候选 | `FinalClaimExtract` | 下游 normalization |
| `claim_statistics_wide_recall` | `stat_id, run_id, paper_id, metric, metric_value, note` | `UUID, TEXT, JSONB` | `PK stat_id` | 宽召回统计与观测 | `FinalClaimExtract` | 下游审计 / 调参 |
| `claim_vectors_embedding_cluster_recall` | `id, run_id, raw_claim_id, embedding, embedding_model, vector_version` | `UUID, VECTOR, TEXT` | `PK id; UNIQUE(run_id, raw_claim_id); FK raw_claim_id` | claim 向量层 | `FinalClaimExtract` | 下游 clustering / dedup |
| `intra_clusters_embedding_cluster_recall` | `intra_cluster_id, run_id, paper_id, cluster_index` | `UUID, INT` | `PK intra_cluster_id; UNIQUE(run_id, paper_id, cluster_index)` | 论文内聚类 | `FinalClaimExtract` | 下游 merge |
| `intra_cluster_members_embedding_cluster_recall` | `intra_cluster_id, raw_claim_id, similarity_to_centroid` | `UUID, REAL` | `UNIQUE(intra_cluster_id, raw_claim_id); FK intra_cluster_id/raw_claim_id` | 论文内聚类成员 | `FinalClaimExtract` | 下游 merge / audit |
| `cross_clusters_embedding_cluster_recall` | `cross_cluster_id, run_id, cluster_index, cluster_type` | `UUID, INT, TEXT` | `PK cross_cluster_id; UNIQUE(run_id, cluster_index)` | 跨论文聚类 | `FinalClaimExtract` | 下游 merge / relation candidate |
| `cross_cluster_members_embedding_cluster_recall` | `cross_cluster_id, raw_claim_id, similarity_to_centroid` | `UUID, REAL` | `UNIQUE(cross_cluster_id, raw_claim_id); FK cross_cluster_id/raw_claim_id` | 跨论文聚类成员 | `FinalClaimExtract` | 下游 merge / audit |
| `intra_arbitration_log_embedding_cluster_recall` | `log_id, run_id, cluster_id, raw_claim_id, decision, reason` | `UUID, TEXT` | `PK log_id` | 论文内聚类仲裁日志 | `FinalClaimExtract` | 审计 |
| `cross_arbitration_log_embedding_cluster_recall` | `log_id, run_id, cluster_id, raw_claim_id, decision, reason` | `UUID, TEXT` | `PK log_id` | 跨论文聚类仲裁日志 | `FinalClaimExtract` | 审计 |
| `coverage_gaps_embedding_cluster_recall` | `gap_id, run_id, paper_id, gap_type, target_area, evidence_hint, severity` | `UUID, TEXT` | `PK gap_id; FK paper_id` | coverage gap | `FinalClaimExtract` | 下游 review / feedback |
| `supplement_extractions_embedding_cluster_recall` | `supplement_id, run_id, gap_id, raw_claim_id, note` | `UUID, TEXT` | `PK supplement_id; FK gap_id/raw_claim_id` | gap 补提结果 | `FinalClaimExtract` | 下游 review |
| `cluster_recalls_embedding_cluster_recall` | `recall_id, run_id, cross_cluster_id, source_type, source_id, recall_type, score, content_snapshot` | `UUID, TEXT, REAL` | `PK recall_id; 建议 UNIQUE(run_id, cross_cluster_id, source_type, source_id, recall_type)` | 聚类召回结果 | `FinalClaimExtract` | 下游 merge / review |
| `paper_profiles_document_typing` | `paper_profile_id, run_id, paper_id, paper_genre, paper_primary_evidence_mode, allowed_final_claim_roles, background_claim_policy, typing_confidence, typing_notes` | `UUID, TEXT, JSONB, REAL` | `PK paper_profile_id; UNIQUE(run_id, paper_id); FK paper_id` | 论文级语义画像记录 | `FinalClaimExtract` | 下游 review / report |
| `merged_claims_merge_refinement` | `merged_claim_id, run_id, paper_id, source_raw_claim_ids, merged_claim_text, claim_type, direction, evidence_level, sig_flag, evidence_refs, merge_reason, warning_signals` | `UUID, TEXT, BOOLEAN, JSONB` | `PK merged_claim_id; FK paper_id` | claim 归并结果 | `FinalClaimExtract` | 下游 normalization / review |
| `merged_claim_sources_merge_refinement` | `merged_claim_id, source_type, source_id, source_role, note` | `UUID, TEXT` | `FK merged_claim_id` | merged claim 溯源链 | `FinalClaimExtract` | 下游审计 |
| `normalized_claims_claim_normalization` | `normalized_claim_id, run_id, merged_claim_id, claim_text, claim_type, direction, strength, sig_flag, evidence_level, study_design, exact_quote, drugs, outcomes, populations, source_papers, l1_raw_claim_ids, conflict_notes, validation_notes, warning_signals, split_from, split_siblings, normalization_uncertain` | `UUID, TEXT, TEXT[], BOOLEAN, JSONB` | `PK normalized_claim_id; FK merged_claim_id; 建议 UNIQUE(run_id, merged_claim_id)` | claim 规范化层 | `FinalClaimExtract` | 下游 review |
| `normalization_log_claim_normalization` | `normalized_claim_id, field, before_value, after_value, reason` | `UUID, TEXT` | `FK normalized_claim_id` | 规范化字段变更日志 | `FinalClaimExtract` | 审计 |
| `atomization_log_claim_normalization` | `parent_claim_id, child_claim_ids, split_reason` | `UUID, UUID[], TEXT` | `FK parent_claim_id` | 原子化拆分日志 | `FinalClaimExtract` | 审计 |
| `entity_registry_claim_normalization` | `registry_id, run_id, canonical_name, entity_type` | `UUID, TEXT` | `PK registry_id; UNIQUE(run_id, canonical_name, entity_type)` | 正式实体注册表 | `FinalClaimExtract` | 下游 graph / report |
| `entity_aliases_claim_normalization` | `registry_id, alias` | `UUID, TEXT` | `UNIQUE(registry_id, alias); FK registry_id` | 实体别名表 | `FinalClaimExtract` | 下游规范化 / 审计 |
| `entity_registry_claim_links_claim_normalization` | `registry_id, normalized_claim_id` | `UUID` | `UNIQUE(registry_id, normalized_claim_id); FK registry_id/normalized_claim_id` | 实体-claim 关联 | `FinalClaimExtract` | 下游 graph |
| `review_recalls_review_application` | `review_recall_id, run_id, normalized_claim_id, source_type, source_id, score, content_snapshot` | `UUID, TEXT, REAL` | `PK review_recall_id; FK normalized_claim_id` | review 输入召回 | `FinalClaimExtract` | 下游 review |
| `review_results_review_application` | `review_id, run_id, normalized_claim_id, verdict, transformation_actions, reject_reason, reviewer_model, needs_recall, release_status, quality_flags` | `UUID, TEXT, JSONB, BOOLEAN` | `PK review_id; UNIQUE(run_id, normalized_claim_id); FK normalized_claim_id` | review 判定与动作记录 | `FinalClaimExtract` | 下游 reviewed / release gate / audit |
| `review_quality_flags_review_application` | `review_id, category, code, detail` | `UUID, TEXT` | `FK review_id` | review 质量标记 | `FinalClaimExtract` | 审计 |
| `causal_language_flags_review_application` | `flag_id, review_id, code, detail` | `UUID, TEXT` | `PK flag_id; FK review_id` | 因果语气校验 | `FinalClaimExtract` | 审计 |
| `population_scope_flags_review_application` | `flag_id, review_id, code, detail` | `UUID, TEXT` | `PK flag_id; FK review_id` | 人群范围校验 | `FinalClaimExtract` | 审计 |
| `revision_deltas_review_application` | `delta_id, review_id, before_text, after_text, reason` | `UUID, TEXT` | `PK delta_id; FK review_id` | review 改写差异 | `FinalClaimExtract` | 审计 |
| `reviewed_claims_review_application` | `reviewed_claim_id, run_id, paper_id, normalized_claim_id, review_id, claim_text, claim_type, claim_role, source_scope, claim_family_id, granularity_level, direction, strength, sig_flag, evidence_level, study_design, exact_quote, drugs, outcomes, populations, source_papers, conflict_notes, merged_claim_id, raw_claim_ids, entity_refs, quality_flags` | `UUID, TEXT, TEXT[], JSONB` | `PK reviewed_claim_id; UNIQUE(run_id, normalized_claim_id); FK normalized_claim_id/review_id` | 审核后放行 claim；保留 final gate / dedup 所需分类与 lineage 字段 | `FinalClaimExtract` | 下游 dedup |
| `reviewed_evidences_review_application` | `reviewed_evidence_id, run_id, reviewed_claim_id, original_evidence_id, content, source_type, source_id, chunk_id, location, exact_quote, provenance_refs, stance, evidence_type, strength, paper_id, quality_flags, is_supplementary` | `UUID, TEXT, REAL, BOOLEAN, JSONB` | `PK reviewed_evidence_id; FK reviewed_claim_id/original_evidence_id` | 审核后放行 evidence | `FinalClaimExtract` | 下游 dedup |
| `review_notes_review_application` | `note_id, run_id, review_id, normalized_claim_id, note_type, note_text, evidence_refs, suggested_fix` | `UUID, TEXT, JSONB` | `PK note_id; FK review_id/normalized_claim_id` | review 摘要与问题记录 | `FinalClaimExtract` | 下游 feedback / audit |
| `final_release_checks_review_application` | `final_release_check_id, run_id, review_id, reviewed_claim_id, paper_genre, claim_role, source_scope, ready_for_final, triggered_signal_codes, blocking_signal_codes, checks` | `UUID, TEXT, JSONB, BOOLEAN` | `PK final_release_check_id; UNIQUE(run_id, reviewed_claim_id); FK review_id/reviewed_claim_id` | final release gate 轨迹记录 | `FinalClaimExtract` | 下游 dedup / audit |
| `context_claims_reference_context` | `context_claim_id, run_id, paper_id, claim_text, claim_type, claim_role, source_scope, claim_family_id, granularity_level, exact_quote, source_papers, linked_final_candidate_id, quality_flags` | `UUID, TEXT, TEXT[], JSONB` | `PK context_claim_id; FK paper_id` | 上下文 claim 正式保留表 | `FinalClaimExtract` | 下游 report / audit |
| `context_evidences_reference_context` | `context_evidence_id, run_id, context_claim_id, content, source_type, source_id, chunk_id, location, exact_quote, provenance_refs, stance, paper_id, quality_flags` | `UUID, TEXT, JSONB` | `PK context_evidence_id; FK context_claim_id` | 上下文 evidence 正式保留表 | `FinalClaimExtract` | 下游 report / audit |
| `dedup_candidates_semantic_deduplication` | `candidate_id, run_id, claim_a_id, claim_b_id, similarity, candidate_reason` | `UUID, REAL, TEXT` | `PK candidate_id; UNIQUE(run_id, claim_a_id, claim_b_id); CHECK claim_a_id < claim_b_id` | 去重候选对 | `FinalClaimExtract` | 下游 dedup decision |
| `dedup_actions_semantic_deduplication` | `dedup_action_id, run_id, candidate_id, action, kept_final_claim_id, removed_final_claim_id, warning_signal_snapshot, reasoning` | `UUID, TEXT, JSONB` | `PK dedup_action_id; FK candidate_id` | 去重动作日志 | `FinalClaimExtract` | 审计 / lineage |
| `dedup_groups_semantic_deduplication` | `group_id, run_id, group_index` | `UUID, INT` | `PK group_id; UNIQUE(run_id, group_index)` | 去重分组 | `FinalClaimExtract` | 下游 final 重建 |
| `dedup_group_members_semantic_deduplication` | `group_id, reviewed_claim_id` | `UUID` | `UNIQUE(group_id, reviewed_claim_id); FK group_id/reviewed_claim_id` | 去重组成员 | `FinalClaimExtract` | 审计 |
| `dedup_decisions_semantic_deduplication` | `group_id, claim_a_id, claim_b_id, relation, reason` | `UUID, TEXT` | `FK group_id` | 去重关系判定 | `FinalClaimExtract` | 审计 |
| `dedup_removals_semantic_deduplication` | `group_id, removed_claim_id, absorbed_by, removal_reason` | `UUID, TEXT` | `FK group_id` | 去重移除 lineage | `FinalClaimExtract` | 审计 / final 重建 |
| `final_claims_semantic_deduplication` | `final_claim_id, run_id, reviewed_claim_id, claim_text, claim_type, claim_role, source_scope, claim_family_id, granularity_level, direction, strength, sig_flag, evidence_level, study_design, paper_genre, exact_quote, drugs, outcomes, populations, source_papers, conflict_notes, dedup_group_id, absorbed_claim_ids, normalized_claim_id, merged_claim_id, raw_claim_ids, warning_signal_snapshot, quality_flags` | `UUID, TEXT, TEXT[], JSONB` | `PK final_claim_id; UNIQUE(run_id, reviewed_claim_id); FK reviewed_claim_id/dedup_group_id` | authoritative `final_claims_semantic_deduplication` 表 | `FinalClaimExtract` | 下游 graph / report |
| `final_evidences_semantic_deduplication` | `final_evidence_id, run_id, final_claim_id, original_evidence_id, content, source_type, source_id, chunk_id, location, exact_quote, provenance_refs, stance, strength, paper_id, quality_flags` | `UUID, TEXT, REAL, JSONB` | `PK final_evidence_id; 建议 UNIQUE(run_id, final_claim_id, original_evidence_id); FK final_claim_id` | 唯一正式 `final_evidences_semantic_deduplication` 层 | `FinalClaimExtract` | 下游 graph / report |
| `final_statistics` | `stat_id, run_id, metric, metric_value, note` | `UUID, TEXT, JSONB` | `PK stat_id` | final 去重统计，附属于 `final_claims_semantic_deduplication` | `FinalClaimExtract` | 审计 |

### 关键表字段：`normalized_claims_claim_normalization`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `normalized_claim_id` | `UUID` | `PK` | 规范化 claim 主键 |
| `run_id / merged_claim_id` | `UUID` | `FK; 建议 UNIQUE(run_id, merged_claim_id)` | 运行与上游 merged claim |
| `claim_text` | `TEXT` | `NOT NULL` | 规范化 claim 文本 |
| `claim_type / direction / strength / sig_flag / evidence_level / study_design` | `ENUM/TEXT` | `NOT NULL/受控枚举` | 结构化判断字段 |
| `drugs / outcomes / populations / source_papers / l1_raw_claim_ids / split_siblings` | `TEXT[] / UUID[]` | `NULLABLE` | 列表型结构字段 |
| `exact_quote / conflict_notes / validation_notes` | `TEXT / TEXT[]` | `NULLABLE` | 证据与校验说明 |
| `warning_signals` | `JSONB` | `NULLABLE` | 从 `raw_claims_wide_recall / merged_claims_merge_refinement` 继承并继续传递的结构化风险信号 |
| `split_from` | `UUID` | `FK -> normalized_claims_claim_normalization` | 原子化来源 |
| `normalization_uncertain` | `BOOLEAN` | `NOT NULL` | 是否存在不确定归一化 |

### 关键表字段：`review_results_review_application`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `review_id` | `UUID` | `PK` | review 主键 |
| `run_id / normalized_claim_id` | `UUID` | `FK; UNIQUE(run_id, normalized_claim_id)` | 运行与 claim |
| `verdict` | `review_verdict` | `NOT NULL` | review 结论 |
| `transformation_actions` | `JSONB` | `NULLABLE` | review 动作记录 |
| `reject_reason` | `TEXT` | `NULLABLE` | 拒绝原因 |
| `reviewer_model` | `TEXT` | `NULLABLE` | 审核模型 |
| `needs_recall` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | 是否需要额外召回补证据 |
| `release_status` | `TEXT` | `NULLABLE` | review 后分流摘要字段，不替代正式 final gate |
| `quality_flags` | `JSONB` | `NULLABLE` | 审核风险标记 |

### 关键表字段：`paper_profiles_document_typing`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `paper_profile_id` | `UUID` | `PK` | `paper_profiles_document_typing` 主键 |
| `run_id / paper_id` | `UUID` | `FK; UNIQUE(run_id, paper_id)` | 所属运行与论文 |
| `paper_genre` | `TEXT` | `NOT NULL` | 论文级语义类型 |
| `paper_primary_evidence_mode` | `TEXT` | `NOT NULL` | 论文主要证据模式 |
| `allowed_final_claim_roles` | `JSONB` | `NULLABLE` | 允许进入 final 流的角色集合 |
| `background_claim_policy` | `TEXT` | `NULLABLE` | 背景 claim 处理策略 |
| `typing_confidence / typing_notes` | `REAL / JSONB` | `NULLABLE` | typing 置信与备注 |

### 关键表字段：`final_release_checks_review_application`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `final_release_check_id` | `UUID` | `PK` | final release check 主键 |
| `run_id / review_id / reviewed_claim_id` | `UUID` | `FK; UNIQUE(run_id, reviewed_claim_id)` | 运行与上游 review / `reviewed_claims_review_application` |
| `paper_genre / claim_role / source_scope` | `TEXT` | `NULLABLE` | 进入 gate 的关键语义字段快照 |
| `ready_for_final` | `BOOLEAN` | `NOT NULL` | 是否通过 final release gate |
| `triggered_signal_codes` | `JSONB` | `NOT NULL` | 本条审批时命中的全部上游 `warning_signals.signal_code` |
| `blocking_signal_codes` | `JSONB` | `NOT NULL` | 被审批层实际作为阻断依据使用的 signal code 子集 |
| `checks` | `JSONB` | `NOT NULL` | 各 gate 判定明细；每项至少包含 `name / category / blocking / passed / detail`；允许扩展，但当前基线枚举与语义必须同步维护 |

`checks` 的当前基线枚举如下；后续允许新增，但不得静默改写既有 `name` 的语义：

| check name | category | 默认 blocking | 说明 |
|---|---|---|---|
| `l2_review_completed` | `review_status` | `true` | L2 review 已形成可消费裁决 |
| `has_evidence` | `evidence` | `true` | 已绑定正式 evidence |
| `provenance_available` | `evidence` | `true` | provenance 回链可用 |
| `exact_quote_available` | `evidence` | `true` | exact quote / 等价精确引句可用 |
| `source_scope_current_paper` | `ownership` | `true` | source scope 属于 current paper |
| `ownership_current_paper` | `ownership` | `true` | ownership 复核通过 |
| `claim_role_allowed` | `semantic_role` | `true` | 落在 paper profile 允许的 final role 集合 |
| `paper_primary_evidence_mode_ready_for_final` | `evidence_mode` | `true` | 论文证据模式允许 final 放行 |
| `claim_evidence_level_not_abstract_only` | `evidence_mode` | `true` | claim evidence level 未落入 abstract-only 阻断态 |
| `claim_role_is_final_semantic_role` | `semantic_role` | `true` | claim role 属于 final 语义角色层 |
| `topic_relevance_ready` | `relevance` | `true` | 未命中 topic drift / irrelevant 阻断 |
| `final_scope_not_contextual` | `ownership` | `true` | final scope 未被判定为 context-only |
| `needs_recall_false` | `recall` | `true` | 不需要额外 recall 才能安全放行 |
| `claim_atomic` | `atomicity` | `true` | claim 满足原子性 / publishability |
| `split_lineage_present_when_needed` | `lineage` | `true` | split / atomization 时 lineage 完整 |
| `cluster_recalls_consumed` | `audit_trace` | `false` | 已消费 cluster recall 辅助输入 |
| `coverage_gaps_consumed` | `audit_trace` | `false` | 已消费 coverage gap 辅助输入 |
| `cross_source_flags_consumed` | `audit_trace` | `false` | 已消费 cross-source flags |
| `fused_chunks_consumed` | `audit_trace` | `false` | 已消费 fused chunks 主输入 |
| `clean_tables_or_images_available` | `audit_trace` | `false` | 需要时已具备 table / image 旁路能力 |

补充约束：

- `ready_for_final=true` 时，所有 `blocking=true` 的 checks 都必须 `passed=true`。
- `triggered_signal_codes` 必须是上游真实 `signal_code` 的保留集合，不得凭空生成未在上游出现的 code。
- `blocking_signal_codes` 必须是 `triggered_signal_codes` 的真子集或等集，用于表达“哪些真实 signals 在审批层被正式采纳为阻断依据”。
- `detail` 是解释字段，不具备独立裁决效力；若 detail 明确说明对象不满足 final 准入，则对应 blocking check 不得仍为 `passed=true`。
- 若后续新增新的 blocking check，必须同步更新本 registry 与 `FinalClaimExtract-review-application.md` 的 gate 契约说明。

### 关键表字段：`final_claims_semantic_deduplication`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `final_claim_id` | `UUID` | `PK` | `final_claims_semantic_deduplication` 主键 |
| `run_id / reviewed_claim_id` | `UUID` | `FK; UNIQUE(run_id, reviewed_claim_id)` | 运行与 review 来源 |
| `claim_text` | `TEXT` | `NOT NULL` | 最终保留的 claim 文本 |
| `claim_type / claim_role / source_scope / paper_genre` | `ENUM/TEXT` | `受控枚举/文本` | 最终 claim 分类字段 |
| `claim_family_id / granularity_level` | `TEXT` | `NULLABLE` | family 与粒度字段 |
| `direction / strength / sig_flag / evidence_level / study_design` | `ENUM/TEXT` | `受控枚举` | 正式结构字段 |
| `drugs / outcomes / populations / source_papers / absorbed_claim_ids / raw_claim_ids` | `TEXT[] / UUID[]` | `NULLABLE` | 聚合与 lineage 数组 |
| `dedup_group_id / normalized_claim_id / merged_claim_id` | `UUID` | `FK` | 去重与上游 lineage |
| `exact_quote / conflict_notes` | `TEXT / TEXT[]` | `NULLABLE` | 证据与冲突说明 |
| `warning_signal_snapshot` | `JSONB` | `NULLABLE` | 从审批层继承的 warning 快照，供 dedup lineage 与审计回看 |
| `quality_flags` | `JSONB` | `NULLABLE` | 正式 claim 风险标记 |

## ClaimRelationBuild

### 表级总表

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `graph_nodes_graph_construction` | `node_id, run_id, node_type, ref_id, label, properties` | `UUID, TEXT, JSONB` | `PK node_id; UNIQUE(run_id, node_type, ref_id)` | 图节点表 | `ClaimRelationBuild` | 上游 `final_claims_semantic_deduplication / final_evidences_semantic_deduplication / entity_registry_claim_normalization`；下游 relation/confidence |
| `graph_edges_graph_construction` | `edge_id, run_id, source_id, target_id, edge_type, weight, properties` | `UUID, TEXT, REAL, JSONB` | `PK edge_id; 建议 UNIQUE(run_id, source_id, target_id, edge_type); FK source_id/target_id` | 图边表 | `ClaimRelationBuild` | 下游 relation/confidence |
| `cross_paper_relations_cross_paper_relation_judgement` | `relation_id, run_id, claim_a_id, claim_b_id, relation, contradiction_type, explanation, dimension_comparison, model_role` | `UUID, TEXT, JSONB` | `PK relation_id; CHECK claim_a_id < claim_b_id; FK claim_a_id/claim_b_id` | 跨论文关系表 | `ClaimRelationBuild` | 下游 report / controversy |
| `confidence_scores_confidence_propagation` | `id, run_id, final_claim_id, local_score, global_confidence, confidence_stable, strength_weight, evidence_level_coeff, sig_flag_coeff, quality_penalty, supporting, contradicting, cross_agree, cross_contradict, score_explanation` | `UUID, REAL, BOOLEAN, INT, TEXT` | `PK id; UNIQUE(run_id, final_claim_id); FK final_claim_id` | 可解释 confidence 表 | `ClaimRelationBuild` | 下游 report |
| `robustness_checks` | `id, run_id, iteration, perturbation_pct, kendall_tau, is_stable, rank_changes` | `UUID, INT, REAL, BOOLEAN, JSONB` | `PK id; 建议 UNIQUE(run_id, iteration, perturbation_pct)` | confidence 稳健性校验，附属于 `confidence_scores_confidence_propagation` | `ClaimRelationBuild` | 审计 |
| `feedback_tasks_feedback_orchestration` | `feedback_task_id, run_id, target_phase, target_module, target_paper_ids, target_claim_ids, trigger_type, trigger_evidence, suggested_scope, priority, status` | `UUID, TEXT, JSONB, INT` | `PK feedback_task_id; 建议 UNIQUE(run_id, trigger_type, stable_target_signature)` | 回流任务表 | `ClaimRelationBuild` | 下游编排器 / audit / re-execute |

### 关键表字段：`cross_paper_relations_cross_paper_relation_judgement`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `relation_id` | `UUID` | `PK` | 关系主键 |
| `run_id` | `UUID` | `FK -> runs` | 所属运行 |
| `claim_a_id / claim_b_id` | `UUID` | `FK -> final_claims_semantic_deduplication; CHECK claim_a_id < claim_b_id` | 被比较 claim 对 |
| `relation` | `cross_paper_relation` | `NOT NULL` | 关系标签 |
| `contradiction_type` | `contradiction_type` | `NULLABLE` | 矛盾类型 |
| `explanation` | `TEXT` | `NULLABLE` | 判定解释 |
| `dimension_comparison` | `JSONB` | `NULLABLE` | 维度比较结构化结果 |
| `model_role` | `TEXT` | `NULLABLE` | 判定模型角色 |

### 关键表字段：`confidence_scores_confidence_propagation`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `id` | `UUID` | `PK` | confidence 记录主键 |
| `run_id / final_claim_id` | `UUID` | `FK; UNIQUE(run_id, final_claim_id)` | 运行与 claim |
| `local_score / global_confidence` | `REAL` | `NOT NULL` | 局部与全局分数 |
| `confidence_stable` | `BOOLEAN` | `NOT NULL` | 是否稳定 |
| `strength_weight / evidence_level_coeff / sig_flag_coeff / quality_penalty` | `REAL` | `NULLABLE` | 权重与惩罚 |
| `supporting / contradicting / cross_agree / cross_contradict` | `INT` | `NULLABLE` | 支持/矛盾计数 |
| `score_explanation` | `TEXT` | `NULLABLE` | 可解释说明 |

## ReportAssemble

### 表级总表

| 表名 | 字段 | 类型 | 约束 | 说明 | 所属阶段 | 上游来源 / 下游用途 |
|---|---|---|---|---|---|---|
| `claim_clusters_claim_cluster_building` | `cluster_id, run_id, cluster_type, aggregate_confidence, claim_count, paper_count, quality_flags` | `UUID, TEXT, REAL, INT, JSONB` | `PK cluster_id; 建议 UNIQUE(run_id, cluster_id)` | 主题簇骨架表；成员映射统一下沉到 `cluster_members` | `ReportAssemble` | 下游 representative / matrix / report |
| `cluster_members` | `cluster_id, final_claim_id, membership_role, score` | `UUID, TEXT, REAL` | `FK cluster_id/final_claim_id` | 簇成员映射，附属于 `claim_clusters_claim_cluster_building` | `ReportAssemble` | 审计 / UI |
| `cluster_details_representative_claim_writing` | `cluster_id, run_id, representative_claim, summary_type, direction, aggregate_confidence, supporting_papers, contradicting_papers, representative_evidence_refs, key_entities, quality_flags` | `UUID, TEXT, JSONB, REAL` | `建议 UNIQUE(run_id, cluster_id)` | cluster 可读详情层 | `ReportAssemble` | 下游 matrix / controversy / final report |
| `cluster_paper_details_representative_claim_writing` | `id, run_id, cluster_id, paper_id, claim_text, exact_quote, study_design, evidence_level, final_claim_id` | `UUID, TEXT` | `PK id; UNIQUE(cluster_id, paper_id); FK cluster_id/final_claim_id` | cluster 的 paper-level 明细 | `ReportAssemble` | 审计 / report |
| `comparison_matrix_comparison_matrix_building` | `row_id, run_id, cluster_id, paper_id, local_confidence, stance, quality_flags` | `UUID, TEXT, REAL, JSONB` | `PK row_id; 建议 UNIQUE(run_id, cluster_id, paper_id)` | comparison matrix | `ReportAssemble` | 下游 final report / UI |
| `controversy_reports_controversy_report_writing` | `controversy_id, run_id, cluster_id, side_a_summary, side_b_summary, current_resolution, quality_flags` | `UUID, TEXT, JSONB` | `PK controversy_id; 建议 UNIQUE(run_id, cluster_id)` | 争议专题表 | `ReportAssemble` | 下游 final report / UI |
| `report_sections_final_report_assembly` | `section_id, report_id, section_type, section_order, title, body, refs` | `UUID, TEXT, INT, JSONB` | `PK section_id; FK report_id` | 报告装配子对象 | `ReportAssemble` | 下游 final report |
| `final_reports_final_report_assembly` | `report_id, run_id, executive_summary, full_report, output_path, matrix_ref, report_status, failure_reason, created_at, updated_at` | `UUID, TEXT, JSONB, TIMESTAMPTZ` | `PK report_id; 建议 UNIQUE(run_id)` | 正式最终报告表 | `ReportAssemble` | 人类审阅 / UI / 导出 |

### 关键表字段：`claim_clusters_claim_cluster_building`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `cluster_id` | `UUID` | `PK` | 簇主键 |
| `run_id` | `UUID` | `FK -> runs` | 所属运行 |
| `cluster_type` | `TEXT/ENUM` | `NOT NULL` | 簇类型 |
| `aggregate_confidence` | `REAL` | `NULLABLE` | 聚合置信度 |
| `claim_count / paper_count` | `INT` | `NOT NULL` | 规模统计 |
| `quality_flags` | `JSONB` | `NULLABLE` | 质量标记 |

### 关键表字段：`final_reports_final_report_assembly`

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| `report_id` | `UUID` | `PK` | 最终报告主键 |
| `run_id` | `UUID` | `FK -> runs; 建议 UNIQUE` | 所属运行 |
| `executive_summary` | `TEXT` | `NULLABLE` | 执行摘要 |
| `full_report` | `TEXT` | `NOT NULL` | 报告全文 |
| `output_path` | `TEXT` | `NULLABLE` | 导出路径 |
| `matrix_ref` | `JSONB/TEXT` | `NULLABLE` | 关联 matrix 索引 |
| `report_status` | `TEXT/ENUM` | `NOT NULL` | 报告状态，如 `completed / failed / blocked / incomplete` |
| `failure_reason` | `TEXT` | `NULLABLE` | 失败或阻断说明 |
| `created_at / updated_at` | `TIMESTAMPTZ` | `audit` | 审计字段 |
