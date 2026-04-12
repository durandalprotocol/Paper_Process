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

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        return deepcopy(self._tables)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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
                self._reconcile_table_shape(cursor, spec)
            connection.commit()

    def _reconcile_table_shape(self, cursor: Any, spec: AnalysisTableSpec) -> None:
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = %s AND table_name = %s
            """,
            (spec.schema, spec.table_name),
        )
        column_names = {str(row[0]) for row in cursor.fetchall()}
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
                    column_names = ["run_id"]
                    placeholders = ["%s::uuid"]
                    column_names.append(spec.primary_key)
                    placeholders.append("%s")
                    if spec.include_paper_id:
                        column_names.append("paper_id")
                        placeholders.append("%s")
                    column_names.append("order_index")
                    placeholders.append("%s")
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
                        values.extend(
                            [
                                index,
                                json.dumps(row, ensure_ascii=False),
                                created_at,
                                updated_at,
                            ]
                        )
                        payload_rows.append(tuple(values))
                    cursor.executemany(insert_sql, payload_rows)
                    continue
                insert_sql = (
                    f"INSERT INTO {spec.qualified_name} (run_id, {spec.primary_key}"
                )
                value_sql = "VALUES (%s::uuid, %s"
                if spec.include_paper_id:
                    insert_sql += ", paper_id"
                    value_sql += ", %s"
                insert_sql += ", payload, created_at, updated_at) "
                value_sql += ", %s::jsonb, %s::timestamptz, %s::timestamptz)"
                insert_sql += value_sql
                payload_rows = []
                for index, row in enumerate(rows, start=1):
                    created_at = str(row.get("created_at") or _utc_now())
                    updated_at = str(row.get("updated_at") or created_at)
                    values: list[Any] = [run_id, resolve_primary_key(row, index)]
                    if spec.include_paper_id:
                        values.append(str(row.get("paper_id") or ""))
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
