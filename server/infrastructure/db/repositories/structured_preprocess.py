from __future__ import annotations

import json
from typing import Any

from paper_claim_graph.db.connection import connect_database
from server.domain.models.structured_preprocess import StructuredPreprocessOutputSet
from server.infrastructure.db.models.structured_preprocess import (
    StructuredTableSpec,
    structured_preprocess_table_specs,
)


def _row_to_payload(row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload["payload"] = json.dumps(payload.get("payload") or {}, ensure_ascii=False)
    return payload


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

    def replace_text_blocks_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[0], run_id, paper_id, rows)

    def replace_raw_tables_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[1], run_id, paper_id, rows)

    def replace_raw_images_physical_splitting(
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
        self.replace_text_blocks_physical_splitting(
            run_id, paper_id, outputs.text_blocks
        )
        self.replace_raw_tables_physical_splitting(run_id, paper_id, outputs.raw_tables)
        self.replace_raw_images_physical_splitting(run_id, paper_id, outputs.raw_images)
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
    def _replace(
        self, spec: StructuredTableSpec, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        delete_sql = (
            f"DELETE FROM {spec.name} WHERE run_id = %s::uuid AND paper_id = %s::uuid"
        )
        columns = ", ".join(spec.columns)
        value_placeholders = []
        for column in spec.columns:
            if column in {
                "run_id",
                "paper_id",
                spec.primary_key,
                "block_id",
                "raw_table_id",
                "raw_image_id",
                "chunk_id",
                "ref_id",
            }:
                value_placeholders.append(
                    "%s::uuid"
                    if column.endswith("_id")
                    or column
                    in {
                        spec.primary_key,
                        "run_id",
                        "paper_id",
                        "block_id",
                        "raw_table_id",
                        "raw_image_id",
                        "chunk_id",
                        "ref_id",
                    }
                    else "%s"
                )
            elif column == "payload":
                value_placeholders.append("%s::jsonb")
            elif column in {"created_at", "updated_at"}:
                value_placeholders.append("%s::timestamptz")
            else:
                value_placeholders.append("%s")
        insert_sql = f"INSERT INTO {spec.name} ({columns}) VALUES ({', '.join(value_placeholders)})"
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(delete_sql, (run_id, paper_id))
            if rows:
                cursor.executemany(
                    insert_sql,
                    [
                        tuple(
                            _row_to_payload(row.to_dict())[column]
                            for column in spec.columns
                        )
                        for row in rows
                    ],
                )
            connection.commit()

    def replace_text_blocks_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[0], run_id, paper_id, rows)

    def replace_raw_tables_physical_splitting(
        self, run_id: str, paper_id: str, rows: list[Any]
    ) -> None:
        self._replace(structured_preprocess_table_specs()[1], run_id, paper_id, rows)

    def replace_raw_images_physical_splitting(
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
        specs = structured_preprocess_table_specs()
        table_rows = {
            specs[0]: outputs.text_blocks,
            specs[1]: outputs.raw_tables,
            specs[2]: outputs.raw_images,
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
                value_placeholders = []
                for column in spec.columns:
                    if column in {
                        "run_id",
                        "paper_id",
                        spec.primary_key,
                        "block_id",
                        "raw_table_id",
                        "raw_image_id",
                        "chunk_id",
                        "ref_id",
                    }:
                        value_placeholders.append("%s::uuid")
                    elif column == "payload":
                        value_placeholders.append("%s::jsonb")
                    elif column in {"created_at", "updated_at"}:
                        value_placeholders.append("%s::timestamptz")
                    else:
                        value_placeholders.append("%s")
                insert_sql = f"INSERT INTO {spec.name} ({columns}) VALUES ({', '.join(value_placeholders)})"
                cursor.executemany(
                    insert_sql,
                    [
                        tuple(
                            _row_to_payload(row.to_dict())[column]
                            for column in spec.columns
                        )
                        for row in rows
                    ],
                )
            connection.commit()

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
