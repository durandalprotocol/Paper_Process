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


class Phase3Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase3Repository",
        tables=(
            TableBinding("phase3", "artifacts", "Legacy phase3 projection surface"),
            TableBinding(
                "phase3",
                "claim_clusters_claim_cluster_building",
                "Authoritative claim cluster rows",
            ),
            TableBinding(
                "phase3",
                "comparison_matrix_comparison_matrix_building",
                "Authoritative comparison matrix rows",
            ),
            TableBinding(
                "phase3",
                "controversy_reports_controversy_report_writing",
                "Authoritative controversy rows",
            ),
            TableBinding(
                "phase3",
                "final_reports_final_report_assembly",
                "Authoritative final report rows",
            ),
        ),
        notes=(
            "ReportAssemble authoritative reads must come from PRD-named object tables.",
            "phase3.artifacts remains debug projection only.",
        ),
    )

    _OBJECT_TABLES: dict[str, tuple[str, str]] = {
        "clusters": ("claim_clusters_claim_cluster_building", "cluster_id"),
        "matrix": ("comparison_matrix_comparison_matrix_building", "row_id"),
        "controversy-report": (
            "controversy_reports_controversy_report_writing",
            "controversy_id",
        ),
    }

    @staticmethod
    def upsert_artifact_sql() -> str:
        return (
            "INSERT INTO phase3.artifacts (run_id, artifact_name, payload) "
            "VALUES (%(run_id)s, %(artifact_name)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, artifact_name) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def load_artifact_sql() -> str:
        return (
            "SELECT payload FROM phase3.artifacts "
            "WHERE run_id = %(run_id)s AND artifact_name = %(artifact_name)s"
        )

    @staticmethod
    def _delete_object_rows_sql(table_name: str) -> str:
        return f"DELETE FROM phase3.{table_name} WHERE run_id = %(run_id)s"

    @staticmethod
    def _upsert_object_row_sql(table_name: str, id_column: str) -> str:
        return (
            f"INSERT INTO phase3.{table_name} "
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
            f"SELECT payload FROM phase3.{table_name} "
            "WHERE run_id = %(run_id)s ORDER BY order_index, created_at"
        )

    @staticmethod
    def _upsert_final_report_sql() -> str:
        return (
            "INSERT INTO phase3.final_reports_final_report_assembly (run_id, report_id, payload) "
            "VALUES (%(run_id)s, %(report_id)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, report_id) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def _load_final_report_sql() -> str:
        return (
            "SELECT payload FROM phase3.final_reports_final_report_assembly "
            "WHERE run_id = %(run_id)s ORDER BY created_at DESC LIMIT 1"
        )

    @classmethod
    def _store_object_rows(
        cls,
        cursor,
        *,
        run_id: str,
        artifacts: dict[str, dict],
        final_report_payload: dict[str, Any],
    ) -> None:
        payload_groups = {
            "clusters": list((artifacts.get("clusters") or {}).get("clusters") or []),
            "matrix": list((artifacts.get("matrix") or {}).get("rows") or []),
            "controversy-report": list(
                (artifacts.get("controversy-report") or {}).get("controversies") or []
            ),
        }
        for table_name, _id_column in cls._OBJECT_TABLES.values():
            cursor.execute(cls._delete_object_rows_sql(table_name), {"run_id": run_id})
        cursor.execute(
            "DELETE FROM phase3.final_reports_final_report_assembly WHERE run_id = %(run_id)s",
            {"run_id": run_id},
        )
        for group_name, items in payload_groups.items():
            table_name, id_column = cls._OBJECT_TABLES[group_name]
            sql = cls._upsert_object_row_sql(table_name, id_column)
            for order_index, payload in enumerate(items, start=1):
                projected = dict(payload)
                object_id = str(projected.get(id_column) or order_index)
                projected[id_column] = object_id
                cursor.execute(
                    sql,
                    {
                        "run_id": run_id,
                        id_column: object_id,
                        "order_index": order_index,
                        "payload": _json_dumps(projected),
                    },
                )
        cursor.execute(
            cls._upsert_final_report_sql(),
            {
                "run_id": run_id,
                "report_id": str(
                    final_report_payload.get("report_id") or f"{run_id}:final-report"
                ),
                "payload": _json_dumps(final_report_payload),
            },
        )

    @classmethod
    def store_phase3_artifacts(
        cls,
        connection,
        *,
        run_id: str,
        artifacts: dict[str, dict],
        final_report_payload: dict[str, Any],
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
            cls._store_object_rows(
                cursor,
                run_id=run_id,
                artifacts=artifacts,
                final_report_payload=final_report_payload,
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

    @classmethod
    def _load_object_rows(
        cls, connection, *, run_id: str, group_name: str
    ) -> list[dict[str, Any]]:
        table_name, _id_column = cls._OBJECT_TABLES[group_name]
        with connection.cursor() as cursor:
            cursor.execute(cls._load_object_rows_sql(table_name), {"run_id": run_id})
            return [_decode_jsonb_payload(row[0]) for row in cursor.fetchall()]

    @classmethod
    def load_phase3_authority(
        cls, connection, *, run_id: str
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
        clusters = cls._load_object_rows(
            connection, run_id=run_id, group_name="clusters"
        )
        matrix_rows = cls._load_object_rows(
            connection, run_id=run_id, group_name="matrix"
        )
        controversies = cls._load_object_rows(
            connection, run_id=run_id, group_name="controversy-report"
        )
        with connection.cursor() as cursor:
            cursor.execute(cls._load_final_report_sql(), {"run_id": run_id})
            row = cursor.fetchone()
        final_report = _decode_jsonb_payload(row[0]) if row else None
        if final_report is None:
            raise RuntimeError(
                f"Phase3 final report authority missing for run_id={run_id}"
            )
        final_output = dict(final_report.get("final_output") or {})
        cross_paper_relations = list(final_output.get("cross_paper_relations") or [])
        gate_summary = dict(final_output.get("gate_summary") or {})
        report_summary = dict(final_output.get("summary") or {})
        cluster_payload = {
            "run_id": run_id,
            "phase": "phase3",
            "generated_at": str(final_report.get("generated_at") or ""),
            "clusters": clusters,
            "authoritative_surface": dict(
                final_report.get("authoritative_surface") or {}
            ),
            "gate_summary": {
                "authoritative_synthesis_coverage_ratio": float(
                    gate_summary.get("authoritative_synthesis_coverage_ratio") or 0.0
                ),
                "authoritative_linked_claim_count": int(
                    gate_summary.get("authoritative_linked_claim_count") or 0
                ),
                "authoritative_unlinked_claim_count": int(
                    gate_summary.get("authoritative_unlinked_claim_count") or 0
                ),
            },
            "cross_paper_contract": dict(
                final_report.get("cross_paper_contract") or {}
            ),
            "summary": {
                "cluster_count": len(clusters),
                "relation_count": len(cross_paper_relations),
                "linked_relation_count": int(
                    report_summary.get("linked_relation_count")
                    or len(cross_paper_relations)
                ),
                "independent_relation_count": int(
                    report_summary.get("independent_relation_count") or 0
                ),
                "multi_paper_cluster_ratio": float(
                    report_summary.get("multi_paper_cluster_ratio") or 0.0
                ),
                "authoritative_included_count": int(
                    report_summary.get("claim_count") or 0
                ),
                "authoritative_excluded_count": int(
                    report_summary.get("authoritative_excluded_count") or 0
                ),
            },
        }
        matrix_payload = {
            "run_id": run_id,
            "phase": "phase3",
            "generated_at": str(final_report.get("generated_at") or ""),
            "columns": list(
                (final_report.get("comparison_matrix") or {}).get("columns") or []
            ),
            "rows": matrix_rows,
            "quality_flags": list(
                (final_report.get("comparison_matrix") or {}).get("quality_flags") or []
            ),
            "summary": dict(
                (final_report.get("comparison_matrix") or {}).get("summary") or {}
            ),
        }
        controversy_payload = {
            "run_id": run_id,
            "phase": "phase3",
            "generated_at": str(final_report.get("generated_at") or ""),
            "route": {
                "provider_tier": "db_object_authority",
                "mode": "db-object-projection",
                "degraded": False,
            },
            "degraded": False,
            "quality_flag": None,
            "controversies": controversies,
            "notes": [
                "Projected from phase3 authoritative controversy rows.",
            ],
            "summary": {
                "controversy_count": len(controversies),
                "degraded_count": 0,
            },
        }
        return cluster_payload, matrix_payload, controversy_payload

    @classmethod
    def load_final_report(cls, connection, *, run_id: str) -> dict[str, Any] | None:
        with connection.cursor() as cursor:
            cursor.execute(cls._load_final_report_sql(), {"run_id": run_id})
            row = cursor.fetchone()
        return _decode_jsonb_payload(row[0]) if row else None
