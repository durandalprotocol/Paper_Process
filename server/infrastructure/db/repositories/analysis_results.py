from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
from typing import Any

from server.core.db_runtime import connect_database
from server.core.settings import load_settings
from server.infrastructure.db.models.analysis_results import (
    AnalysisTableSpec,
    analysis_results_table_specs,
)


class InMemoryAnalysisRepository:
    def __init__(self) -> None:
        self._tables: dict[str, list[dict[str, Any]]] = {}

    def replace_run_outputs(
        self, run_id: str, outputs: dict[str, list[dict[str, Any]]]
    ) -> None:
        output_tables = set(outputs)
        for table_name in output_tables:
            self._tables[table_name] = [
                row
                for row in self._tables.get(table_name, [])
                if row.get("run_id") != run_id
            ]
            self._tables[table_name].extend(deepcopy(outputs[table_name]))

    def count_rows_by_table(self, run_id: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for table_name, rows in self._tables.items():
            if rows and all("run_id" not in row for row in rows):
                counts[table_name] = len(rows)
            else:
                counts[table_name] = sum(
                    1 for row in rows if row.get("run_id") == run_id
                )
        return counts

    def fetch_run_outputs(
        self,
        run_id: str,
        *,
        output_names: tuple[str, ...] | list[str] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        names = tuple(output_names or self._tables)
        outputs: dict[str, list[dict[str, Any]]] = {}
        for output_name in names:
            rows = self._tables.get(output_name, [])
            if rows and all("run_id" not in row for row in rows):
                outputs[output_name] = deepcopy(rows)
                continue
            outputs[output_name] = [
                deepcopy(row) for row in rows if row.get("run_id") == run_id
            ]
        return outputs

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        return deepcopy(self._tables)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


_RESERVED_ROW_KEYS = {"run_id", "created_at", "updated_at", "paper_id", "order_index"}
_TEXT_ARRAY_COLUMNS = {
    "drugs",
    "outcomes",
    "populations",
    "source_papers",
    "l1_raw_claim_ids",
    "conflict_notes",
    "split_siblings",
    "allowed_final_claim_roles",
    "entity_refs",
    "absorbed_claim_ids",
    "raw_claim_ids",
    "final_claim_ids",
    "final_evidence_ids",
    "paper_ids",
    "matrix_row_ids",
    "representative_evidence_refs",
    "supporting_papers",
    "contradicting_papers",
    "key_entities",
}
_JSONB_COLUMNS = {
    "quality_flags",
    "checks",
    "stats",
    "source_refs",
    "provenance_refs",
    "typing_notes",
    "dimension_comparison",
    "matrix_ref",
    "refs",
    "runtime_summary",
    "config_summary",
    "content_manifest",
    "properties",
    "evidence_refs",
    "transformation_actions",
    "score_snapshot",
}


def _infer_sql_type(column_name: str, value: Any) -> str:
    if column_name in _JSONB_COLUMNS:
        return "JSONB"
    if column_name in _TEXT_ARRAY_COLUMNS:
        return "TEXT[]"
    if isinstance(value, bool):
        return "BOOLEAN"
    if isinstance(value, int) and not isinstance(value, bool):
        return "INTEGER"
    if isinstance(value, float):
        return "DOUBLE PRECISION"
    if isinstance(value, dict):
        return "JSONB"
    if isinstance(value, list):
        if all(isinstance(item, str) for item in value):
            return "TEXT[]"
        return "JSONB"
    return "TEXT"


def _merge_sql_types(existing: str | None, incoming: str) -> str:
    if existing is None or existing == incoming:
        return incoming
    scalar_pair = {existing, incoming}
    if scalar_pair == {"INTEGER", "DOUBLE PRECISION"}:
        return "DOUBLE PRECISION"
    if "JSONB" in scalar_pair:
        return "JSONB"
    if scalar_pair == {"TEXT", "TEXT[]"}:
        return "JSONB"
    return "TEXT"


def _normalize_column_value(value: Any, sql_type: str) -> Any:
    if value is None:
        return None
    if sql_type == "JSONB":
        return json.dumps(value, ensure_ascii=False)
    if sql_type == "TEXT[]":
        return [str(item) for item in value]
    if sql_type == "BOOLEAN":
        return bool(value)
    if sql_type == "INTEGER":
        return int(value)
    if sql_type == "DOUBLE PRECISION":
        return float(value)
    return str(value)


class PostgresAnalysisRepository:
    def __init__(self) -> None:
        self._specs = analysis_results_table_specs()
        self._spec_by_output = {spec.output_name: spec for spec in self._specs}
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        with connect_database() as connection, connection.cursor() as cursor:
            for schema in {spec.schema for spec in self._specs}:
                cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
            for spec in self._specs:
                columns = [
                    "run_id UUID NOT NULL",
                    f"{spec.primary_key} TEXT NOT NULL",
                ]
                if spec.include_paper_id:
                    columns.append("paper_id TEXT NULL")
                if spec.include_order_index:
                    columns.append("order_index INTEGER NOT NULL")
                columns.extend(
                    [
                        "payload JSONB NOT NULL",
                        "created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
                        "updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()",
                    ]
                )
                cursor.execute(
                    f"""
                    CREATE TABLE IF NOT EXISTS {spec.qualified_name} (
                        {", ".join(columns)},
                        PRIMARY KEY (run_id, {spec.primary_key})
                    )
                    """
                )
                self._reconcile_table_shape(cursor, spec, {})
            connection.commit()

    def _reconcile_table_shape(
        self,
        cursor: Any,
        spec: AnalysisTableSpec,
        column_types: dict[str, str],
    ) -> None:
        cursor.execute(
            """
            SELECT column_name, data_type, udt_name
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            """,
            (spec.schema, spec.table_name),
        )
        existing_columns = {
            str(row[0]): (str(row[1]), str(row[2])) for row in cursor.fetchall()
        }
        column_names = set(existing_columns)
        expects_paper_id = spec.include_paper_id
        expects_order_index = spec.include_order_index
        if expects_paper_id and "paper_id" not in column_names:
            cursor.execute(
                f"ALTER TABLE {spec.qualified_name} ADD COLUMN paper_id TEXT NULL"
            )
        if (not expects_paper_id) and "paper_id" in column_names:
            cursor.execute(f"ALTER TABLE {spec.qualified_name} DROP COLUMN paper_id")
        if expects_order_index and "order_index" not in column_names:
            cursor.execute(
                f"ALTER TABLE {spec.qualified_name} ADD COLUMN order_index INTEGER"
            )
            cursor.execute(
                f"UPDATE {spec.qualified_name} SET order_index = 1 WHERE order_index IS NULL"
            )
            cursor.execute(
                f"ALTER TABLE {spec.qualified_name} ALTER COLUMN order_index SET NOT NULL"
            )
        if (not expects_order_index) and "order_index" in column_names:
            cursor.execute(f"ALTER TABLE {spec.qualified_name} DROP COLUMN order_index")
        for column_name, sql_type in column_types.items():
            if column_name in _RESERVED_ROW_KEYS or column_name == spec.primary_key:
                continue
            if column_name not in column_names:
                cursor.execute(
                    f"ALTER TABLE {spec.qualified_name} ADD COLUMN {column_name} {sql_type} NULL"
                )

    def _column_types_for_rows(
        self, spec: AnalysisTableSpec, rows: list[dict[str, Any]]
    ) -> dict[str, str]:
        column_types: dict[str, str] = {}
        for row in rows:
            for column_name, value in row.items():
                if column_name in _RESERVED_ROW_KEYS or column_name == spec.primary_key:
                    continue
                inferred = _infer_sql_type(column_name, value)
                column_types[column_name] = _merge_sql_types(
                    column_types.get(column_name), inferred
                )
        return column_types

    def replace_run_outputs(
        self, run_id: str, outputs: dict[str, list[dict[str, Any]]]
    ) -> None:
        with connect_database() as connection, connection.cursor() as cursor:
            self._ensure_run_record(cursor, run_id)
            for output_name, rows in outputs.items():
                spec = self._spec_by_output.get(output_name)
                if spec is None:
                    continue
                cursor.execute(
                    f"DELETE FROM {spec.qualified_name} WHERE run_id = %s::uuid",
                    (run_id,),
                )
                if not rows:
                    continue
                column_types = self._column_types_for_rows(spec, rows)
                self._reconcile_table_shape(cursor, spec, column_types)

                seen_primary_keys: set[str] = set()

                def resolve_primary_key(row: dict[str, Any], index: int) -> str:
                    base = (
                        str(row.get(spec.primary_key) or "").strip()
                        or f"{output_name}:{index}"
                    )
                    candidate = base
                    suffix = 1
                    while candidate in seen_primary_keys:
                        suffix += 1
                        candidate = f"{base}:{suffix}"
                    seen_primary_keys.add(candidate)
                    return candidate

                if spec.include_order_index:
                    column_names = ["run_id", spec.primary_key]
                    placeholders = ["%s::uuid", "%s"]
                    if spec.include_paper_id:
                        column_names.append("paper_id")
                        placeholders.append("%s")
                    column_names.append("order_index")
                    placeholders.append("%s")
                    explicit_column_names = list(column_types)
                    for column_name in explicit_column_names:
                        column_names.append(column_name)
                        placeholders.append(
                            "%s::jsonb"
                            if column_types[column_name] == "JSONB"
                            else "%s"
                        )
                    column_names.extend(["payload", "created_at", "updated_at"])
                    placeholders.extend(
                        ["%s::jsonb", "%s::timestamptz", "%s::timestamptz"]
                    )
                    insert_sql = (
                        f"INSERT INTO {spec.qualified_name} ({', '.join(column_names)}) "
                        f"VALUES ({', '.join(placeholders)})"
                    )
                    payload_rows = []
                    for index, row in enumerate(rows, start=1):
                        created_at = str(row.get("created_at") or _utc_now())
                        updated_at = str(row.get("updated_at") or created_at)
                        values = [run_id, resolve_primary_key(row, index)]
                        if spec.include_paper_id:
                            values.append(str(row.get("paper_id") or ""))
                        values.append(int(row.get("order_index") or index))
                        for column_name in explicit_column_names:
                            values.append(
                                _normalize_column_value(
                                    row.get(column_name), column_types[column_name]
                                )
                            )
                        values.extend(
                            [
                                json.dumps(row, ensure_ascii=False),
                                created_at,
                                updated_at,
                            ]
                        )
                        payload_rows.append(tuple(values))
                    cursor.executemany(insert_sql, payload_rows)
                    continue
                column_names = ["run_id", spec.primary_key]
                placeholders = ["%s::uuid", "%s"]
                if spec.include_paper_id:
                    column_names.append("paper_id")
                    placeholders.append("%s")
                explicit_column_names = list(column_types)
                for column_name in explicit_column_names:
                    column_names.append(column_name)
                    placeholders.append(
                        "%s::jsonb" if column_types[column_name] == "JSONB" else "%s"
                    )
                column_names.extend(["payload", "created_at", "updated_at"])
                placeholders.extend(["%s::jsonb", "%s::timestamptz", "%s::timestamptz"])
                insert_sql = (
                    f"INSERT INTO {spec.qualified_name} ({', '.join(column_names)}) "
                    f"VALUES ({', '.join(placeholders)})"
                )
                payload_rows = []
                for index, row in enumerate(rows, start=1):
                    created_at = str(row.get("created_at") or _utc_now())
                    updated_at = str(row.get("updated_at") or created_at)
                    values: list[Any] = [run_id, resolve_primary_key(row, index)]
                    if spec.include_paper_id:
                        values.append(str(row.get("paper_id") or ""))
                    for column_name in explicit_column_names:
                        values.append(
                            _normalize_column_value(
                                row.get(column_name), column_types[column_name]
                            )
                        )
                    values.extend(
                        [json.dumps(row, ensure_ascii=False), created_at, updated_at]
                    )
                    payload_rows.append(tuple(values))
                cursor.executemany(insert_sql, payload_rows)
            connection.commit()

    def ensure_context(self, run_id: str, papers: list[dict[str, Any]]) -> None:
        with connect_database() as connection, connection.cursor() as cursor:
            self._ensure_run_record(cursor, run_id)
            self._ensure_paper_records(cursor, papers)
            connection.commit()

    def _ensure_run_record(self, cursor: Any, run_id: str) -> None:
        settings = load_settings()
        timestamp = _utc_now()
        cursor.execute("CREATE SCHEMA IF NOT EXISTS meta")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS meta.runs (
                run_id UUID PRIMARY KEY,
                status TEXT NOT NULL,
                input_root TEXT NOT NULL,
                source_of_truth TEXT NOT NULL,
                snapshot_status TEXT NOT NULL,
                config_summary JSONB NOT NULL,
                runtime_summary JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO meta.runs (
                run_id,
                status,
                input_root,
                source_of_truth,
                snapshot_status,
                config_summary,
                runtime_summary,
                created_at,
                updated_at
            )
            VALUES (
                %s::uuid,
                %s,
                %s,
                %s,
                %s,
                %s::jsonb,
                %s::jsonb,
                %s::timestamptz,
                %s::timestamptz
            )
            ON CONFLICT (run_id) DO UPDATE SET
                updated_at = EXCLUDED.updated_at,
                status = EXCLUDED.status,
                input_root = EXCLUDED.input_root,
                source_of_truth = EXCLUDED.source_of_truth,
                snapshot_status = EXCLUDED.snapshot_status,
                config_summary = EXCLUDED.config_summary,
                runtime_summary = EXCLUDED.runtime_summary
            """,
            (
                run_id,
                "running",
                str(settings.paper_assets_root),
                "postgresql",
                "projected_from_server_analysis_repository",
                json.dumps(
                    {"repository": "PostgresAnalysisRepository"}, ensure_ascii=False
                ),
                json.dumps(
                    {"repository": "PostgresAnalysisRepository"}, ensure_ascii=False
                ),
                timestamp,
                timestamp,
            ),
        )

    def _ensure_paper_records(self, cursor: Any, papers: list[dict[str, Any]]) -> None:
        timestamp = _utc_now()
        cursor.execute("CREATE SCHEMA IF NOT EXISTS meta")
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS meta.papers (
                paper_id TEXT PRIMARY KEY,
                source_path TEXT NOT NULL,
                content_manifest JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )
        for paper in papers:
            paper_id = str(paper.get("paper_id") or "").strip()
            if not paper_id:
                continue
            cursor.execute(
                """
                INSERT INTO meta.papers (
                    paper_id,
                    source_path,
                    content_manifest,
                    created_at,
                    updated_at
                )
                VALUES (%s, %s, %s::jsonb, %s::timestamptz, %s::timestamptz)
                ON CONFLICT (paper_id) DO UPDATE SET
                    source_path = EXCLUDED.source_path,
                    content_manifest = EXCLUDED.content_manifest,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    paper_id,
                    str(paper.get("title") or paper_id),
                    json.dumps(
                        {
                            "title": paper.get("title"),
                            "pmid": paper.get("pmid"),
                            "journal": paper.get("journal"),
                            "publication_date": paper.get("publication_date"),
                        },
                        ensure_ascii=False,
                    ),
                    timestamp,
                    timestamp,
                ),
            )

    def count_rows_by_table(self, run_id: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        with connect_database() as connection, connection.cursor() as cursor:
            for spec in self._specs:
                cursor.execute(
                    f"SELECT COUNT(*)::int FROM {spec.qualified_name} WHERE run_id = %s::uuid",
                    (run_id,),
                )
                counts[spec.output_name] = int(cursor.fetchone()[0])
        return counts

    def fetch_run_outputs(
        self,
        run_id: str,
        *,
        output_names: tuple[str, ...] | list[str] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        names = tuple(output_names or self._spec_by_output)
        outputs: dict[str, list[dict[str, Any]]] = {}
        with connect_database() as connection, connection.cursor() as cursor:
            for output_name in names:
                spec = self._spec_by_output.get(output_name)
                if spec is None:
                    outputs[output_name] = []
                    continue
                order_clause = (
                    " ORDER BY order_index" if spec.include_order_index else ""
                )
                cursor.execute(
                    f"SELECT payload FROM {spec.qualified_name} WHERE run_id = %s::uuid{order_clause}",
                    (run_id,),
                )
                outputs[output_name] = [
                    dict(row[0]) for row in cursor.fetchall() if row and row[0]
                ]
        return outputs

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        snapshot: dict[str, list[dict[str, Any]]] = {}
        with connect_database() as connection, connection.cursor() as cursor:
            for spec in self._specs:
                order_clause = (
                    " ORDER BY order_index" if spec.include_order_index else ""
                )
                cursor.execute(
                    f"SELECT payload FROM {spec.qualified_name}{order_clause}"
                )
                snapshot[spec.output_name] = [dict(row[0]) for row in cursor.fetchall()]
        return snapshot
