from __future__ import annotations

import json
from typing import Any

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


def _json_dumps(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False)


class Phase2Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase2Repository",
        tables=(
            TableBinding("phase2", "artifacts", "Legacy phase2 projection surface"),
            TableBinding(
                "phase2",
                "graph_nodes_graph_construction",
                "Authoritative graph node rows",
            ),
            TableBinding(
                "phase2",
                "graph_edges_graph_construction",
                "Authoritative graph edge rows",
            ),
            TableBinding(
                "phase2",
                "cross_paper_relations_cross_paper_relation_judgement",
                "Authoritative cross-paper relation rows",
            ),
            TableBinding(
                "phase2",
                "confidence_scores_confidence_propagation",
                "Authoritative confidence rows",
            ),
        ),
        notes=(
            "ClaimRelationBuild authoritative reads must come from PRD-named object tables.",
            "phase2.artifacts remains debug projection only.",
        ),
    )

    _OBJECT_TABLES: dict[str, tuple[str, str]] = {
        "graph_nodes": ("graph_nodes_graph_construction", "node_id"),
        "graph_edges": ("graph_edges_graph_construction", "edge_id"),
        "relations": (
            "cross_paper_relations_cross_paper_relation_judgement",
            "relation_id",
        ),
        "confidence": ("confidence_scores_confidence_propagation", "claim_id"),
    }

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

    @staticmethod
    def _delete_object_rows_sql(table_name: str) -> str:
        return f"DELETE FROM phase2.{table_name} WHERE run_id = %(run_id)s"

    @staticmethod
    def _upsert_object_row_sql(table_name: str, id_column: str) -> str:
        return (
            f"INSERT INTO phase2.{table_name} "
            f"(run_id, {id_column}, order_index, payload) "
            f"VALUES (%(run_id)s, %({id_column})s, %(order_index)s, %(payload)s::jsonb) "
            f"ON CONFLICT (run_id, {id_column}) DO UPDATE SET "
            "order_index = EXCLUDED.order_index, "
            "payload = EXCLUDED.payload, "
            "updated_at = NOW()"
        )

    @staticmethod
    def _load_object_rows_sql(table_name: str) -> str:
        return (
            f"SELECT payload FROM phase2.{table_name} "
            "WHERE run_id = %(run_id)s ORDER BY order_index, created_at"
        )

    @classmethod
    def _store_object_rows(
        cls,
        cursor,
        *,
        run_id: str,
        artifacts: dict[str, dict],
    ) -> None:
        payload_groups = {
            "graph_nodes": list((artifacts.get("graph") or {}).get("nodes") or []),
            "graph_edges": list((artifacts.get("graph") or {}).get("edges") or []),
            "relations": list((artifacts.get("relations") or {}).get("items") or []),
            "confidence": list((artifacts.get("confidence") or {}).get("items") or []),
        }
        for table_name, _id_column in cls._OBJECT_TABLES.values():
            cursor.execute(cls._delete_object_rows_sql(table_name), {"run_id": run_id})
        for group_name, items in payload_groups.items():
            table_name, id_column = cls._OBJECT_TABLES[group_name]
            sql = cls._upsert_object_row_sql(table_name, id_column)
            for order_index, payload in enumerate(items, start=1):
                projected = dict(payload)
                object_id = str(projected.get(id_column) or "")
                if not object_id:
                    raise RuntimeError(
                        f"Phase2 authoritative row missing {id_column} for group={group_name}: {projected}"
                    )
                cursor.execute(
                    sql,
                    {
                        "run_id": run_id,
                        id_column: object_id,
                        "order_index": order_index,
                        "payload": _json_dumps(projected),
                    },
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
                        "payload": _json_dumps(payload),
                    },
                )
            cls._store_object_rows(cursor, run_id=run_id, artifacts=artifacts)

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

    @classmethod
    def _load_object_rows(
        cls, connection, *, run_id: str, group_name: str
    ) -> list[dict[str, Any]]:
        table_name, _id_column = cls._OBJECT_TABLES[group_name]
        with connection.cursor() as cursor:
            cursor.execute(cls._load_object_rows_sql(table_name), {"run_id": run_id})
            return [_decode_jsonb_payload(row[0]) for row in cursor.fetchall()]

    @classmethod
    def load_phase2_authority(
        cls, connection, *, run_id: str
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        graph_nodes = cls._load_object_rows(
            connection, run_id=run_id, group_name="graph_nodes"
        )
        graph_edges = cls._load_object_rows(
            connection, run_id=run_id, group_name="graph_edges"
        )
        relations = cls._load_object_rows(
            connection, run_id=run_id, group_name="relations"
        )
        confidence = cls._load_object_rows(
            connection, run_id=run_id, group_name="confidence"
        )
        if not graph_nodes or not graph_edges:
            raise RuntimeError(f"Phase2 graph authority missing for run_id={run_id}")
        if not confidence:
            raise RuntimeError(
                f"Phase2 confidence authority missing for run_id={run_id}"
            )
        graph = {
            "run_id": run_id,
            "phase": "phase2",
            "generated_at": "",
            "nodes": graph_nodes,
            "edges": graph_edges,
            "papers": [
                item for item in graph_nodes if item.get("node_type") == "paper"
            ],
            "summary": {
                "node_count": len(graph_nodes),
                "edge_count": len(graph_edges),
            },
        }
        relation_payload = {
            "run_id": run_id,
            "phase": "phase2",
            "generated_at": "",
            "items": relations,
            "route": {
                "provider_tier": "db_object_authority",
                "mode": "db-object-projection",
                "degraded": False,
            },
            "summary": {
                "relation_count": len(relations),
                "candidate_pair_count": len(relations),
            },
        }
        confidence_payload = {
            "run_id": run_id,
            "phase": "phase2",
            "generated_at": "",
            "items": confidence,
            "propagation": {
                "iterations": 0,
                "converged": True,
                "max_delta": 0.0,
                "quality_flags": [],
            },
            "summary": {
                "claim_count": len(confidence),
                "high_confidence_count": sum(
                    1
                    for item in confidence
                    if float(item.get("final_confidence") or 0.0) > 0.8
                ),
                "low_confidence_count": sum(
                    1
                    for item in confidence
                    if float(item.get("final_confidence") or 0.0) < 0.3
                ),
                "triggered_feedback_count": 0,
            },
            "quality_flags": [],
        }
        return graph, relation_payload, confidence_payload
