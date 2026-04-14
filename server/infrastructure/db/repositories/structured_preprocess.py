from __future__ import annotations

import json
from typing import Any

from server.core.db_runtime import connect_database
from server.domain.models.structured_preprocess import StructuredPreprocessOutputSet
from server.infrastructure.db.models.structured_preprocess import (
    StructuredTableSpec,
    structured_preprocess_table_specs,
)


def _serialize_value(spec: StructuredTableSpec, column: str, value: Any) -> Any:
    if column in spec.jsonb_columns:
        return json.dumps(value if value is not None else {}, ensure_ascii=False)
    return value


def _sql_placeholder(spec: StructuredTableSpec, column: str) -> str:
    if column in spec.uuid_columns:
        return "%s::uuid"
    if column in spec.uuid_array_columns:
        return "%s::uuid[]"
    if column in spec.jsonb_columns:
        return "%s::jsonb"
    if column in spec.timestamptz_columns:
        return "%s::timestamptz"
    return "%s"


class InMemoryStructuredPreprocessRepository:
    def __init__(self) -> None:
        self._tables = {spec.name: {} for spec in structured_preprocess_table_specs()}

    def _replace(
        self, spec: StructuredTableSpec, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        table = self._tables[spec.name]
        for key in [
            key
            for key, value in table.items()
            if value["run_id"] == run_id and value["paper_id"] == paper_id
        ]:
            table.pop(key, None)
        for row in rows:
            payload = row.to_dict()
            table[payload[spec.primary_key]] = payload

    def replace_canonical_text_nodes_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[0], run_id, paper_id, rows)

    def replace_canonical_table_bundles_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[1], run_id, paper_id, rows)

    def replace_canonical_image_bundles_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[2], run_id, paper_id, rows)

    def replace_block_index_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[3], run_id, paper_id, rows)

    def replace_clean_texts_text_cleaning(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[4], run_id, paper_id, rows)

    def replace_clean_tables_table_structuring(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[5], run_id, paper_id, rows)

    def replace_clean_images_image_understanding(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[6], run_id, paper_id, rows)

    def replace_fused_chunks_chunk_fusion(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[7], run_id, paper_id, rows)

    def replace_cross_source_flags_cross_source_validation(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[8], run_id, paper_id, rows)

    def replace_paper_outputs(
        self, run_id: str, paper_id: str, outputs: StructuredPreprocessOutputSet
    ) -> None:
        self.replace_canonical_text_nodes_physical_splitting(
            run_id, paper_id, outputs.canonical_text_nodes
        )
        self.replace_canonical_table_bundles_physical_splitting(
            run_id, paper_id, outputs.canonical_table_bundles
        )
        self.replace_canonical_image_bundles_physical_splitting(
            run_id, paper_id, outputs.canonical_image_bundles
        )
        self.replace_block_index_physical_splitting(
            run_id, paper_id, outputs.block_index
        )
        self.replace_clean_texts_text_cleaning(run_id, paper_id, outputs.clean_texts)
        self.replace_clean_tables_table_structuring(
            run_id, paper_id, outputs.clean_tables
        )
        self.replace_clean_images_image_understanding(
            run_id, paper_id, outputs.clean_images
        )
        self.replace_fused_chunks_chunk_fusion(run_id, paper_id, outputs.fused_chunks)
        self.replace_cross_source_flags_cross_source_validation(
            run_id, paper_id, outputs.cross_source_flags
        )

    def prune_run_to_paper_ids(self, run_id: str, paper_ids: list[str]) -> None:
        allowed_paper_ids = {str(paper_id) for paper_id in paper_ids}
        for table in self._tables.values():
            stale_keys = [
                key
                for key, value in table.items()
                if value["run_id"] == run_id
                and value["paper_id"] not in allowed_paper_ids
            ]
            for key in stale_keys:
                table.pop(key, None)

    def count_rows_by_table(self, run_id: str) -> dict[str, int]:
        return {
            table_name: sum(1 for row in rows.values() if row["run_id"] == run_id)
            for table_name, rows in self._tables.items()
        }

    def snapshot(self) -> dict[str, list[dict[str, object]]]:
        return {
            table_name: list(rows.values()) for table_name, rows in self._tables.items()
        }


class PostgresStructuredPreprocessRepository:
    def prune_run_to_paper_ids(self, run_id: str, paper_ids: list[str]) -> None:
        allowed_paper_ids = [str(paper_id) for paper_id in paper_ids if str(paper_id)]
        with connect_database() as connection, connection.cursor() as cursor:
            for spec in structured_preprocess_table_specs():
                if allowed_paper_ids:
                    cursor.execute(
                        f"DELETE FROM {spec.name} WHERE run_id = %s::uuid AND NOT (paper_id = ANY(%s::uuid[]))",
                        (run_id, allowed_paper_ids),
                    )
                else:
                    cursor.execute(
                        f"DELETE FROM {spec.name} WHERE run_id = %s::uuid",
                        (run_id,),
                    )
            connection.commit()

    def replace_paper_outputs(
        self, run_id: str, paper_id: str, outputs: StructuredPreprocessOutputSet
    ) -> None:
        specs = structured_preprocess_table_specs()
        table_rows = {
            specs[0]: outputs.canonical_text_nodes,
            specs[1]: outputs.canonical_table_bundles,
            specs[2]: outputs.canonical_image_bundles,
            specs[3]: outputs.block_index,
            specs[4]: outputs.clean_texts,
            specs[5]: outputs.clean_tables,
            specs[6]: outputs.clean_images,
            specs[7]: outputs.fused_chunks,
            specs[8]: outputs.cross_source_flags,
        }
        with connect_database() as connection, connection.cursor() as cursor:
            for spec, rows in table_rows.items():
                cursor.execute(
                    f"DELETE FROM {spec.name} WHERE run_id = %s::uuid AND paper_id = %s::uuid",
                    (run_id, paper_id),
                )
                if not rows:
                    continue
                columns = ", ".join(spec.columns)
                placeholders = ", ".join(
                    _sql_placeholder(spec, column) for column in spec.columns
                )
                insert_sql = (
                    f"INSERT INTO {spec.name} ({columns}) VALUES ({placeholders})"
                )
                cursor.executemany(
                    insert_sql,
                    [
                        tuple(
                            _serialize_value(spec, column, row.to_dict()[column])
                            for column in spec.columns
                        )
                        for row in rows
                    ],
                )
            connection.commit()

    def _replace(
        self, spec: StructuredTableSpec, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                f"DELETE FROM {spec.name} WHERE run_id = %s::uuid AND paper_id = %s::uuid",
                (run_id, paper_id),
            )
            if rows:
                columns = ", ".join(spec.columns)
                placeholders = ", ".join(
                    _sql_placeholder(spec, column) for column in spec.columns
                )
                insert_sql = (
                    f"INSERT INTO {spec.name} ({columns}) VALUES ({placeholders})"
                )
                cursor.executemany(
                    insert_sql,
                    [
                        tuple(
                            _serialize_value(spec, column, row.to_dict()[column])
                            for column in spec.columns
                        )
                        for row in rows
                    ],
                )
            connection.commit()

    def replace_canonical_text_nodes_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[0], run_id, paper_id, rows)

    def replace_canonical_table_bundles_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[1], run_id, paper_id, rows)

    def replace_canonical_image_bundles_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[2], run_id, paper_id, rows)

    def replace_block_index_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[3], run_id, paper_id, rows)

    def replace_clean_texts_text_cleaning(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[4], run_id, paper_id, rows)

    def replace_clean_tables_table_structuring(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[5], run_id, paper_id, rows)

    def replace_clean_images_image_understanding(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[6], run_id, paper_id, rows)

    def replace_fused_chunks_chunk_fusion(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[7], run_id, paper_id, rows)

    def replace_cross_source_flags_cross_source_validation(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[8], run_id, paper_id, rows)

    def count_rows_by_table(self, run_id: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        with connect_database() as connection, connection.cursor() as cursor:
            for spec in structured_preprocess_table_specs():
                cursor.execute(
                    f"SELECT COUNT(*)::int FROM {spec.name} WHERE run_id = %s::uuid",
                    (run_id,),
                )
                counts[spec.name] = int(cursor.fetchone()[0])
        return counts

    def snapshot(self) -> dict[str, list[dict[str, object]]]:
        snapshot: dict[str, list[dict[str, object]]] = {}
        with connect_database() as connection, connection.cursor() as cursor:
            for spec in structured_preprocess_table_specs():
                cursor.execute(f"SELECT row_to_json(t) FROM {spec.name} AS t")
                snapshot[spec.name] = [dict(row[0]) for row in cursor.fetchall()]
        return snapshot
