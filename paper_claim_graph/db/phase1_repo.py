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


class Phase1Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase1Repository",
        tables=(
            TableBinding(
                "phase1", "paper_extractions", "DB-first per-paper phase1 payloads"
            ),
            TableBinding(
                "phase1", "graph_artifacts", "DB-first phase1b/phase1c/phase1d payloads"
            ),
        ),
        notes=(
            "G4 stores the active phase1 runtime payloads in PostgreSQL before dumping JSON projections.",
        ),
    )

    @staticmethod
    def upsert_paper_extraction_sql() -> str:
        return (
            "INSERT INTO phase1.paper_extractions (run_id, paper_id, payload) "
            "VALUES (%(run_id)s, %(paper_id)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, paper_id) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def load_paper_extraction_sql() -> str:
        return (
            "SELECT payload FROM phase1.paper_extractions "
            "WHERE run_id = %(run_id)s AND paper_id = %(paper_id)s"
        )

    @staticmethod
    def load_run_paper_extractions_sql() -> str:
        return (
            "SELECT paper_id, payload FROM phase1.paper_extractions "
            "WHERE run_id = %(run_id)s ORDER BY paper_id"
        )

    @staticmethod
    def upsert_graph_artifact_sql() -> str:
        return (
            "INSERT INTO phase1.graph_artifacts (run_id, artifact_name, payload) "
            "VALUES (%(run_id)s, %(artifact_name)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, artifact_name) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def load_graph_artifact_sql() -> str:
        return (
            "SELECT payload FROM phase1.graph_artifacts "
            "WHERE run_id = %(run_id)s AND artifact_name = %(artifact_name)s"
        )

    @classmethod
    def store_phase1_run(
        cls,
        connection,
        *,
        run_id: str,
        extraction_payloads_by_paper: dict[str, dict],
        phase1_artifacts: dict[str, dict],
    ) -> None:
        with connection.cursor() as cursor:
            for paper_id, payload in extraction_payloads_by_paper.items():
                cursor.execute(
                    cls.upsert_paper_extraction_sql(),
                    {
                        "run_id": run_id,
                        "paper_id": paper_id,
                        "payload": json.dumps(payload, ensure_ascii=False),
                    },
                )
            for artifact_name, payload in phase1_artifacts.items():
                cursor.execute(
                    cls.upsert_graph_artifact_sql(),
                    {
                        "run_id": run_id,
                        "artifact_name": artifact_name,
                        "payload": json.dumps(payload, ensure_ascii=False),
                    },
                )

    @classmethod
    def load_paper_extraction(
        cls, connection, *, run_id: str, paper_id: str
    ) -> dict | None:
        with connection.cursor() as cursor:
            cursor.execute(
                cls.load_paper_extraction_sql(),
                {"run_id": run_id, "paper_id": paper_id},
            )
            row = cursor.fetchone()
        return _decode_jsonb_payload(row[0]) if row else None

    @classmethod
    def load_claim_surface_by_paper(
        cls, connection, *, run_id: str, paper_ids: list[str]
    ) -> tuple[dict[str, dict], dict[str, dict], dict[str, dict]]:
        claims_by_paper: dict[str, dict] = {}
        evidences_by_paper: dict[str, dict] = {}
        entities_by_paper: dict[str, dict] = {}
        for paper_id in paper_ids:
            extraction = cls.load_paper_extraction(
                connection, run_id=run_id, paper_id=paper_id
            )
            if extraction is None:
                raise RuntimeError(
                    f"Phase1 DB projection missing for run_id={run_id} paper_id={paper_id}"
                )
            phase1d = extraction.get("phase1d")
            if not isinstance(phase1d, dict):
                raise RuntimeError(
                    "Phase1 authoritative final surface missing for "
                    f"run_id={run_id} paper_id={paper_id}: phase1d projection absent."
                )
            missing_keys = [
                key
                for key in ("final_claims", "final_evidences", "final_entities")
                if key not in phase1d
            ]
            if missing_keys:
                raise RuntimeError(
                    "Phase1 authoritative final surface incomplete for "
                    f"run_id={run_id} paper_id={paper_id}: missing {missing_keys}."
                )
            final_claims = phase1d.get("final_claims") or []
            final_evidences = phase1d.get("final_evidences") or []
            final_entities = phase1d.get("final_entities") or []
            missing_authority_claims = [
                str(item.get("claim_id") or "")
                for item in final_claims
                if not str(item.get("relation_authority_lane") or "").strip()
            ]
            if missing_authority_claims:
                raise RuntimeError(
                    "Phase1 authoritative final claims missing relation authority lane for "
                    f"run_id={run_id} paper_id={paper_id}: {missing_authority_claims}."
                )
            claims_by_paper[paper_id] = {
                "items": final_claims,
                "route": extraction.get("route", {}),
                "summary": {
                    "claim_count": len(final_claims),
                    "priority_chunk_count": extraction.get("summary", {}).get(
                        "priority_chunk_count", 0
                    ),
                    "context_claim_count": len(phase1d.get("context_claims") or []),
                },
                "rejected_claims": extraction.get("rejected_claims", []),
                "review_notes": phase1d.get("review_notes", []),
            }
            evidences_by_paper[paper_id] = {
                "items": final_evidences,
                "summary": {"evidence_count": len(final_evidences)},
            }
            entities_by_paper[paper_id] = {
                "items": final_entities,
                "summary": {"entity_count": len(final_entities)},
            }
        return claims_by_paper, evidences_by_paper, entities_by_paper

    @classmethod
    def load_graph_artifact(
        cls, connection, *, run_id: str, artifact_name: str
    ) -> dict | None:
        with connection.cursor() as cursor:
            cursor.execute(
                cls.load_graph_artifact_sql(),
                {"run_id": run_id, "artifact_name": artifact_name},
            )
            row = cursor.fetchone()
        return _decode_jsonb_payload(row[0]) if row else None
