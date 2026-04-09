# 全 LLM 论文论点提取系统 — PostgreSQL 架构重设计（redacted committed authority copy)

> 本文件是可提交的 redacted authority artifact。原始 `StorgePRD-v1.md` 含私有 PostgreSQL 连接串，不能入库；本副本保留架构约束与设计含义，但移除所有密钥与私有地址。

连接串：`postgresql://<user>:<password>@<host>:<port>/<database>`

## 设计原则

1. PostgreSQL 作为 Single Source of Truth（唯一权威数据源）。
2. `runs/` 目录保留 JSON 快照，用于调试和回溯（只读副本）。
3. 每个 Phase 完成后：先写 DB，再从 DB dump JSON 到 `runs/`。
4. 重跑/断点续跑：从 DB 读取上游产出，不依赖文件系统。
5. 向量存储使用 `pgvector` 扩展，ANN 索引与业务数据同库。

## 总体数据流

原始文件（`full.md + images/`）进入 PostgreSQL；各 Phase 从 DB 读上游、向 DB 写下游；每个 Phase 完成后再 dump JSON 到 `runs/{run_id}/phase*` 作为调试快照。

## 数据库 Schema 总览（分层）

- `meta`: `runs`, `papers`, `run_papers`
- `phase0`: `text_blocks`, `raw_tables`, `raw_images`, `block_index`, `clean_texts`, `clean_images`, `clean_tables`, `fused_chunks`
- `phase1`: `raw_claims`, `supplement_claims`, `intra_clusters`, `cross_clusters`, `cluster_recalls`, `coverage_gaps`, `merged_claims`, `evidences`, `entities`, `review_results`, `review_notes`, `final_claims`, `final_evidences`
- `vectors`: `claim_embeddings`, `chunk_embeddings`, `table_embeddings`, `image_embeddings`（pgvector / ANN）
- `phase2`: `graph_nodes`, `graph_edges`, `cross_paper_relations`, `confidence_scores`
- `phase3`: `claim_clusters`, `cluster_details`, `comparison_matrix`, `controversy_report`, `review_report`

## 关键设计

### Run 隔离与断点续跑

- 每张业务表都带 `run_id`、`status`、`created_at`、`updated_at`。
- runner 启动时应读取 `meta.runs` 和各 phase 完成状态，从 DB 判断中断位置并只重跑未完成部分。
- 幂等性依赖 deterministic IDs 与 `INSERT ... ON CONFLICT DO UPDATE`。

### pgvector 统一 ANN

- 统一存储 claim/chunk/table/image embeddings。
- Phase 1B 需要簇中心 Top10 召回；Phase 1D 需要审核期 Top5 召回。
- ANN 持久化存在 DB 中，不能依赖一次性内存索引冒充最终方案。

### JSON 快照策略

- JSON 只能是 DB 提交后的投影，不是业务 authority。
- 快照应从 DB 读取后再序列化，保证与 DB 一致。

### 结构化字段与 JSONB

- 需要查询/JOIN/索引的字段使用强类型列。
- LLM 输出的复杂嵌套结构可使用 JSONB。
- 高频过滤枚举使用 ENUM。

## 模块依赖与阶段链

目标阶段链必须是：`Phase0 -> Phase1A -> Phase1B -> Phase1C -> Phase1D -> Phase2 -> Phase3`。

- Phase0：物理预切 / 清洗 / 合并后写入 DB，并投影 snapshot。
- Phase1A：宽口径粗提取 RawClaims。
- Phase1B：embedding + 聚类 + 覆盖度 + ANN 召回。
- Phase1C：L2 归并精炼。
- Phase1D：L2 审核，生成 `FinalClaims` / `ReviewNotes` / `FinalEvidences`。
- Phase2：基于 final claims 做图构建、跨论文关系与置信度传播。
- Phase3：生成 `comparison_matrix`、`controversy_report`、`review_report` 及最终输出。

## Truthfulness note

本 redacted 副本用于仓库内可提交 authority 绑定；任何需要真实连接信息的执行都必须改走私有配置或环境变量，不得把密钥重新写回仓库。
