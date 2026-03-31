-- G4 phase1/phase2/phase3 DB-first cutover for the active runtime path.
-- Truthfulness boundary:
--   * stores current runtime payloads for phase1/phase2/phase3 in PostgreSQL first
--   * JSON files remain projections dumped from DB-backed payloads
--   * does not claim full StorgePRD-v2 normalized table coverage yet

CREATE TABLE IF NOT EXISTS phase1.paper_extractions (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, paper_id)
);

CREATE TABLE IF NOT EXISTS phase1.graph_artifacts (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    artifact_name TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, artifact_name)
);

CREATE TABLE IF NOT EXISTS phase2.artifacts (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    artifact_name TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, artifact_name)
);

CREATE TABLE IF NOT EXISTS phase3.artifacts (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    artifact_name TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, artifact_name)
);

CREATE INDEX IF NOT EXISTS idx_phase1_paper_extractions_run_id
    ON phase1.paper_extractions(run_id);
CREATE INDEX IF NOT EXISTS idx_phase1_graph_artifacts_run_id
    ON phase1.graph_artifacts(run_id);
CREATE INDEX IF NOT EXISTS idx_phase2_artifacts_run_id
    ON phase2.artifacts(run_id);
CREATE INDEX IF NOT EXISTS idx_phase3_artifacts_run_id
    ON phase3.artifacts(run_id);
