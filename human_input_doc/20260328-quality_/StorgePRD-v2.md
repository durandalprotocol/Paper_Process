# 全 LLM 论文论点提取系统 — PostgreSQL 架构 v2

> 本文件是可提交的 redacted authority artifact。连接串通过环境变量注入，不入库。

连接串：`postgresql://<user>:<password>@<host>:<port>/<database>`

---

## 设计原则

1. PostgreSQL 作为 Single Source of Truth。
2. `runs/` 目录 JSON 快照只读，由 DB dump 生成，不反向写入。
3. 每个 Phase 完成后：先写 DB → 再从 DB dump JSON。
4. 断点续跑：从 DB 读上游产出，不依赖文件系统。
5. 向量存储使用 `pgvector`，ANN 索引与业务数据同库。
6. 无预定义实体词表，EntityRegistry 由 LLM 运行时自主构建并写入 DB。
7. 受控枚举硬编码为 PostgreSQL ENUM，schema 即约束。

---

## 扩展依赖

```sql
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgvector";
```

---

## Schema 分层总览

```
layer           tables
──────────────────────────────────────────────────────────────
infra           runs, run_papers, prompt_versions, cache_entries
phase0          text_blocks, raw_tables, raw_images, block_index,
                clean_texts, clean_images, clean_tables,
                fused_chunks, cross_source_flags
phase1a         raw_claims, claim_statistics
phase1b         intra_clusters, intra_cluster_members,
                intra_arbitration_log,
                coverage_gaps, supplement_claims,
                cross_clusters, cross_cluster_members,
                cross_arbitration_log,
                cluster_recalls
phase1c         merged_claims, merged_claim_sources,
                merged_statistics, evidences, entities,
                entity_claims
phase1n         normalized_claims, normalization_log,
                entity_registry, entity_aliases,
                atomization_log
phase1d         review_recalls, review_results, reviewed_claims,
                reviewed_evidences, review_notes
phase1f         dedup_candidates, dedup_groups,
                dedup_decisions, dedup_removals,
                final_claims, final_claim_absorptions
phase2          graph_nodes, graph_edges,
                cross_paper_relations, confidence_scores,
                robustness_checks
phase3          claim_clusters, cluster_members,
                cluster_details, comparison_matrix_cells,
                controversy_reports, report_sections,
                final_reports
vectors         claim_vectors, chunk_vectors,
                table_vectors, image_vectors
```

---

## 受控枚举定义

```sql
-- ═══════════════════════════════════════════
-- 全局受控枚举（schema 即约束，无预定义词表文件）
-- ═══════════════════════════════════════════

CREATE TYPE run_status AS ENUM (
  'pending', 'running', 'completed', 'failed', 'cancelled'
);

CREATE TYPE phase_name AS ENUM (
  'phase0', 'phase0a', 'phase0b', 'phase0c', 'phase0d',
  'phase0e', 'phase0f',
  'phase1a',
  'phase1b_encoder', 'phase1b_intra', 'phase1b_coverage',
  'phase1b_cross', 'phase1b_recall',
  'phase1c',
  'phase1n_schema', 'phase1n_entity', 'phase1n_atomize',
  'phase1d_recall', 'phase1d_review', 'phase1d_apply',
  'phase1f_prescreen', 'phase1f_dedup', 'phase1f_apply',
  'phase2a', 'phase2b', 'phase2c',
  'phase3a', 'phase3b', 'phase3c', 'phase3d', 'phase3e'
);

CREATE TYPE section_type AS ENUM (
  'title', 'abstract', 'introduction', 'methods',
  'results', 'discussion', 'conclusion', 'references',
  'supplementary', 'acknowledgements', 'other'
);

CREATE TYPE analytical_value AS ENUM (
  'high', 'medium', 'low', 'none'
);

CREATE TYPE content_nature AS ENUM (
  'narrative', 'statistical', 'methodological',
  'descriptive', 'mixed'
);

CREATE TYPE figure_type AS ENUM (
  'forest_plot', 'km_curve', 'bar_chart', 'scatter_plot',
  'box_plot', 'flow_diagram', 'heatmap',
  'other_data', 'non_data'
);

CREATE TYPE table_type AS ENUM (
  'baseline', 'results', 'comparison', 'summary',
  'adverse_events', 'subgroup', 'sensitivity',
  'meta_analysis', 'other'
);

CREATE TYPE cross_source_status AS ENUM (
  'CONFLICT', 'CONSISTENT', 'SINGLE_SOURCE'
);

CREATE TYPE data_source_type AS ENUM (
  'text', 'table', 'figure', 'mixed'
);

CREATE TYPE sig_flag AS ENUM (
  'significant', 'non_significant', 'not_reported',
  'not_applicable', 'mixed'
);

CREATE TYPE evidence_strength AS ENUM (
  'strong', 'moderate', 'weak', 'mixed', 'preliminary'
);

CREATE TYPE claim_direction AS ENUM (
  'positive', 'negative', 'neutral', 'mixed'
);

CREATE TYPE claim_type AS ENUM (
  'efficacy', 'safety', 'mechanism', 'comparison',
  'prognostic', 'epidemiological', 'limitation',
  'gap', 'methodological'
);

CREATE TYPE evidence_level AS ENUM (
  'primary_rct', 'secondary_analysis', 'meta_analysis',
  'observational', 'preclinical', 'secondary_citation',
  'expert_opinion'
);

CREATE TYPE study_design AS ENUM (
  'double_blind_rct', 'single_blind_rct', 'open_label_rct',
  'observational_cohort', 'case_control', 'cross_sectional',
  'meta_analysis', 'preclinical', 'not_applicable'
);

CREATE TYPE evidence_stance AS ENUM (
  'support', 'contradict', 'partial'
);

CREATE TYPE cluster_type AS ENUM (
  'equivalent', 'similar'
);

CREATE TYPE arbitration_verdict AS ENUM (
  'confirm', 'split', 'merge', 'equivalent',
  'similar', 'different'
);

CREATE TYPE review_verdict AS ENUM (
  'pass', 'revise', 'reject'
);

CREATE TYPE dedup_relation AS ENUM (
  'duplicate', 'subset', 'complementary', 'different'
);

CREATE TYPE cross_paper_relation AS ENUM (
  'agree', 'contradict', 'refine', 'independent'
);

CREATE TYPE contradiction_type AS ENUM (
  'population_difference', 'design_difference',
  'outcome_difference', 'timeframe_difference',
  'dose_difference', 'statistical_artifact',
  'genuine_disagreement', 'unclear'
);

CREATE TYPE entity_type AS ENUM (
  'drug', 'drug_class', 'outcome', 'population'
);

CREATE TYPE graph_node_type AS ENUM (
  'paper', 'claim', 'evidence', 'entity'
);

CREATE TYPE graph_edge_type AS ENUM (
  'contains', 'supports', 'contradicts',
  'equivalent', 'similar', 'about',
  'split_from', 'absorbed',
  'agree', 'contradict', 'refine', 'independent'
);

CREATE TYPE quality_flag_category AS ENUM (
  'data_integrity', 'causal_inference', 'scope',
  'statistical_reporting', 'evidence_quality'
);

CREATE TYPE quality_flag_code AS ENUM (
  -- data_integrity
  'table_narrative_inconsistency',
  'figure_narrative_inconsistency',
  'cross_source_conflict',
  'ocr_error_detected',
  'statistic_mismatch',
  -- causal_inference
  'causal_language_for_observational',
  'missing_post_hoc_qualifier',
  'missing_preclinical_qualifier',
  'mediation_inference_unsupported',
  -- scope
  'population_scope_lost',
  'population_scope_broadened',
  'timeframe_omitted',
  'intervention_misattributed',
  -- statistical_reporting
  'significance_not_reported',
  'effect_size_not_reported',
  'confidence_interval_missing',
  'p_value_only_no_effect_size',
  -- evidence_quality
  'secondary_citation_not_primary',
  'single_study_evidence',
  'post_hoc_subgroup_only',
  'hypothesis_generating_only'
);

CREATE TYPE comparison_stance AS ENUM (
  'support', 'contradict', 'partial', 'absent'
);

CREATE TYPE controversy_severity AS ENUM (
  'high', 'medium', 'low'
);
```

---

## Infra 层

```sql
-- ═══════════════════════════════════════════
-- infra: 运行管理 / prompt 版本 / 缓存
-- ═══════════════════════════════════════════

CREATE TABLE runs (
  run_id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  status          run_status NOT NULL DEFAULT 'pending',
  config_snapshot JSONB NOT NULL,          -- thresholds, concurrency, models
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at     TIMESTAMPTZ
);

CREATE TABLE papers (
  paper_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  slug        TEXT NOT NULL UNIQUE,        -- 目录名如 "paper_001"
  title       TEXT,
  year        INT,
  authors     TEXT[],
  source_path TEXT NOT NULL,               -- data/input/paper_001/
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE run_papers (
  run_id   UUID NOT NULL REFERENCES runs(run_id),
  paper_id UUID NOT NULL REFERENCES papers(paper_id),
  PRIMARY KEY (run_id, paper_id)
);

-- 每个 phase/sub-phase 的完成状态
CREATE TABLE phase_status (
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  phase        phase_name NOT NULL,
  status       run_status NOT NULL DEFAULT 'pending',
  items_total  INT,
  items_done   INT DEFAULT 0,
  started_at   TIMESTAMPTZ,
  finished_at  TIMESTAMPTZ,
  error_log    TEXT,
  PRIMARY KEY (run_id, phase)
);

-- prompt 版本追踪
CREATE TABLE prompt_versions (
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  prompt_path  TEXT NOT NULL,              -- "phase0/text_clean"
  version      TEXT NOT NULL,              -- "v3"
  content_hash TEXT NOT NULL,              -- sha256 of prompt content
  PRIMARY KEY (run_id, prompt_path)
);

-- deterministic cache
CREATE TABLE cache_entries (
  cache_key    TEXT PRIMARY KEY,           -- hash(model+prompt_ver+input+temp)
  model_role   TEXT NOT NULL,              -- "L1", "L2", "OCR"
  prompt_path  TEXT,
  response     JSONB NOT NULL,
  tokens_in    INT,
  tokens_out   INT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_cache_model ON cache_entries(model_role);
```

---

## Phase 0 层

```sql
-- ═══════════════════════════════════════════
-- phase0: 文档处理
-- ═══════════════════════════════════════════

-- 0A: Splitter 产出
CREATE TABLE text_blocks (
  block_id     UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  paper_id     UUID NOT NULL REFERENCES papers(paper_id),
  block_index  INT NOT NULL,               -- 段落顺序号
  raw_text     TEXT NOT NULL,
  char_start   INT NOT NULL,
  char_end     INT NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, paper_id, block_index)
);

CREATE TABLE raw_tables (
  raw_table_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  paper_id     UUID NOT NULL REFERENCES papers(paper_id),
  block_id     UUID NOT NULL REFERENCES text_blocks(block_id),
  table_index  INT NOT NULL,               -- 表格在文档中的顺序
  raw_html     TEXT NOT NULL,
  caption      TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, paper_id, table_index)
);

CREATE TABLE raw_images (
  raw_image_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  paper_id     UUID NOT NULL REFERENCES papers(paper_id),
  block_id     UUID NOT NULL REFERENCES text_blocks(block_id),
  image_index  INT NOT NULL,
  file_path    TEXT NOT NULL,
  caption      TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, paper_id, image_index)
);

CREATE TABLE block_index (
  id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  paper_id     UUID NOT NULL REFERENCES papers(paper_id),
  block_id     UUID NOT NULL REFERENCES text_blocks(block_id),
  ref_type     TEXT NOT NULL CHECK (ref_type IN ('table', 'image')),
  ref_id       UUID NOT NULL,              -- raw_table_id or raw_image_id
  position     INT,                        -- slot 在 block 中的位置
  UNIQUE (run_id, block_id, ref_type, ref_id)
);

-- 0B: TextCleaner 产出
CREATE TABLE clean_texts (
  clean_text_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  paper_id         UUID NOT NULL REFERENCES papers(paper_id),
  block_id         UUID NOT NULL REFERENCES text_blocks(block_id),
  cleaned_text     TEXT NOT NULL,
  section_type     section_type NOT NULL,
  analytical_value analytical_value NOT NULL,
  content_nature   content_nature NOT NULL,
  table_slots      JSONB,                  -- [{ position, table_ref }]
  figure_slots     JSONB,                  -- [{ position, figure_ref }]
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, block_id)
);

-- 0C: ImageProcessor 产出
CREATE TABLE clean_images (
  clean_image_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id                UUID NOT NULL REFERENCES runs(run_id),
  paper_id              UUID NOT NULL REFERENCES papers(paper_id),
  raw_image_id          UUID NOT NULL REFERENCES raw_images(raw_image_id),
  figure_type           figure_type NOT NULL,
  has_data              BOOLEAN NOT NULL,
  description           TEXT,
  structured_data       JSONB,             -- 按 figure_type 不同结构
  key_datapoints        JSONB,             -- [{ label, value, unit }]
  text_rendering        TEXT,
  extraction_confidence REAL CHECK (extraction_confidence BETWEEN 0 AND 1),
  created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, raw_image_id)
);

-- 0D: TableProcessor 产出
CREATE TABLE clean_tables (
  clean_table_id  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  paper_id        UUID NOT NULL REFERENCES papers(paper_id),
  raw_table_id    UUID NOT NULL REFERENCES raw_tables(raw_table_id),
  table_type      table_type NOT NULL,
  caption         TEXT,
  summary         TEXT,
  structured_data JSONB NOT NULL,          -- { headers, rows, subgroups }
  key_datapoints  JSONB,
  text_rendering  TEXT NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, raw_table_id)
);

-- 0E: Merger 产出
CREATE TABLE fused_chunks (
  chunk_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  paper_id         UUID NOT NULL REFERENCES papers(paper_id),
  block_id         UUID NOT NULL REFERENCES text_blocks(block_id),
  raw_text         TEXT NOT NULL,
  fused_text       TEXT NOT NULL,
  section_type     section_type NOT NULL,
  analytical_value analytical_value NOT NULL,
  content_nature   content_nature NOT NULL,
  embedded_tables  UUID[],                 -- clean_table_id[]
  embedded_figures UUID[],                 -- clean_image_id[]
  char_start       INT NOT NULL,
  char_end         INT NOT NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, block_id)
);

-- 0F: CrossSourceChecker 产出
CREATE TABLE cross_source_flags (
  flag_id      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  paper_id     UUID NOT NULL REFERENCES papers(paper_id),
  chunk_id     UUID NOT NULL REFERENCES fused_chunks(chunk_id),
  data_point   TEXT NOT NULL,
  text_value   TEXT,
  table_value  TEXT,
  figure_value TEXT,
  status       cross_source_status NOT NULL,
  note         TEXT,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_csf_chunk ON cross_source_flags(run_id, chunk_id);
CREATE INDEX idx_csf_status ON cross_source_flags(run_id, status);
```

---

## Phase 1A 层

```sql
-- ═══════════════════════════════════════════
-- phase1a: 宽口径粗提取
-- ═══════════════════════════════════════════

CREATE TABLE raw_claims (
  raw_claim_id  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id        UUID NOT NULL REFERENCES runs(run_id),
  paper_id      UUID NOT NULL REFERENCES papers(paper_id),
  chunk_id      UUID NOT NULL REFERENCES fused_chunks(chunk_id),
  claim_text    TEXT NOT NULL,
  claim_type    claim_type NOT NULL,
  direction     claim_direction NOT NULL,
  exact_quote   TEXT,
  drugs         TEXT[],
  outcomes      TEXT[],
  populations   TEXT[],
  strength      evidence_strength,
  significance  sig_flag,
  data_source   data_source_type NOT NULL,
  conflict_warnings JSONB,                 -- [{ warning_text, flag_id }]
  is_supplement BOOLEAN NOT NULL DEFAULT FALSE,  -- 二次提取标记
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_rc_run_paper ON raw_claims(run_id, paper_id);
CREATE INDEX idx_rc_type ON raw_claims(run_id, claim_type);

-- claim 中每个 statistic 的独立记录（含溯源）
CREATE TABLE claim_statistics (
  stat_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id         UUID NOT NULL REFERENCES runs(run_id),
  raw_claim_id   UUID NOT NULL REFERENCES raw_claims(raw_claim_id),
  value          TEXT NOT NULL,            -- "HR 0.52", "72.75%"
  unit           TEXT,
  context        TEXT,                     -- "90-day recurrent stroke"
  source_type    data_source_type NOT NULL,
  source_id      UUID,                     -- clean_table_id / clean_image_id
  location       TEXT,                     -- "Table 2, row 3, col HR"
  cross_source_status cross_source_status NOT NULL DEFAULT 'SINGLE_SOURCE',
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_cs_claim ON claim_statistics(run_id, raw_claim_id);
```

---

## Phase 1B 层

```sql
-- ═══════════════════════════════════════════
-- phase1b: 聚类 + LLM 仲裁 + 覆盖度 + 召回
-- ═══════════════════════════════════════════

-- 论文内聚类
CREATE TABLE intra_clusters (
  intra_cluster_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  paper_id         UUID NOT NULL REFERENCES papers(paper_id),
  cluster_index    INT NOT NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, paper_id, cluster_index)
);

CREATE TABLE intra_cluster_members (
  id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  intra_cluster_id UUID NOT NULL REFERENCES intra_clusters(intra_cluster_id),
  raw_claim_id     UUID NOT NULL REFERENCES raw_claims(raw_claim_id),
  similarity_to_centroid REAL,
  UNIQUE (intra_cluster_id, raw_claim_id)
);

-- LLM 仲裁日志（论文内）
CREATE TABLE intra_arbitration_log (
  id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  paper_id         UUID NOT NULL REFERENCES papers(paper_id),
  input_claim_ids  UUID[] NOT NULL,        -- 候选簇内 claim ids
  verdict          arbitration_verdict NOT NULL,
  sub_clusters     JSONB,                  -- split 时的子簇划分
  reason           TEXT,
  model_role       TEXT NOT NULL DEFAULT 'L1',
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 覆盖度分析
CREATE TABLE coverage_gaps (
  gap_id     UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id     UUID NOT NULL REFERENCES runs(run_id),
  chunk_id   UUID NOT NULL REFERENCES fused_chunks(chunk_id),
  max_sim    REAL NOT NULL,
  re_extracted BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 二次提取产出（也写入 raw_claims，is_supplement=TRUE）
-- 此表记录二次提取的元数据
CREATE TABLE supplement_extractions (
  id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  gap_id       UUID NOT NULL REFERENCES coverage_gaps(gap_id),
  raw_claim_id UUID REFERENCES raw_claims(raw_claim_id), -- 可能为空（无新 claim）
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 跨论文聚类
CREATE TABLE cross_clusters (
  cross_cluster_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  cluster_index    INT NOT NULL,
  cluster_type     cluster_type NOT NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, cluster_index)
);

CREATE TABLE cross_cluster_members (
  id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  cross_cluster_id UUID NOT NULL REFERENCES cross_clusters(cross_cluster_id),
  raw_claim_id     UUID NOT NULL REFERENCES raw_claims(raw_claim_id),
  similarity_to_centroid REAL,
  UNIQUE (cross_cluster_id, raw_claim_id)
);

-- LLM 仲裁日志（跨论文）
CREATE TABLE cross_arbitration_log (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  input_claim_ids UUID[] NOT NULL,
  verdict         arbitration_verdict NOT NULL,
  reason          TEXT,
  model_role      TEXT NOT NULL DEFAULT 'L1',
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ANN 召回结果
CREATE TABLE cluster_recalls (
  recall_id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  cross_cluster_id UUID NOT NULL REFERENCES cross_clusters(cross_cluster_id),
  recall_type      TEXT NOT NULL CHECK (recall_type IN
                     ('ann_top10', 'forced', 'conflict')),
  source_type      data_source_type NOT NULL,  -- chunk / table / image
  source_id        UUID NOT NULL,              -- chunk_id / clean_table_id / clean_image_id
  score            REAL,                       -- ANN 相似度（forced/conflict 为 NULL）
  content_snapshot TEXT,                       -- 召回内容快照
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_cr_cluster ON cluster_recalls(run_id, cross_cluster_id);
```

---

## Phase 1C 层

```sql
-- ═══════════════════════════════════════════
-- phase1c: L2 归并精炼
-- ═══════════════════════════════════════════

CREATE TABLE merged_claims (
  merged_claim_id  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  cross_cluster_id UUID NOT NULL REFERENCES cross_clusters(cross_cluster_id),
  claim_text       TEXT NOT NULL,
  claim_type       claim_type NOT NULL,
  direction        claim_direction NOT NULL,
  strength         evidence_strength,
  significance     sig_flag,
  exact_quote      TEXT,
  drugs            TEXT[],
  outcomes         TEXT[],
  populations      TEXT[],
  source_papers    UUID[] NOT NULL,         -- paper_id[]
  data_sources     data_source_type[],
  conflict_notes   TEXT[],
  validation_notes TEXT,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 归并溯源：merged_claim ← raw_claims
CREATE TABLE merged_claim_sources (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  merged_claim_id UUID NOT NULL REFERENCES merged_claims(merged_claim_id),
  raw_claim_id    UUID NOT NULL REFERENCES raw_claims(raw_claim_id),
  UNIQUE (merged_claim_id, raw_claim_id)
);

-- 归并后的 statistics（含验证状态）
CREATE TABLE merged_statistics (
  stat_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  merged_claim_id UUID NOT NULL REFERENCES merged_claims(merged_claim_id),
  value           TEXT NOT NULL,
  unit            TEXT,
  context         TEXT,
  source_type     data_source_type NOT NULL,
  source_id       UUID,
  location        TEXT,
  cross_source_status cross_source_status NOT NULL,
  verified        BOOLEAN NOT NULL DEFAULT FALSE,
  verification_note TEXT,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 证据
CREATE TABLE evidences (
  evidence_id     UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  merged_claim_id UUID NOT NULL REFERENCES merged_claims(merged_claim_id),
  content         TEXT NOT NULL,
  source_id       UUID,                    -- chunk_id / table_id / image_id
  source_type     data_source_type NOT NULL,
  stance          evidence_stance NOT NULL,
  strength        REAL NOT NULL CHECK (strength BETWEEN 0 AND 1),
  paper_id        UUID REFERENCES papers(paper_id),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_ev_claim ON evidences(run_id, merged_claim_id);
CREATE INDEX idx_ev_stance ON evidences(run_id, stance);

-- 实体（L2 自主识别，Phase 1N 会归一化）
CREATE TABLE entities (
  entity_id  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id     UUID NOT NULL REFERENCES runs(run_id),
  name       TEXT NOT NULL,
  type       entity_type NOT NULL,
  aliases    TEXT[],
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE entity_claims (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  entity_id       UUID NOT NULL REFERENCES entities(entity_id),
  merged_claim_id UUID NOT NULL REFERENCES merged_claims(merged_claim_id),
  UNIQUE (entity_id, merged_claim_id)
);
```

---

## Phase 1N 层

```sql
-- ═══════════════════════════════════════════
-- phase1n: LLM 规范化
-- ═══════════════════════════════════════════

CREATE TABLE normalized_claims (
  normalized_claim_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id              UUID NOT NULL REFERENCES runs(run_id),
  merged_claim_id     UUID NOT NULL REFERENCES merged_claims(merged_claim_id),

  -- 规范化后的核心字段
  claim_text       TEXT NOT NULL,
  claim_type       claim_type NOT NULL,
  direction        claim_direction NOT NULL,
  strength         evidence_strength NOT NULL,
  sig_flag         sig_flag NOT NULL,
  evidence_level   evidence_level NOT NULL,
  study_design     study_design NOT NULL,

  -- 保留字段
  exact_quote      TEXT,
  drugs            TEXT[],
  outcomes         TEXT[],
  populations      TEXT[],
  source_papers    UUID[],
  l1_raw_claim_ids UUID[],
  conflict_notes   TEXT[],
  validation_notes TEXT,

  -- 原子性拆分追踪
  split_from       UUID REFERENCES normalized_claims(normalized_claim_id),
  split_siblings   UUID[],

  -- 规范化标记
  normalization_uncertain BOOLEAN NOT NULL DEFAULT FALSE,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_nc_run ON normalized_claims(run_id);
CREATE INDEX idx_nc_merged ON normalized_claims(run_id, merged_claim_id);
CREATE INDEX idx_nc_type ON normalized_claims(run_id, claim_type);
CREATE INDEX idx_nc_level ON normalized_claims(run_id, evidence_level);

-- 规范化变更日志
CREATE TABLE normalization_log (
  id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id              UUID NOT NULL REFERENCES runs(run_id),
  normalized_claim_id UUID NOT NULL REFERENCES normalized_claims(normalized_claim_id),
  field               TEXT NOT NULL,        -- "sig_flag", "claim_type", etc.
  before_value        TEXT,
  after_value         TEXT NOT NULL,
  reason              TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 原子性拆分日志
CREATE TABLE atomization_log (
  id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id         UUID NOT NULL REFERENCES runs(run_id),
  parent_claim_id UUID NOT NULL REFERENCES merged_claims(merged_claim_id),
  child_claim_ids UUID[] NOT NULL,          -- normalized_claim_id[]
  split_reason   TEXT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 全局实体注册表（LLM 自主构建，无预定义）
CREATE TABLE entity_registry (
  registry_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id         UUID NOT NULL REFERENCES runs(run_id),
  canonical_name TEXT NOT NULL,
  entity_type    entity_type NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, canonical_name, entity_type)
);

-- 别名表
CREATE TABLE entity_aliases (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  registry_id UUID NOT NULL REFERENCES entity_registry(registry_id),
  alias       TEXT NOT NULL,
  UNIQUE (registry_id, alias)
);

-- 实体与 claim 的关联（规范化后）
CREATE TABLE entity_registry_claims (
  id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  registry_id         UUID NOT NULL REFERENCES entity_registry(registry_id),
  normalized_claim_id UUID NOT NULL REFERENCES normalized_claims(normalized_claim_id),
  UNIQUE (registry_id, normalized_claim_id)
);

CREATE INDEX idx_er_run ON entity_registry(run_id);
CREATE INDEX idx_er_type ON entity_registry(run_id, entity_type);
```

---

## Phase 1D 层

```sql
-- ═══════════════════════════════════════════
-- phase1d: LLM 审核
-- ═══════════════════════════════════════════

-- 审核用 ANN Top5 召回
CREATE TABLE review_recalls (
  id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id              UUID NOT NULL REFERENCES runs(run_id),
  normalized_claim_id UUID NOT NULL REFERENCES normalized_claims(normalized_claim_id),
  source_type         data_source_type NOT NULL,
  source_id           UUID NOT NULL,
  score               REAL,
  content_snapshot    TEXT,
  created_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_rr_claim ON review_recalls(run_id, normalized_claim_id);

-- 审核结果
CREATE TABLE review_results (
  review_id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id              UUID NOT NULL REFERENCES runs(run_id),
  normalized_claim_id UUID NOT NULL REFERENCES normalized_claims(normalized_claim_id),
  verdict             review_verdict NOT NULL,
  reject_reason       TEXT,                -- 仅 verdict=reject
  reviewer_model      TEXT NOT NULL,
  review_timestamp    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, normalized_claim_id)
);

-- 审核发现的 quality flags
CREATE TABLE review_quality_flags (
  id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  review_id UUID NOT NULL REFERENCES review_results(review_id),
  category  quality_flag_category NOT NULL,
  code      quality_flag_code NOT NULL,
  detail    TEXT
);

CREATE INDEX idx_rqf_review ON review_quality_flags(review_id);
CREATE INDEX idx_rqf_code ON review_quality_flags(code);

-- 因果语言审计标记
CREATE TABLE causal_language_flags (
  id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  review_id UUID NOT NULL REFERENCES review_results(review_id),
  phrase    TEXT NOT NULL,
  issue     TEXT NOT NULL,
  suggested_replacement TEXT
);

-- 人群范围标记
CREATE TABLE population_scope_flags (
  id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  review_id UUID NOT NULL REFERENCES review_results(review_id),
  original_scope TEXT,
  claim_scope    TEXT,
  issue          TEXT NOT NULL,
  suggested_fix  TEXT
);

-- 修订记录
CREATE TABLE revision_deltas (
  id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  review_id    UUID NOT NULL REFERENCES review_results(review_id),
  field        TEXT NOT NULL,
  before_value TEXT,
  after_value  TEXT NOT NULL,
  reason       TEXT,
  evidence_ref TEXT                        -- 修改依据引用
);

-- 审核通过/修订后的 claims
CREATE TABLE reviewed_claims (
  reviewed_claim_id   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id              UUID NOT NULL REFERENCES runs(run_id),
  normalized_claim_id UUID NOT NULL REFERENCES normalized_claims(normalized_claim_id),
  review_id           UUID NOT NULL REFERENCES review_results(review_id),

  -- 审核后的字段（可能被修订）
  claim_text       TEXT NOT NULL,
  claim_type       claim_type NOT NULL,
  direction        claim_direction NOT NULL,
  strength         evidence_strength NOT NULL,
  sig_flag         sig_flag NOT NULL,
  evidence_level   evidence_level NOT NULL,
  study_design     study_design NOT NULL,
  exact_quote      TEXT,
  drugs            TEXT[],
  outcomes         TEXT[],
  populations      TEXT[],
  source_papers    UUID[],
  conflict_notes   TEXT[],

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, normalized_claim_id)
);

-- 审核补充的证据
CREATE TABLE reviewed_evidences (
  reviewed_evidence_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id               UUID NOT NULL REFERENCES runs(run_id),
  reviewed_claim_id    UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  content              TEXT NOT NULL,
  source_id            UUID,
  source_type          data_source_type NOT NULL,
  stance               evidence_stance NOT NULL,
  strength             REAL NOT NULL CHECK (strength BETWEEN 0 AND 1),
  paper_id             UUID REFERENCES papers(paper_id),
  is_supplementary     BOOLEAN NOT NULL DEFAULT TRUE,  -- 审核新发现的
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 审核意见汇总视图
CREATE TABLE review_notes (
  note_id   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id    UUID NOT NULL REFERENCES runs(run_id),
  review_id UUID NOT NULL REFERENCES review_results(review_id),
  claim_id  UUID NOT NULL,                 -- normalized_claim_id
  verdict   review_verdict NOT NULL,
  summary   TEXT NOT NULL,                 -- 审核意见摘要
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## Phase 1F 层

```sql
-- ═══════════════════════════════════════════
-- phase1f: LLM 语义去重
-- ═══════════════════════════════════════════

-- 去重候选对
CREATE TABLE dedup_candidates (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  claim_a_id      UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  claim_b_id      UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  similarity      REAL NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (claim_a_id < claim_b_id)          -- 避免重复对
);

-- 去重组（连通分量）
CREATE TABLE dedup_groups (
  group_id   UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id     UUID NOT NULL REFERENCES runs(run_id),
  group_index INT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, group_index)
);

CREATE TABLE dedup_group_members (
  id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  group_id          UUID NOT NULL REFERENCES dedup_groups(group_id),
  reviewed_claim_id UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  UNIQUE (group_id, reviewed_claim_id)
);

-- L2 去重判定
CREATE TABLE dedup_decisions (
  id       UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id   UUID NOT NULL REFERENCES runs(run_id),
  group_id UUID NOT NULL REFERENCES dedup_groups(group_id),
  claim_a_id UUID NOT NULL,
  claim_b_id UUID NOT NULL,
  relation   dedup_relation NOT NULL,
  reason     TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 被移除的 claims
CREATE TABLE dedup_removals (
  id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id            UUID NOT NULL REFERENCES runs(run_id),
  group_id          UUID NOT NULL REFERENCES dedup_groups(group_id),
  removed_claim_id  UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  absorbed_by       UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  removal_reason    TEXT NOT NULL,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 最终 claims
CREATE TABLE final_claims (
  final_claim_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id            UUID NOT NULL REFERENCES runs(run_id),
  reviewed_claim_id UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),

  -- 最终字段（可能合并了被吸收 claims 的信息）
  claim_text       TEXT NOT NULL,
  claim_type       claim_type NOT NULL,
  direction        claim_direction NOT NULL,
  strength         evidence_strength NOT NULL,
  sig_flag         sig_flag NOT NULL,
  evidence_level   evidence_level NOT NULL,
  study_design     study_design NOT NULL,
  exact_quote      TEXT,
  drugs            TEXT[],
  outcomes         TEXT[],
  populations      TEXT[],
  source_papers    UUID[] NOT NULL,
  conflict_notes   TEXT[],

  -- 去重追踪
  dedup_group_id   UUID REFERENCES dedup_groups(group_id),
  absorbed_claim_ids UUID[],               -- 被吸收的 reviewed_claim_ids

  -- 全链路溯源
  normalized_claim_id UUID NOT NULL,
  merged_claim_id     UUID NOT NULL,
  raw_claim_ids       UUID[] NOT NULL,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, reviewed_claim_id)
);

CREATE INDEX idx_fc_run ON final_claims(run_id);
CREATE INDEX idx_fc_type ON final_claims(run_id, claim_type);
CREATE INDEX idx_fc_level ON final_claims(run_id, evidence_level);
CREATE INDEX idx_fc_direction ON final_claims(run_id, direction);

-- 最终 claims 的 statistics（含完整溯源链）
CREATE TABLE final_statistics (
  stat_id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  final_claim_id  UUID NOT NULL REFERENCES final_claims(final_claim_id),
  value           TEXT NOT NULL,
  unit            TEXT,
  context         TEXT,
  source_type     data_source_type NOT NULL,
  source_id       UUID,
  location        TEXT,
  cross_source_status cross_source_status NOT NULL,
  verified        BOOLEAN NOT NULL DEFAULT FALSE,
  paper_id        UUID REFERENCES papers(paper_id),
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_fs_claim ON final_statistics(run_id, final_claim_id);

-- 最终证据（合并所有来源）
CREATE TABLE final_evidences (
  final_evidence_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id            UUID NOT NULL REFERENCES runs(run_id),
  final_claim_id    UUID NOT NULL REFERENCES final_claims(final_claim_id),
  content           TEXT NOT NULL,
  source_id         UUID,
  source_type       data_source_type NOT NULL,
  stance            evidence_stance NOT NULL,
  strength          REAL NOT NULL CHECK (strength BETWEEN 0 AND 1),
  paper_id          UUID REFERENCES papers(paper_id),
  original_evidence_id UUID,               -- 溯源到 evidences 或 reviewed_evidences
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_fe_claim ON final_evidences(run_id, final_claim_id);
CREATE INDEX idx_fe_stance ON final_evidences(run_id, stance);
```

---

## Vectors 层

```sql
-- ═══════════════════════════════════════════
-- vectors: pgvector 统一向量存储
-- ═══════════════════════════════════════════

CREATE TABLE claim_vectors (
  id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  raw_claim_id UUID NOT NULL REFERENCES raw_claims(raw_claim_id),
  embedding    vector(3072) NOT NULL,      -- text-embedding-3-large 维度
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, raw_claim_id)
);

CREATE TABLE chunk_vectors (
  id        UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id    UUID NOT NULL REFERENCES runs(run_id),
  chunk_id  UUID NOT NULL REFERENCES fused_chunks(chunk_id),
  embedding vector(3072) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, chunk_id)
);

CREATE TABLE table_vectors (
  id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id         UUID NOT NULL REFERENCES runs(run_id),
  clean_table_id UUID NOT NULL REFERENCES clean_tables(clean_table_id),
  embedding      vector(3072) NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, clean_table_id)
);

CREATE TABLE image_vectors (
  id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id         UUID NOT NULL REFERENCES runs(run_id),
  clean_image_id UUID NOT NULL REFERENCES clean_images(clean_image_id),
  embedding      vector(3072) NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, clean_image_id)
);

-- 审核/去重阶段重新编码的向量
CREATE TABLE reviewed_claim_vectors (
  id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id            UUID NOT NULL REFERENCES runs(run_id),
  reviewed_claim_id UUID NOT NULL REFERENCES reviewed_claims(reviewed_claim_id),
  embedding         vector(3072) NOT NULL,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, reviewed_claim_id)
);

-- ANN 索引
-- chunk / table / image 的统一索引（Phase 1B 用）
CREATE INDEX idx_chunk_vec_ann
  ON chunk_vectors USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);

CREATE INDEX idx_table_vec_ann
  ON table_vectors USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 50);

CREATE INDEX idx_image_vec_ann
  ON image_vectors USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 50);

CREATE INDEX idx_claim_vec_ann
  ON claim_vectors USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);

CREATE INDEX idx_reviewed_vec_ann
  ON reviewed_claim_vectors USING ivfflat (embedding vector_cosine_ops)
  WITH (lists = 100);
```

---

## Phase 2 层

```sql
-- ═══════════════════════════════════════════
-- phase2: 图构建 + 跨论文判定 + 置信度传播
-- ═══════════════════════════════════════════

CREATE TABLE graph_nodes (
  node_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id     UUID NOT NULL REFERENCES runs(run_id),
  node_type  graph_node_type NOT NULL,
  ref_id     UUID NOT NULL,               -- paper_id / final_claim_id / evidence_id / registry_id
  label      TEXT,
  properties JSONB,                        -- 节点附加属性
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, node_type, ref_id)
);

CREATE INDEX idx_gn_run_type ON graph_nodes(run_id, node_type);

CREATE TABLE graph_edges (
  edge_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id     UUID NOT NULL REFERENCES runs(run_id),
  source_id  UUID NOT NULL REFERENCES graph_nodes(node_id),
  target_id  UUID NOT NULL REFERENCES graph_nodes(node_id),
  edge_type  graph_edge_type NOT NULL,
  weight     REAL,
  properties JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_ge_run ON graph_edges(run_id);
CREATE INDEX idx_ge_type ON graph_edges(run_id, edge_type);
CREATE INDEX idx_ge_source ON graph_edges(source_id);
CREATE INDEX idx_ge_target ON graph_edges(target_id);

-- L2 跨论文关系精判
CREATE TABLE cross_paper_relations (
  relation_id      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id           UUID NOT NULL REFERENCES runs(run_id),
  claim_a_id       UUID NOT NULL REFERENCES final_claims(final_claim_id),
  claim_b_id       UUID NOT NULL REFERENCES final_claims(final_claim_id),
  relation         cross_paper_relation NOT NULL,
  contradiction_type contradiction_type,   -- 仅 relation=contradict
  explanation      TEXT,
  dimension_comparison JSONB,              -- { population: {a, b}, design: {a, b}, ... }
  model_role       TEXT NOT NULL,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (claim_a_id < claim_b_id)
);

CREATE INDEX idx_cpr_run ON cross_paper_relations(run_id);
CREATE INDEX idx_cpr_relation ON cross_paper_relations(run_id, relation);

-- 置信度得分
CREATE TABLE confidence_scores (
  id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id          UUID NOT NULL REFERENCES runs(run_id),
  final_claim_id  UUID NOT NULL REFERENCES final_claims(final_claim_id),
  local_score     REAL NOT NULL,
  global_confidence REAL NOT NULL,
  confidence_stable BOOLEAN NOT NULL,

  -- 得分分解
  strength_weight       REAL,
  evidence_level_coeff  REAL,
  sig_flag_coeff        REAL,
  quality_penalty       REAL,
  n_supporting          INT NOT NULL DEFAULT 0,
  n_contradicting       INT NOT NULL DEFAULT 0,
  n_cross_agree         INT NOT NULL DEFAULT 0,
  n_cross_contradict    INT NOT NULL DEFAULT 0,

  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, final_claim_id)
);

-- 鲁棒性校验
CREATE TABLE robustness_checks (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id      UUID NOT NULL REFERENCES runs(run_id),
  iteration   INT NOT NULL,
  perturbation_pct REAL NOT NULL,          -- e.g. 0.10
  kendall_tau REAL NOT NULL,
  is_stable   BOOLEAN NOT NULL,
  rank_changes JSONB,                      -- [{ claim_id, rank_before, rank_after }]
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

---

## Phase 3 层

```sql
-- ═══════════════════════════════════════════
-- phase3: 人类可读报告生成
-- ═══════════════════════════════════════════

-- 论点簇（连通分量）
CREATE TABLE claim_clusters (
  cluster_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id        UUID NOT NULL REFERENCES runs(run_id),
  cluster_index INT NOT NULL,
  representative_claim_id UUID NOT NULL
    REFERENCES final_claims(final_claim_id),
  global_confidence REAL,
  evidence_level_summary evidence_level,
  n_papers_supporting    INT NOT NULL DEFAULT 0,
  n_papers_contradicting INT NOT NULL DEFAULT 0,
  consistency_score      REAL,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, cluster_index)
);

CREATE TABLE cluster_members (
  id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  cluster_id     UUID NOT NULL REFERENCES claim_clusters(cluster_id),
  final_claim_id UUID NOT NULL REFERENCES final_claims(final_claim_id),
  UNIQUE (cluster_id, final_claim_id)
);

-- 簇详情（每篇论文的表述）
CREATE TABLE cluster_paper_details (
  id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id        UUID NOT NULL REFERENCES runs(run_id),
  cluster_id    UUID NOT NULL REFERENCES claim_clusters(cluster_id),
  paper_id      UUID NOT NULL REFERENCES papers(paper_id),
  claim_text    TEXT NOT NULL,
  exact_quote   TEXT,
  study_design  study_design,
  evidence_level evidence_level,
  final_claim_id UUID REFERENCES final_claims(final_claim_id),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (cluster_id, paper_id)
);

-- 横向对比矩阵
CREATE TABLE comparison_matrix (
  id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id      UUID NOT NULL REFERENCES runs(run_id),
  cluster_id  UUID NOT NULL REFERENCES claim_clusters(cluster_id),
  paper_id    UUID NOT NULL REFERENCES papers(paper_id),
  stance      comparison_stance NOT NULL,
  claim_text  TEXT,
  evidence_level evidence_level,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, cluster_id, paper_id)
);

-- 争议报告
CREATE TABLE controversy_reports (
  controversy_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id         UUID NOT NULL REFERENCES runs(run_id),
  relation_id    UUID NOT NULL REFERENCES cross_paper_relations(relation_id),
  severity       controversy_severity NOT NULL,

  -- 正方
  claim_a_id     UUID NOT NULL REFERENCES final_claims(final_claim_id),
  claim_a_text   TEXT NOT NULL,
  claim_a_paper  UUID NOT NULL REFERENCES papers(paper_id),
  claim_a_confidence REAL,

  -- 反方
  claim_b_id     UUID NOT NULL REFERENCES final_claims(final_claim_id),
  claim_b_text   TEXT NOT NULL,
  claim_b_paper  UUID NOT NULL REFERENCES papers(paper_id),
  claim_b_confidence REAL,

  -- 归因
  contradiction_type contradiction_type NOT NULL,
  explanation        TEXT,
  dimension_comparison JSONB,              -- { population: {a, b}, ... }

  -- L2 生成的报告段落
  report_text    TEXT,

  created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 报告段落（每个论点簇一个段落）
CREATE TABLE report_sections (
  section_id  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id      UUID NOT NULL REFERENCES runs(run_id),
  cluster_id  UUID NOT NULL REFERENCES claim_clusters(cluster_id),
  section_index INT NOT NULL,
  section_text TEXT NOT NULL,              -- L2 生成的完整段落
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id, cluster_id)
);

-- 最终报告
CREATE TABLE final_reports (
  report_id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  run_id       UUID NOT NULL REFERENCES runs(run_id),
  summary_text TEXT NOT NULL,              -- L2 生成的摘要
  full_report  TEXT NOT NULL,              -- 完整 final_report.txt 内容
  metadata     JSONB NOT NULL,             -- { n_papers, n_claims, n_controversies, ... }

  -- 质量审计摘要
  audit_summary JSONB NOT NULL,            -- { pass_rate, revision_rate, ... }

  created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (run_id)
);
```

---

## 核心视图

```sql
-- ═══════════════════════════════════════════
-- 常用查询视图
-- ═══════════════════════════════════════════

-- 全链路溯源视图：final_claim → 所有上游
CREATE VIEW v_claim_lineage AS
SELECT
  fc.run_id,
  fc.final_claim_id,
  fc.claim_text AS final_text,
  fc.claim_type,
  fc.direction,
  fc.evidence_level,
  fc.study_design,
  fc.source_papers,

  -- 审核层
  rc.reviewed_claim_id,
  rr.verdict AS review_verdict,

  -- 规范化层
  nc.normalized_claim_id,
  nc.split_from AS split_parent,

  -- 归并层
  mc.merged_claim_id,
  mc.claim_text AS merged_text,

  -- 去重层
  fc.dedup_group_id,
  fc.absorbed_claim_ids,

  -- 置信度
  cs.global_confidence,
  cs.confidence_stable

FROM final_claims fc
LEFT JOIN reviewed_claims rc ON fc.reviewed_claim_id = rc.reviewed_claim_id
LEFT JOIN review_results rr ON rc.review_id = rr.review_id
LEFT JOIN normalized_claims nc ON rc.normalized_claim_id = nc.normalized_claim_id
LEFT JOIN merged_claims mc ON nc.merged_claim_id = mc.merged_claim_id
LEFT JOIN confidence_scores cs ON fc.final_claim_id = cs.final_claim_id
  AND fc.run_id = cs.run_id;

-- 论点簇完整视图
CREATE VIEW v_cluster_overview AS
SELECT
  cc.run_id,
  cc.cluster_index,
  cc.global_confidence,
  cc.evidence_level_summary,
  cc.n_papers_supporting,
  cc.n_papers_contradicting,
  cc.consistency_score,
  fc.claim_text AS representative_text,
  fc.claim_type,
  fc.direction,
  fc.evidence_level,
  (SELECT count(*) FROM cluster_members cm
   WHERE cm.cluster_id = cc.cluster_id) AS n_claims,
  rs.section_text AS report_section
FROM claim_clusters cc
JOIN final_claims fc ON cc.representative_claim_id = fc.final_claim_id
LEFT JOIN report_sections rs ON cc.cluster_id = rs.cluster_id
  AND cc.run_id = rs.run_id;

-- 争议视图
CREATE VIEW v_controversies AS
SELECT
  cr.run_id,
  cr.severity,
  cr.contradiction_type,
  cr.claim_a_text,
  pa.title AS paper_a_title,
  cr.claim_a_confidence,
  cr.claim_b_text,
  pb.title AS paper_b_title,
  cr.claim_b_confidence,
  cr.explanation,
  cr.dimension_comparison,
  cr.report_text
FROM controversy_reports cr
JOIN papers pa ON cr.claim_a_paper = pa.paper_id
JOIN papers pb ON cr.claim_b_paper = pb.paper_id;

-- 质量审计视图
CREATE VIEW v_review_audit AS
SELECT
  rr.run_id,
  rr.verdict,
  count(*) AS cnt,
  round(100.0 * count(*) / sum(count(*)) OVER (PARTITION BY rr.run_id), 1)
    AS pct
FROM review_results rr
GROUP BY rr.run_id, rr.verdict;

-- 去重审计视图
CREATE VIEW v_dedup_audit AS
SELECT
  fc.run_id,
  count(*) FILTER (WHERE fc.dedup_group_id IS NULL)     AS direct_pass,
  count(*) FILTER (WHERE fc.dedup_group_id IS NOT NULL
    AND fc.absorbed_claim_ids IS NOT NULL)               AS retained_with_absorb,
  (SELECT count(*) FROM dedup_removals dr
   WHERE dr.run_id = fc.run_id)                          AS total_removed,
  count(*)                                               AS total_final
FROM final_claims fc
GROUP BY fc.run_id;

-- 跨源矛盾视图
CREATE VIEW v_cross_source_conflicts AS
SELECT
  csf.run_id,
  p.title AS paper_title,
  csf.data_point,
  csf.text_value,
  csf.table_value,
  csf.figure_value,
  csf.note
FROM cross_source_flags csf
JOIN fused_chunks fch ON csf.chunk_id = fch.chunk_id
JOIN papers p ON csf.paper_id = p.paper_id
WHERE csf.status = 'CONFLICT';

-- 实体注册表视图
CREATE VIEW v_entity_registry AS
SELECT
  er.run_id,
  er.canonical_name,
  er.entity_type,
  array_agg(DISTINCT ea.alias) AS aliases,
  count(DISTINCT erc.normalized_claim_id) AS n_claims
FROM entity_registry er
LEFT JOIN entity_aliases ea ON er.registry_id = ea.registry_id
LEFT JOIN entity_registry_claims erc ON er.registry_id = erc.registry_id
GROUP BY er.run_id, er.registry_id, er.canonical_name, er.entity_type;
```

---

## 辅助函数

```sql
-- ═══════════════════════════════════════════
-- 常用操作函数
-- ═══════════════════════════════════════════

-- 统一 ANN Top-K 查询（跨 chunk/table/image）
CREATE OR REPLACE FUNCTION ann_topk(
  p_run_id UUID,
  p_query  vector(3072),
  p_k      INT DEFAULT 10
)
RETURNS TABLE (
  source_type TEXT,
  source_id   UUID,
  score       REAL,
  content     TEXT
) AS $$
  (
    SELECT 'chunk'::TEXT, cv.chunk_id, 1 - (cv.embedding <=> p_query), fch.fused_text
    FROM chunk_vectors cv
    JOIN fused_chunks fch ON cv.chunk_id = fch.chunk_id
    WHERE cv.run_id = p_run_id
    ORDER BY cv.embedding <=> p_query
    LIMIT p_k
  )
  UNION ALL
  (
    SELECT 'table'::TEXT, tv.clean_table_id, 1 - (tv.embedding <=> p_query), ct.text_rendering
    FROM table_vectors tv
    JOIN clean_tables ct ON tv.clean_table_id = ct.clean_table_id
    WHERE tv.run_id = p_run_id
    ORDER BY tv.embedding <=> p_query
    LIMIT p_k
  )
  UNION ALL
  (
    SELECT 'image'::TEXT, iv.clean_image_id, 1 - (iv.embedding <=> p_query), ci.text_rendering
    FROM image_vectors iv
    JOIN clean_images ci ON iv.clean_image_id = ci.clean_image_id
    WHERE iv.run_id = p_run_id
    ORDER BY iv.embedding <=> p_query
    LIMIT p_k
  )
  ORDER BY score DESC
  LIMIT p_k;
$$ LANGUAGE SQL STABLE;

-- Phase 状态更新
CREATE OR REPLACE FUNCTION update_phase_status(
  p_run_id UUID,
  p_phase  phase_name,
  p_status run_status,
  p_items_done INT DEFAULT NULL
)
RETURNS VOID AS $$
BEGIN
  INSERT INTO phase_status (run_id, phase, status, started_at)
  VALUES (p_run_id, p_phase, p_status,
          CASE WHEN p_status = 'running' THEN now() ELSE NULL END)
  ON CONFLICT (run_id, phase)
  DO UPDATE SET
    status = EXCLUDED.status,
    items_done = COALESCE(p_items_done, phase_status.items_done),
    started_at = CASE WHEN EXCLUDED.status = 'running'
                      AND phase_status.started_at IS NULL
                 THEN now()
                 ELSE phase_status.started_at END,
    finished_at = CASE WHEN EXCLUDED.status IN ('completed', 'failed')
                  THEN now() ELSE NULL END;

  -- 同步更新 runs.updated_at
  UPDATE runs SET updated_at = now() WHERE run_id = p_run_id;
END;
$$ LANGUAGE plpgsql;

-- 获取可断点续跑的下一个 phase
CREATE OR REPLACE FUNCTION get_resume_point(p_run_id UUID)
RETURNS TABLE (
  next_phase phase_name,
  phase_status run_status,
  items_done INT,
  items_total INT
) AS $$
  SELECT ps.phase, ps.status, ps.items_done, ps.items_total
  FROM phase_status ps
  WHERE ps.run_id = p_run_id
    AND ps.status IN ('pending', 'running', 'failed')
  ORDER BY ps.phase::TEXT
  LIMIT 1;
$$ LANGUAGE SQL STABLE;
```

---

## 数据流约束总结

```
写入方向（每个 phase 的输入 → 输出表）:

Phase 0A:  raw files        → text_blocks, raw_tables, raw_images, block_index
Phase 0B:  text_blocks      → clean_texts
Phase 0C:  raw_images       → clean_images
Phase 0D:  raw_tables       → clean_tables
Phase 0E:  clean_*          → fused_chunks
Phase 0F:  fused_chunks     → cross_source_flags

Phase 1A:  fused_chunks     → raw_claims, claim_statistics
           cross_source_flags

Phase 1B:  raw_claims       → intra_clusters, intra_cluster_members,
                               intra_arbitration_log,
                               coverage_gaps, supplement_extractions,
                               cross_clusters, cross_cluster_members,
                               cross_arbitration_log,
                               cluster_recalls
           (EMB)            → claim_vectors, chunk_vectors,
                               table_vectors, image_vectors

Phase 1C:  cross_clusters   → merged_claims, merged_claim_sources,
           cluster_recalls     merged_statistics, evidences,
                               entities, entity_claims

Phase 1N:  merged_claims    → normalized_claims, normalization_log,
           entities            atomization_log,
                               entity_registry, entity_aliases,
                               entity_registry_claims

Phase 1D:  normalized_claims → review_recalls, review_results,
           (ANN)               review_quality_flags,
           cross_source_flags  causal_language_flags,
           entity_registry     population_scope_flags,
                               revision_deltas,
                               reviewed_claims, reviewed_evidences,
                               review_notes

Phase 1F:  reviewed_claims  → dedup_candidates, dedup_groups,
           (EMB)               dedup_group_members, dedup_decisions,
                               dedup_removals,
                               final_claims, final_statistics,
                               final_evidences,
                               reviewed_claim_vectors

Phase 2A:  final_claims     → graph_nodes, graph_edges
           final_evidences
           entity_registry
Phase 2B:  graph (SIMILAR)  → cross_paper_relations
Phase 2C:  graph + scores   → confidence_scores, robustness_checks

Phase 3A:  graph (EQUIV+AGREE) → claim_clusters, cluster_members
Phase 3B:  claim_clusters   → cluster_paper_details
Phase 3C:  cluster_details  → report_sections
Phase 3D:  cross_paper_rels → controversy_reports
Phase 3E:  all Phase 3      → comparison_matrix, final_reports
```

---

## 约束与索引策略

```
1. 每张业务表都带 run_id → 支持多 run 隔离
2. UNIQUE 约束保证幂等性 → INSERT ON CONFLICT DO UPDATE 安全
3. ENUM 类型硬编码受控枚举 → schema 即约束，无运行时词表
4. pgvector 用 ivfflat 索引 → lists 参数按预期数据量调整:
     - 预期 < 1000 向量 → lists = 50
     - 预期 1000-10000 向量 → lists = 100
     - 预期 > 10000 向量 → lists = 200
5. JSONB 用于:
     - LLM 输出的复杂嵌套 (structured_data, dimension_comparison)
     - 不需要 JOIN/过滤的辅助信息 (config_snapshot, properties)
6. TEXT[] 用于:
     - 简单列表 (drugs, outcomes, source_papers)
     - 不需要归一化 JOIN 的场景
7. 独立关联表用于:
     - 需要 JOIN/聚合的多对多关系 (entity_claims, cluster_members)