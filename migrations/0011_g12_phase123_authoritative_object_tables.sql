-- G12 phase1/phase2/phase3 authoritative object tables.
-- Truthfulness boundary:
--   * PRD-named object tables become the formal DB authority for phase1/phase2/phase3
--   * legacy blob/artifact tables may remain as debug/runtime projections only

CREATE TABLE IF NOT EXISTS phase1.entity_registry_claim_normalization (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    registry_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, registry_id)
);

CREATE TABLE IF NOT EXISTS phase1.entity_registry_claim_links_claim_normalization (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    link_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, link_id)
);

CREATE TABLE IF NOT EXISTS phase1.final_release_checks_review_application (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    final_release_check_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, final_release_check_id)
);

CREATE TABLE IF NOT EXISTS phase1.context_claims_reference_context (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    context_claim_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, context_claim_id)
);

CREATE TABLE IF NOT EXISTS phase1.context_evidences_reference_context (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    context_evidence_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, context_evidence_id)
);

CREATE TABLE IF NOT EXISTS phase1.final_claims_semantic_deduplication (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    final_claim_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, final_claim_id)
);

CREATE TABLE IF NOT EXISTS phase1.final_evidences_semantic_deduplication (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    paper_id TEXT NOT NULL REFERENCES meta.papers(paper_id) ON DELETE CASCADE,
    final_evidence_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, final_evidence_id)
);

CREATE TABLE IF NOT EXISTS phase2.graph_nodes_graph_construction (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    node_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, node_id)
);

CREATE TABLE IF NOT EXISTS phase2.graph_edges_graph_construction (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    edge_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, edge_id)
);

CREATE TABLE IF NOT EXISTS phase2.cross_paper_relations_cross_paper_relation_judgement (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    relation_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, relation_id)
);

CREATE TABLE IF NOT EXISTS phase2.confidence_scores_confidence_propagation (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    claim_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, claim_id)
);

CREATE TABLE IF NOT EXISTS phase3.claim_clusters_claim_cluster_building (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    cluster_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, cluster_id)
);

CREATE TABLE IF NOT EXISTS phase3.comparison_matrix_comparison_matrix_building (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    row_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, row_id)
);

CREATE TABLE IF NOT EXISTS phase3.controversy_reports_controversy_report_writing (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    controversy_id TEXT NOT NULL,
    order_index INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, controversy_id)
);

CREATE TABLE IF NOT EXISTS phase3.final_reports_final_report_assembly (
    run_id UUID NOT NULL REFERENCES meta.runs(run_id) ON DELETE CASCADE,
    report_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (run_id, report_id)
);

CREATE INDEX IF NOT EXISTS idx_phase1_entity_registry_run_paper
    ON phase1.entity_registry_claim_normalization(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase1_entity_links_run_paper
    ON phase1.entity_registry_claim_links_claim_normalization(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase1_final_release_checks_run_paper
    ON phase1.final_release_checks_review_application(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase1_context_claims_run_paper
    ON phase1.context_claims_reference_context(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase1_context_evidences_run_paper
    ON phase1.context_evidences_reference_context(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase1_final_claims_run_paper
    ON phase1.final_claims_semantic_deduplication(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase1_final_evidences_run_paper
    ON phase1.final_evidences_semantic_deduplication(run_id, paper_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase2_graph_nodes_run_order
    ON phase2.graph_nodes_graph_construction(run_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase2_graph_edges_run_order
    ON phase2.graph_edges_graph_construction(run_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase2_relations_run_order
    ON phase2.cross_paper_relations_cross_paper_relation_judgement(run_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase2_confidence_run_order
    ON phase2.confidence_scores_confidence_propagation(run_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase3_clusters_run_order
    ON phase3.claim_clusters_claim_cluster_building(run_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase3_matrix_run_order
    ON phase3.comparison_matrix_comparison_matrix_building(run_id, order_index);
CREATE INDEX IF NOT EXISTS idx_phase3_controversies_run_order
    ON phase3.controversy_reports_controversy_report_writing(run_id, order_index);
