-- G1 db-foundation scaffold for Option M2.
-- Truthfulness boundary:
--   * creates the schema backbone and meta tables only
--   * does not claim runner cutover, pgvector enablement, or phase-table completion

CREATE SCHEMA IF NOT EXISTS meta;
CREATE SCHEMA IF NOT EXISTS phase0;
CREATE SCHEMA IF NOT EXISTS phase1;
CREATE SCHEMA IF NOT EXISTS vectors;
CREATE SCHEMA IF NOT EXISTS phase2;
CREATE SCHEMA IF NOT EXISTS phase3;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_type t
        JOIN pg_namespace n ON n.oid = t.typnamespace
        WHERE t.typname = 'run_status'
          AND n.nspname = 'meta'
    ) THEN
        CREATE TYPE meta.run_status AS ENUM (
            'created',
            'running',
            'blocked',
            'completed',
            'failed'
        );
    END IF;
END$$;

CREATE TABLE IF NOT EXISTS meta.schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meta.runs (
    run_id UUID PRIMARY KEY,
    status meta.run_status NOT NULL DEFAULT 'created',
    input_root TEXT NOT NULL,
    source_of_truth TEXT NOT NULL DEFAULT 'postgresql',
    snapshot_status TEXT NOT NULL DEFAULT 'pending',
    config_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    runtime_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_meta_runs_status ON meta.runs(status);

CREATE TABLE IF NOT EXISTS meta.papers (
    paper_id TEXT PRIMARY KEY,
    source_path TEXT NOT NULL,
    content_manifest JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS meta.run_papers (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'pending',
    last_completed_phase TEXT,
    snapshot_state TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id)
);

CREATE INDEX IF NOT EXISTS idx_meta_run_papers_status
    ON meta.run_papers(run_id, status);

CREATE TABLE IF NOT EXISTS meta.run_snapshots (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    snapshot_name TEXT NOT NULL,
    snapshot_root TEXT NOT NULL,
    authority_mode TEXT NOT NULL DEFAULT 'snapshot_only',
    projection_source TEXT NOT NULL DEFAULT 'db_projection',
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, snapshot_name)
);

CREATE INDEX IF NOT EXISTS idx_meta_run_snapshots_created_at
    ON meta.run_snapshots(created_at DESC);
