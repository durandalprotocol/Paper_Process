from __future__ import annotations

import json

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


def _decode_jsonb_payload(value):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, memoryview):
        value = value.tobytes().decode("utf-8")
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if isinstance(value, str):
        return json.loads(value)
    return value


class Phase2Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase2Repository",
        tables=(
            TableBinding("phase2", "artifacts", "DB-first phase2 runtime payloads"),
        ),
        notes=(
            "G4 stores phase2 graph/relation/confidence payloads in PostgreSQL before dumping JSON.",
        ),
    )

    @staticmethod
    def upsert_artifact_sql() -> str:
        return (
            "INSERT INTO phase2.artifacts (run_id, artifact_name, payload) "
            "VALUES (%(run_id)s, %(artifact_name)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, artifact_name) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def load_artifact_sql() -> str:
        return (
            "SELECT payload FROM phase2.artifacts "
            "WHERE run_id = %(run_id)s AND artifact_name = %(artifact_name)s"
        )

    @classmethod
    def store_phase2_artifacts(
        cls, connection, *, run_id: str, artifacts: dict[str, dict]
    ) -> None:
        with connection.cursor() as cursor:
            for artifact_name, payload in artifacts.items():
                cursor.execute(
                    cls.upsert_artifact_sql(),
                    {
                        "run_id": run_id,
                        "artifact_name": artifact_name,
                        "payload": json.dumps(payload, ensure_ascii=False),
                    },
                )

    @classmethod
    def load_artifact(
        cls, connection, *, run_id: str, artifact_name: str
    ) -> dict | None:
        with connection.cursor() as cursor:
            cursor.execute(
                cls.load_artifact_sql(),
                {"run_id": run_id, "artifact_name": artifact_name},
            )
            row = cursor.fetchone()
        return _decode_jsonb_payload(row[0]) if row else None
