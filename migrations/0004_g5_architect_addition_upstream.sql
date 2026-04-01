-- G5 architect-addition upstream authority tables.
-- Truthfulness boundary:
--   * adds the new PaperIntake / PluginPreprocess / PaperParse authority tables
--   * does not yet remove legacy meta/phase0-3 tables or complete downstream remap

CREATE TABLE IF NOT EXISTS papers_paper_retrieval (
    paper_id UUID PRIMARY KEY,
    pmid TEXT,
    pmcid TEXT,
    doi TEXT,
    title TEXT NOT NULL,
    abstract TEXT,
    journal TEXT,
    publication_date TEXT,
    canonical_key TEXT NOT NULL UNIQUE,
    dedup_hash TEXT,
    metadata_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS run_paper_links_paper_retrieval (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    source TEXT NOT NULL,
    source_id TEXT,
    retrieval_rank INTEGER NOT NULL,
    selection_status TEXT NOT NULL,
    source_basis TEXT NOT NULL,
    content_status TEXT NOT NULL,
    parse_status TEXT NOT NULL,
    extraction_status TEXT NOT NULL,
    score_snapshot JSONB NOT NULL DEFAULT '{}'::jsonb,
    asset_reuse_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id)
);

CREATE TABLE IF NOT EXISTS paper_contents_content_acquisition (
    id UUID PRIMARY KEY,
    paper_id UUID NOT NULL UNIQUE REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    source_basis TEXT NOT NULL,
    abstract_text TEXT,
    oa_url TEXT,
    pdf_object_key TEXT,
    xml_object_key TEXT,
    fetch_status TEXT NOT NULL,
    provider TEXT,
    provider_payload_ref JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS plugin_prepared_assets_asset_normalization (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    normalized_pdf_path TEXT,
    normalized_asset_root TEXT,
    pdf_ready BOOLEAN NOT NULL,
    parse_reuse_candidate BOOLEAN NOT NULL,
    reuse_decision TEXT NOT NULL,
    preprocess_flags JSONB NOT NULL DEFAULT '{}'::jsonb,
    degraded_flags JSONB NOT NULL DEFAULT '{}'::jsonb,
    input_manifest JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id)
);

CREATE TABLE IF NOT EXISTS plugin_preprocess_jobs_asset_normalization (
    preprocess_job_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    inspection_status TEXT NOT NULL,
    reuse_decision TEXT NOT NULL,
    degraded_flags JSONB NOT NULL DEFAULT '{}'::jsonb,
    notes TEXT,
    completed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS parse_input_manifests_asset_normalization (
    input_manifest_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    normalized_pdf_path TEXT,
    normalized_asset_root TEXT,
    parse_reuse_candidate BOOLEAN NOT NULL,
    manifest_payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id)
);

CREATE TABLE IF NOT EXISTS paper_parses_mineru_structured_extraction (
    id UUID PRIMARY KEY,
    paper_id UUID NOT NULL UNIQUE REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    parse_provider TEXT NOT NULL,
    parse_task_id TEXT,
    parse_batch_id TEXT,
    parse_markdown_ready BOOLEAN NOT NULL,
    parse_structured_ready BOOLEAN NOT NULL,
    workspace_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS parse_bundles_mineru_structured_extraction (
    paper_id UUID PRIMARY KEY REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    parse_provider TEXT NOT NULL,
    parse_task_id TEXT,
    parse_batch_id TEXT,
    parse_markdown_ready BOOLEAN NOT NULL,
    parse_structured_ready BOOLEAN NOT NULL,
    result_zip_path TEXT,
    workspace_path TEXT,
    files TEXT[] NOT NULL,
    structured_files JSONB,
    image_count INTEGER,
    table_object_count INTEGER,
    block_object_count INTEGER
);

CREATE INDEX IF NOT EXISTS idx_run_paper_links_paper_retrieval_run_id
    ON run_paper_links_paper_retrieval(run_id, retrieval_rank);
CREATE INDEX IF NOT EXISTS idx_plugin_prepared_assets_asset_normalization_run_id
    ON plugin_prepared_assets_asset_normalization(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_parse_input_manifests_asset_normalization_run_id
    ON parse_input_manifests_asset_normalization(run_id, paper_id);
