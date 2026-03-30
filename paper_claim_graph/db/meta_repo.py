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
            "VALUES (%(run_id)s, %(status)s, %(input_root)s, %(source_of_truth)s, %(snapshot_status)s, %(config_summary)s, %(runtime_summary)s) "
            "ON CONFLICT (run_id) DO UPDATE SET "
            "status = EXCLUDED.status, input_root = EXCLUDED.input_root, source_of_truth = EXCLUDED.source_of_truth, "
            "snapshot_status = EXCLUDED.snapshot_status, config_summary = EXCLUDED.config_summary, runtime_summary = EXCLUDED.runtime_summary, updated_at = NOW()"
        )

    @staticmethod
    def record_snapshot_sql() -> str:
        return (
            "INSERT INTO meta.run_snapshots "
            "(run_id, snapshot_name, snapshot_root, authority_mode, projection_source, payload) "
            "VALUES (%(run_id)s, %(snapshot_name)s, %(snapshot_root)s, %(authority_mode)s, %(projection_source)s, %(payload)s) "
            "ON CONFLICT (run_id, snapshot_name) DO UPDATE SET "
            "snapshot_root = EXCLUDED.snapshot_root, authority_mode = EXCLUDED.authority_mode, projection_source = EXCLUDED.projection_source, payload = EXCLUDED.payload, created_at = NOW()"
        )
