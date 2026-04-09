-- G6 structured preprocess formal authority tables.

CREATE TABLE IF NOT EXISTS canonical_text_nodes_physical_splitting (
    canonical_text_node_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    page_index INTEGER NOT NULL,
    node_order INTEGER NOT NULL,
    node_type TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    bbox_norm JSONB NOT NULL DEFAULT '{}'::jsonb,
    line_spans JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    linked_table_bundle_ids UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    linked_image_bundle_ids UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, page_index, node_order, node_type)
);

CREATE TABLE IF NOT EXISTS canonical_table_bundles_physical_splitting (
    canonical_table_bundle_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    page_index INTEGER NOT NULL,
    table_order INTEGER NOT NULL,
    raw_html TEXT NOT NULL,
    caption_text TEXT,
    footnote_text TEXT,
    image_path TEXT,
    bbox_norm JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    linkage_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, page_index, table_order)
);

CREATE TABLE IF NOT EXISTS canonical_image_bundles_physical_splitting (
    canonical_image_bundle_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    page_index INTEGER NOT NULL,
    image_order INTEGER NOT NULL,
    image_path TEXT,
    caption_text TEXT,
    footnote_text TEXT,
    bbox_norm JSONB NOT NULL DEFAULT '{}'::jsonb,
    nearby_text_refs UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    linkage_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, page_index, image_order)
);

CREATE TABLE IF NOT EXISTS block_index_physical_splitting (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    ref_type TEXT NOT NULL,
    ref_id UUID NOT NULL,
    position INTEGER NOT NULL,
    page_index INTEGER NOT NULL,
    bbox_norm JSONB NOT NULL DEFAULT '{}'::jsonb,
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, ref_type, ref_id)
);

CREATE TABLE IF NOT EXISTS clean_texts_text_cleaning (
    clean_text_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    canonical_text_node_id UUID NOT NULL REFERENCES canonical_text_nodes_physical_splitting(canonical_text_node_id) ON DELETE CASCADE,
    cleaned_text TEXT NOT NULL,
    section_type TEXT NOT NULL,
    priority INTEGER NOT NULL,
    analytical_value TEXT NOT NULL,
    content_nature TEXT NOT NULL,
    table_slots JSONB NOT NULL DEFAULT '[]'::jsonb,
    figure_slots JSONB NOT NULL DEFAULT '[]'::jsonb,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, canonical_text_node_id)
);

CREATE TABLE IF NOT EXISTS clean_tables_table_structuring (
    clean_table_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    canonical_table_bundle_id UUID NOT NULL REFERENCES canonical_table_bundles_physical_splitting(canonical_table_bundle_id) ON DELETE CASCADE,
    table_type TEXT NOT NULL,
    caption TEXT,
    summary TEXT NOT NULL,
    structured_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    key_datapoints JSONB NOT NULL DEFAULT '[]'::jsonb,
    text_rendering TEXT NOT NULL DEFAULT '',
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, canonical_table_bundle_id)
);

CREATE TABLE IF NOT EXISTS clean_images_image_understanding (
    clean_image_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    canonical_image_bundle_id UUID NOT NULL REFERENCES canonical_image_bundles_physical_splitting(canonical_image_bundle_id) ON DELETE CASCADE,
    figure_type TEXT NOT NULL,
    has_data BOOLEAN NOT NULL,
    description TEXT NOT NULL,
    structured_data JSONB NOT NULL DEFAULT '{}'::jsonb,
    key_datapoints JSONB NOT NULL DEFAULT '[]'::jsonb,
    text_rendering TEXT NOT NULL,
    extraction_confidence REAL NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, canonical_image_bundle_id)
);

CREATE TABLE IF NOT EXISTS fused_chunks_chunk_fusion (
    chunk_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    chunk_order INTEGER NOT NULL,
    chunk_type TEXT NOT NULL,
    chunk_text TEXT NOT NULL,
    section_type TEXT NOT NULL,
    priority INTEGER NOT NULL,
    has_stats BOOLEAN NOT NULL,
    source_text_node_ids UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    source_table_bundle_ids UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    source_image_bundle_ids UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    provenance_refs JSONB NOT NULL DEFAULT '[]'::jsonb,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, chunk_order)
);

CREATE TABLE IF NOT EXISTS cross_source_flags_cross_source_validation (
    flag_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    chunk_ref UUID NOT NULL REFERENCES fused_chunks_chunk_fusion(chunk_id) ON DELETE CASCADE,
    text_node_refs UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    table_bundle_refs UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    image_bundle_refs UUID[] NOT NULL DEFAULT ARRAY[]::uuid[],
    data_point TEXT NOT NULL,
    text_value TEXT,
    table_value TEXT,
    figure_value TEXT,
    status TEXT NOT NULL,
    note TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, chunk_ref, data_point, status)
);

CREATE INDEX IF NOT EXISTS idx_canonical_text_nodes_physical_splitting_run_id ON canonical_text_nodes_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_canonical_table_bundles_physical_splitting_run_id ON canonical_table_bundles_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_canonical_image_bundles_physical_splitting_run_id ON canonical_image_bundles_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_block_index_physical_splitting_run_id ON block_index_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_clean_texts_text_cleaning_run_id ON clean_texts_text_cleaning(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_clean_tables_table_structuring_run_id ON clean_tables_table_structuring(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_clean_images_image_understanding_run_id ON clean_images_image_understanding(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_fused_chunks_chunk_fusion_run_id ON fused_chunks_chunk_fusion(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_cross_source_flags_cross_source_validation_run_id ON cross_source_flags_cross_source_validation(run_id, paper_id);
