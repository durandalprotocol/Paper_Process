from __future__ import annotations

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class MetaRepository(BaseRepository):
    surface = RepositorySurface(
        repository="MetaRepository",
        tables=(
            TableBinding("meta", "schema_migrations", "migration ledger"),
            TableBinding("meta", "runs", "run authority row"),
            TableBinding("meta", "papers", "paper registry"),
            TableBinding("meta", "run_papers", "run-to-paper progress state"),
            TableBinding("meta", "run_snapshots", "DB-projected snapshot ledger"),
        ),
        notes=(
            "G1 creates real meta tables only; later groups populate business-phase tables.",
            "Run progress authority is intended to move here before runner cutover is declared complete.",
        ),
    )

    @staticmethod
    def upsert_run_sql() -> str:
        return (
            "INSERT INTO meta.runs "
            "(run_id, status, input_root, source_of_truth, snapshot_status, config_summary, runtime_summary) "
            "VALUES (%(run_id)s, %(status)s, %(input_root)s, %(source_of_truth)s, %(snapshot_status)s, %(config_summary)s::jsonb, %(runtime_summary)s::jsonb) "
            "ON CONFLICT (run_id) DO UPDATE SET "
            "status = EXCLUDED.status, input_root = EXCLUDED.input_root, source_of_truth = EXCLUDED.source_of_truth, "
            "snapshot_status = EXCLUDED.snapshot_status, config_summary = EXCLUDED.config_summary, runtime_summary = EXCLUDED.runtime_summary, updated_at = NOW()"
        )

    @staticmethod
    def upsert_paper_sql() -> str:
        return (
            "INSERT INTO meta.papers "
            "(paper_id, source_path, content_manifest) "
            "VALUES (%(paper_id)s, %(source_path)s, %(content_manifest)s::jsonb) "
            "ON CONFLICT (paper_id) DO UPDATE SET "
            "source_path = EXCLUDED.source_path, content_manifest = EXCLUDED.content_manifest, updated_at = NOW()"
        )

    @staticmethod
    def upsert_run_paper_sql() -> str:
        return (
            "INSERT INTO meta.run_papers "
            "(run_id, paper_id, status, last_completed_phase, snapshot_state) "
            "VALUES (%(run_id)s, %(paper_id)s, %(status)s, %(last_completed_phase)s, %(snapshot_state)s) "
            "ON CONFLICT (run_id, paper_id) DO UPDATE SET "
            "status = EXCLUDED.status, last_completed_phase = EXCLUDED.last_completed_phase, snapshot_state = EXCLUDED.snapshot_state, updated_at = NOW()"
        )

    @staticmethod
    def delete_run_papers_sql() -> str:
        return "DELETE FROM meta.run_papers WHERE run_id = %(run_id)s"

    @staticmethod
    def delete_stale_run_papers_sql() -> str:
        return (
            "DELETE FROM meta.run_papers "
            "WHERE run_id = %(run_id)s AND NOT (paper_id = ANY(%(paper_ids)s::text[]))"
        )

    @staticmethod
    def record_snapshot_sql() -> str:
        return (
            "INSERT INTO meta.run_snapshots "
            "(run_id, snapshot_name, snapshot_root, authority_mode, projection_source, payload) "
            "VALUES (%(run_id)s, %(snapshot_name)s, %(snapshot_root)s, %(authority_mode)s, %(projection_source)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, snapshot_name) DO UPDATE SET "
            "snapshot_root = EXCLUDED.snapshot_root, authority_mode = EXCLUDED.authority_mode, projection_source = EXCLUDED.projection_source, payload = EXCLUDED.payload, created_at = NOW()"
        )

    @staticmethod
    def load_run_sql() -> str:
        return (
            "SELECT run_id::text AS run_id, status::text AS status, input_root, source_of_truth, snapshot_status, "
            "config_summary, runtime_summary, created_at::text AS created_at, updated_at::text AS updated_at "
            "FROM meta.runs WHERE run_id = %(run_id)s"
        )

    @staticmethod
    def load_run_papers_sql() -> str:
        return (
            "SELECT paper_id, status, last_completed_phase, snapshot_state, "
            "created_at::text AS created_at, updated_at::text AS updated_at "
            "FROM meta.run_papers WHERE run_id = %(run_id)s ORDER BY paper_id"
        )

    @staticmethod
    def load_run_snapshots_sql() -> str:
        return (
            "SELECT snapshot_name, snapshot_root, authority_mode, projection_source, payload, "
            "created_at::text AS created_at "
            "FROM meta.run_snapshots WHERE run_id = %(run_id)s ORDER BY snapshot_name"
        )

    @staticmethod
    def load_snapshot_sql() -> str:
        return (
            "SELECT snapshot_name, snapshot_root, authority_mode, projection_source, payload, "
            "created_at::text AS created_at "
            "FROM meta.run_snapshots WHERE run_id = %(run_id)s AND snapshot_name = %(snapshot_name)s"
        )
