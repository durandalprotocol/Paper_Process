-- G3 phase0-db-first scaffold for Option M2.
-- Truthfulness boundary:
--   * adds concrete phase0 write tables for current-scope runtime payloads
--   * does not claim pgvector, phase1a~1d, phase2, or phase3 cutovers

CREATE TABLE IF NOT EXISTS phase0.text_blocks (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    block_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, block_id)
);

CREATE TABLE IF NOT EXISTS phase0.raw_tables (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    table_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, table_id)
);

CREATE TABLE IF NOT EXISTS phase0.raw_images (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    image_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, image_id)
);

CREATE TABLE IF NOT EXISTS phase0.block_index (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    block_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, block_id)
);

CREATE TABLE IF NOT EXISTS phase0.clean_texts (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    section_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, section_id)
);

CREATE TABLE IF NOT EXISTS phase0.clean_images (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    image_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, image_id)
);

CREATE TABLE IF NOT EXISTS phase0.clean_tables (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    table_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, table_id)
);

CREATE TABLE IF NOT EXISTS phase0.fused_chunks (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    chunk_id TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id, chunk_id)
);

CREATE INDEX IF NOT EXISTS idx_phase0_text_blocks_run_paper ON phase0.text_blocks(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_raw_tables_run_paper ON phase0.raw_tables(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_raw_images_run_paper ON phase0.raw_images(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_block_index_run_paper ON phase0.block_index(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_clean_texts_run_paper ON phase0.clean_texts(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_clean_images_run_paper ON phase0.clean_images(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_clean_tables_run_paper ON phase0.clean_tables(run_id, paper_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_phase0_fused_chunks_run_paper ON phase0.fused_chunks(run_id, paper_id, sort_order);
