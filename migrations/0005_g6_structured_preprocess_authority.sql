-- G6 structured preprocess formal authority tables.

CREATE TABLE IF NOT EXISTS text_blocks_physical_splitting (
    block_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    block_index INTEGER NOT NULL,
    raw_text TEXT NOT NULL,
    char_start INTEGER,
    char_end INTEGER,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, block_index)
);

CREATE TABLE IF NOT EXISTS raw_tables_physical_splitting (
    raw_table_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    block_id UUID REFERENCES text_blocks_physical_splitting(block_id) ON DELETE SET NULL,
    table_index INTEGER NOT NULL,
    raw_html TEXT NOT NULL,
    caption TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, table_index)
);

CREATE TABLE IF NOT EXISTS raw_images_physical_splitting (
    raw_image_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    block_id UUID REFERENCES text_blocks_physical_splitting(block_id) ON DELETE SET NULL,
    image_index INTEGER NOT NULL,
    file_path TEXT NOT NULL,
    caption TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, image_index)
);

CREATE TABLE IF NOT EXISTS block_index_physical_splitting (
    id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    block_id UUID REFERENCES text_blocks_physical_splitting(block_id) ON DELETE SET NULL,
    ref_type TEXT NOT NULL,
    ref_id UUID NOT NULL,
    position INTEGER NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, ref_type, ref_id)
);

CREATE TABLE IF NOT EXISTS clean_texts_text_cleaning (
    clean_text_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    block_id UUID NOT NULL REFERENCES text_blocks_physical_splitting(block_id) ON DELETE CASCADE,
    cleaned_text TEXT NOT NULL,
    section_type TEXT NOT NULL,
    priority INTEGER NOT NULL,
    analytical_value TEXT NOT NULL,
    content_nature TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, block_id)
);

CREATE TABLE IF NOT EXISTS clean_tables_table_structuring (
    clean_table_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    raw_table_id UUID NOT NULL REFERENCES raw_tables_physical_splitting(raw_table_id) ON DELETE CASCADE,
    table_type TEXT NOT NULL,
    caption TEXT,
    summary TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, raw_table_id)
);

CREATE TABLE IF NOT EXISTS clean_images_image_understanding (
    clean_image_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    raw_image_id UUID NOT NULL REFERENCES raw_images_physical_splitting(raw_image_id) ON DELETE CASCADE,
    figure_type TEXT NOT NULL,
    has_data BOOLEAN NOT NULL,
    description TEXT NOT NULL,
    text_rendering TEXT NOT NULL,
    extraction_confidence REAL NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, raw_image_id)
);

CREATE TABLE IF NOT EXISTS fused_chunks_chunk_fusion (
    chunk_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    block_id UUID NOT NULL REFERENCES text_blocks_physical_splitting(block_id) ON DELETE CASCADE,
    chunk_order INTEGER NOT NULL,
    chunk_type TEXT NOT NULL,
    fused_text TEXT NOT NULL,
    section_type TEXT NOT NULL,
    priority INTEGER NOT NULL,
    has_stats BOOLEAN NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, paper_id, chunk_order)
);

CREATE TABLE IF NOT EXISTS cross_source_flags_cross_source_validation (
    flag_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    paper_id UUID NOT NULL REFERENCES papers_paper_retrieval(paper_id) ON DELETE CASCADE,
    chunk_id UUID NOT NULL REFERENCES fused_chunks_chunk_fusion(chunk_id) ON DELETE CASCADE,
    data_point TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(run_id, chunk_id, data_point, status)
);

CREATE INDEX IF NOT EXISTS idx_text_blocks_physical_splitting_run_id ON text_blocks_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_raw_tables_physical_splitting_run_id ON raw_tables_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_raw_images_physical_splitting_run_id ON raw_images_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_block_index_physical_splitting_run_id ON block_index_physical_splitting(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_clean_texts_text_cleaning_run_id ON clean_texts_text_cleaning(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_clean_tables_table_structuring_run_id ON clean_tables_table_structuring(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_clean_images_image_understanding_run_id ON clean_images_image_understanding(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_fused_chunks_chunk_fusion_run_id ON fused_chunks_chunk_fusion(run_id, paper_id);
CREATE INDEX IF NOT EXISTS idx_cross_source_flags_cross_source_validation_run_id ON cross_source_flags_cross_source_validation(run_id, paper_id);
