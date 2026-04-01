from __future__ import annotations

import json
from typing import Any

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


class Phase0Repository(BaseRepository):
    PROJECTION_META_BLOCK_ID = "__phase0_projection__"

    @staticmethod
    def _decode_jsonb_payload(value: Any) -> Any:
        if isinstance(value, (dict, list)):
            return value
        if value is None:
            return None
        return json.loads(str(value))

    surface = RepositorySurface(
        repository="Phase0Repository",
        tables=(
            TableBinding("phase0", "text_blocks", "0A raw text blocks"),
            TableBinding("phase0", "raw_tables", "0A raw table captures"),
            TableBinding("phase0", "raw_images", "0A raw image captures"),
            TableBinding("phase0", "block_index", "0A block/image/table linkage"),
            TableBinding("phase0", "clean_texts", "0B cleaned text outputs"),
            TableBinding("phase0", "clean_images", "0C cleaned image outputs"),
            TableBinding("phase0", "clean_tables", "0D cleaned table outputs"),
            TableBinding("phase0", "fused_chunks", "0E fused chunk outputs"),
        ),
        notes=(
            "G3 adds truthful Phase0 repository writes for the current scope.",
            "Current runtime still maps today's phase0 artifacts into the target DB-first tables; later groups may refine raw-vs-clean semantics further.",
        ),
    )

    @staticmethod
    def _delete_paper_rows_sql(table_name: str) -> str:
        return f"DELETE FROM phase0.{table_name} WHERE run_id = %(run_id)s AND paper_id = %(paper_id)s"

    @staticmethod
    def _insert_row_sql(table_name: str, id_column: str) -> str:
        return (
            f"INSERT INTO phase0.{table_name} "
            f"(run_id, paper_id, {id_column}, sort_order, payload) "
            f"VALUES (%(run_id)s, %(paper_id)s, %({id_column})s, %(sort_order)s, %(payload)s::jsonb)"
        )

    @staticmethod
    def _load_rows_sql(table_name: str, id_column: str) -> str:
        return (
            f"SELECT {id_column}, sort_order, payload "
            f"FROM phase0.{table_name} WHERE run_id = %(run_id)s AND paper_id = %(paper_id)s "
            f"ORDER BY sort_order, {id_column}"
        )

    @staticmethod
    def _count_rows_sql(table_name: str) -> str:
        return f"SELECT COUNT(*)::int AS row_count FROM phase0.{table_name} WHERE run_id = %(run_id)s"

    @staticmethod
    def _wrap_item(
        item: dict[str, Any],
        *,
        run_id: str,
        paper_id: str,
        generated_at: str,
        source_paths: dict[str, Any],
        paper_meta: dict[str, Any] | None = None,
        summary: dict[str, Any] | None = None,
        route: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "run_id": run_id,
            "paper_id": paper_id,
            "generated_at": generated_at,
            "source_paths": source_paths,
            "item": item,
        }
        if paper_meta is not None:
            payload["paper_meta"] = paper_meta
        if summary is not None:
            payload["summary"] = summary
        if route is not None:
            payload["route"] = route
        return payload

    @classmethod
    def _text_block_rows(cls, text_payload: dict[str, Any]) -> list[dict[str, Any]]:
        source_paths = dict(text_payload.get("source_paths") or {})
        paper_meta = dict(text_payload.get("paper_meta") or {})
        summary = dict(text_payload.get("summary") or {})
        return [
            {
                "run_id": text_payload["run_id"],
                "paper_id": text_payload["paper_id"],
                "block_id": str(item.get("paragraph_id") or f"paragraph:{index:04d}"),
                "sort_order": int(item.get("order") or index),
                "payload": json.dumps(
                    cls._wrap_item(
                        dict(item),
                        run_id=text_payload["run_id"],
                        paper_id=text_payload["paper_id"],
                        generated_at=text_payload["generated_at"],
                        source_paths=source_paths,
                        paper_meta=paper_meta,
                        summary=summary,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(text_payload.get("paragraphs", []), start=1)
        ]

    @classmethod
    def _raw_table_rows(cls, text_payload: dict[str, Any]) -> list[dict[str, Any]]:
        source_paths = dict(text_payload.get("source_paths") or {})
        paper_meta = dict(text_payload.get("paper_meta") or {})
        summary = {
            "table_count": len(text_payload.get("tables", [])),
            "mapping_note": "Current G3 runtime stores the current table extraction payload in both raw_tables and clean_tables truthfully; raw-vs-clean model-stage separation is not yet richer than the current scope.",
        }
        return [
            {
                "run_id": text_payload["run_id"],
                "paper_id": text_payload["paper_id"],
                "table_id": str(item.get("table_id") or f"table:{index:04d}"),
                "sort_order": index,
                "payload": json.dumps(
                    cls._wrap_item(
                        {**dict(item), "mapping_note": summary["mapping_note"]},
                        run_id=text_payload["run_id"],
                        paper_id=text_payload["paper_id"],
                        generated_at=text_payload["generated_at"],
                        source_paths=source_paths,
                        paper_meta=paper_meta,
                        summary=summary,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(text_payload.get("tables", []), start=1)
        ]

    @classmethod
    def _raw_image_rows(cls, visuals_payload: dict[str, Any]) -> list[dict[str, Any]]:
        source_paths = dict(visuals_payload.get("source_paths") or {})
        summary = {
            "figure_count": len(visuals_payload.get("items", [])),
            "mapping_note": "Current G3 runtime stores the current figure extraction payload in both raw_images and clean_images truthfully; OCR/raw-vs-clean separation can be refined later.",
        }
        route = dict(visuals_payload.get("route") or {})
        return [
            {
                "run_id": visuals_payload["run_id"],
                "paper_id": visuals_payload["paper_id"],
                "image_id": str(
                    item.get("image_id")
                    or item.get("figure_id")
                    or f"image:{index:04d}"
                ),
                "sort_order": index,
                "payload": json.dumps(
                    cls._wrap_item(
                        {**dict(item), "mapping_note": summary["mapping_note"]},
                        run_id=visuals_payload["run_id"],
                        paper_id=visuals_payload["paper_id"],
                        generated_at=visuals_payload["generated_at"],
                        source_paths=source_paths,
                        summary=summary,
                        route=route,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(visuals_payload.get("items", []), start=1)
        ]

    @classmethod
    def _block_index_rows(
        cls,
        text_payload: dict[str, Any],
        visuals_payload: dict[str, Any],
        *,
        prepared_markdown: str,
        phase0_gate: dict[str, Any],
        artifact_paths: list[str],
        chunk_summary: dict[str, Any],
    ) -> list[dict[str, Any]]:
        paragraphs_by_section: dict[str, list[str]] = {}
        for paragraph in text_payload.get("paragraphs", []):
            paragraphs_by_section.setdefault(
                str(paragraph.get("section_id") or ""), []
            ).append(str(paragraph.get("paragraph_id") or ""))
        tables_by_section: dict[str, list[str]] = {}
        for table in text_payload.get("tables", []):
            tables_by_section.setdefault(str(table.get("section_id") or ""), []).append(
                str(table.get("table_id") or "")
            )
        figures_by_section: dict[str, list[str]] = {}
        for figure in visuals_payload.get("items", []):
            figures_by_section.setdefault(
                str(figure.get("section_id") or ""), []
            ).append(str(figure.get("figure_id") or figure.get("image_id") or ""))
        rows = []
        rows.append(
            {
                "run_id": text_payload["run_id"],
                "paper_id": text_payload["paper_id"],
                "block_id": cls.PROJECTION_META_BLOCK_ID,
                "sort_order": 0,
                "payload": json.dumps(
                    {
                        "run_id": text_payload["run_id"],
                        "paper_id": text_payload["paper_id"],
                        "generated_at": text_payload["generated_at"],
                        "text_source_paths": dict(
                            text_payload.get("source_paths") or {}
                        ),
                        "visuals_source_paths": dict(
                            visuals_payload.get("source_paths") or {}
                        ),
                        "paper_meta": dict(text_payload.get("paper_meta") or {}),
                        "text_summary": dict(text_payload.get("summary") or {}),
                        "visuals_summary": dict(visuals_payload.get("summary") or {}),
                        "route": dict(visuals_payload.get("route") or {}),
                        "prepared_markdown": prepared_markdown,
                        "phase0_gate": phase0_gate,
                        "artifact_paths": artifact_paths,
                        "chunk_summary": chunk_summary,
                    },
                    ensure_ascii=False,
                ),
            }
        )
        for index, section in enumerate(text_payload.get("sections", []), start=1):
            section_id = str(section.get("section_id") or f"section:{index:04d}")
            rows.append(
                {
                    "run_id": text_payload["run_id"],
                    "paper_id": text_payload["paper_id"],
                    "block_id": section_id,
                    "sort_order": index,
                    "payload": json.dumps(
                        {
                            "section_id": section_id,
                            "paragraph_ids": paragraphs_by_section.get(section_id, []),
                            "table_ids": tables_by_section.get(section_id, []),
                            "figure_ids": figures_by_section.get(section_id, []),
                            "section_type": section.get("section_type"),
                            "heading": section.get("heading"),
                        },
                        ensure_ascii=False,
                    ),
                }
            )
        return rows

    @classmethod
    def _clean_text_rows(cls, text_payload: dict[str, Any]) -> list[dict[str, Any]]:
        source_paths = dict(text_payload.get("source_paths") or {})
        paper_meta = dict(text_payload.get("paper_meta") or {})
        summary = dict(text_payload.get("summary") or {})
        return [
            {
                "run_id": text_payload["run_id"],
                "paper_id": text_payload["paper_id"],
                "section_id": str(item.get("section_id") or f"section:{index:04d}"),
                "sort_order": int(item.get("order") or index),
                "payload": json.dumps(
                    cls._wrap_item(
                        dict(item),
                        run_id=text_payload["run_id"],
                        paper_id=text_payload["paper_id"],
                        generated_at=text_payload["generated_at"],
                        source_paths=source_paths,
                        paper_meta=paper_meta,
                        summary=summary,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(text_payload.get("sections", []), start=1)
        ]

    @classmethod
    def _clean_image_rows(cls, visuals_payload: dict[str, Any]) -> list[dict[str, Any]]:
        source_paths = dict(visuals_payload.get("source_paths") or {})
        route = dict(visuals_payload.get("route") or {})
        summary = dict(visuals_payload.get("summary") or {})
        return [
            {
                "run_id": visuals_payload["run_id"],
                "paper_id": visuals_payload["paper_id"],
                "image_id": str(
                    item.get("image_id")
                    or item.get("figure_id")
                    or f"image:{index:04d}"
                ),
                "sort_order": index,
                "payload": json.dumps(
                    cls._wrap_item(
                        dict(item),
                        run_id=visuals_payload["run_id"],
                        paper_id=visuals_payload["paper_id"],
                        generated_at=visuals_payload["generated_at"],
                        source_paths=source_paths,
                        summary=summary,
                        route=route,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(visuals_payload.get("items", []), start=1)
        ]

    @classmethod
    def _clean_table_rows(cls, text_payload: dict[str, Any]) -> list[dict[str, Any]]:
        source_paths = dict(text_payload.get("source_paths") or {})
        paper_meta = dict(text_payload.get("paper_meta") or {})
        summary = {"table_count": len(text_payload.get("tables", []))}
        return [
            {
                "run_id": text_payload["run_id"],
                "paper_id": text_payload["paper_id"],
                "table_id": str(item.get("table_id") or f"table:{index:04d}"),
                "sort_order": index,
                "payload": json.dumps(
                    cls._wrap_item(
                        dict(item),
                        run_id=text_payload["run_id"],
                        paper_id=text_payload["paper_id"],
                        generated_at=text_payload["generated_at"],
                        source_paths=source_paths,
                        paper_meta=paper_meta,
                        summary=summary,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(text_payload.get("tables", []), start=1)
        ]

    @classmethod
    def _fused_chunk_rows(
        cls,
        *,
        run_id: str,
        paper_id: str,
        generated_at: str,
        source_paths: dict[str, Any],
        chunk_payload: dict[str, Any],
    ) -> list[dict[str, Any]]:
        summary = dict(chunk_payload.get("summary") or {})
        return [
            {
                "run_id": run_id,
                "paper_id": paper_id,
                "chunk_id": str(item.get("chunk_id") or f"chunk:{index:04d}"),
                "sort_order": int(item.get("order") or index),
                "payload": json.dumps(
                    cls._wrap_item(
                        dict(item),
                        run_id=run_id,
                        paper_id=paper_id,
                        generated_at=generated_at,
                        source_paths=source_paths,
                        summary=summary,
                    ),
                    ensure_ascii=False,
                ),
            }
            for index, item in enumerate(chunk_payload.get("items", []), start=1)
        ]

    @classmethod
    def _replace_rows(
        cls,
        cursor,
        *,
        table_name: str,
        id_column: str,
        run_id: str,
        paper_id: str,
        rows: list[dict[str, Any]],
    ):
        cursor.execute(
            cls._delete_paper_rows_sql(table_name),
            {"run_id": run_id, "paper_id": paper_id},
        )
        if rows:
            cursor.executemany(cls._insert_row_sql(table_name, id_column), rows)

    @classmethod
    def store_phase0_paper(
        cls,
        connection,
        *,
        text_payload: dict[str, Any],
        visuals_payload: dict[str, Any],
        chunk_payload: dict[str, Any],
        prepared_markdown: str,
        phase0_gate: dict[str, Any],
        artifact_paths: list[str],
    ) -> None:
        run_id = str(text_payload.get("run_id") or visuals_payload.get("run_id") or "")
        paper_id = str(
            text_payload.get("paper_id") or visuals_payload.get("paper_id") or ""
        )
        generated_at = str(
            text_payload.get("generated_at")
            or visuals_payload.get("generated_at")
            or ""
        )
        source_paths = dict(text_payload.get("source_paths") or {})
        with connection.cursor() as cursor:
            cls._replace_rows(
                cursor,
                table_name="text_blocks",
                id_column="block_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._text_block_rows(text_payload),
            )
            cls._replace_rows(
                cursor,
                table_name="raw_tables",
                id_column="table_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._raw_table_rows(text_payload),
            )
            cls._replace_rows(
                cursor,
                table_name="raw_images",
                id_column="image_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._raw_image_rows(visuals_payload),
            )
            cls._replace_rows(
                cursor,
                table_name="block_index",
                id_column="block_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._block_index_rows(
                    text_payload,
                    visuals_payload,
                    prepared_markdown=prepared_markdown,
                    phase0_gate=phase0_gate,
                    artifact_paths=artifact_paths,
                    chunk_summary=dict(chunk_payload.get("summary") or {}),
                ),
            )
            cls._replace_rows(
                cursor,
                table_name="clean_texts",
                id_column="section_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._clean_text_rows(text_payload),
            )
            cls._replace_rows(
                cursor,
                table_name="clean_images",
                id_column="image_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._clean_image_rows(visuals_payload),
            )
            cls._replace_rows(
                cursor,
                table_name="clean_tables",
                id_column="table_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._clean_table_rows(text_payload),
            )
            cls._replace_rows(
                cursor,
                table_name="fused_chunks",
                id_column="chunk_id",
                run_id=run_id,
                paper_id=paper_id,
                rows=cls._fused_chunk_rows(
                    run_id=run_id,
                    paper_id=paper_id,
                    generated_at=generated_at,
                    source_paths=source_paths,
                    chunk_payload=chunk_payload,
                ),
            )

    @classmethod
    def _load_wrapped_items(
        cls,
        cursor,
        *,
        table_name: str,
        id_column: str,
        run_id: str,
        paper_id: str,
    ) -> list[dict[str, Any]]:
        cursor.execute(
            cls._load_rows_sql(table_name, id_column),
            {"run_id": run_id, "paper_id": paper_id},
        )
        return [cls._decode_jsonb_payload(row[2]) for row in cursor.fetchall()]

    @classmethod
    def load_phase0_projection(
        cls, connection, *, run_id: str, paper_id: str
    ) -> dict[str, Any] | None:
        with connection.cursor() as cursor:
            cursor.execute(
                cls._load_rows_sql("block_index", "block_id"),
                {"run_id": run_id, "paper_id": paper_id},
            )
            block_rows = cursor.fetchall()
            projection_row = next(
                (
                    row
                    for row in block_rows
                    if str(row[0]) == cls.PROJECTION_META_BLOCK_ID
                ),
                None,
            )
            if projection_row is None:
                return None
            projection_meta = cls._decode_jsonb_payload(projection_row[2])
            text_rows = cls._load_wrapped_items(
                cursor,
                table_name="text_blocks",
                id_column="block_id",
                run_id=run_id,
                paper_id=paper_id,
            )
            clean_text_rows = cls._load_wrapped_items(
                cursor,
                table_name="clean_texts",
                id_column="section_id",
                run_id=run_id,
                paper_id=paper_id,
            )
            clean_table_rows = cls._load_wrapped_items(
                cursor,
                table_name="clean_tables",
                id_column="table_id",
                run_id=run_id,
                paper_id=paper_id,
            )
            clean_image_rows = cls._load_wrapped_items(
                cursor,
                table_name="clean_images",
                id_column="image_id",
                run_id=run_id,
                paper_id=paper_id,
            )
            fused_chunk_rows = cls._load_wrapped_items(
                cursor,
                table_name="fused_chunks",
                id_column="chunk_id",
                run_id=run_id,
                paper_id=paper_id,
            )
        text_payload = {
            "run_id": run_id,
            "paper_id": paper_id,
            "phase": "phase0",
            "generated_at": str(projection_meta.get("generated_at") or ""),
            "source_paths": dict(projection_meta.get("text_source_paths") or {}),
            "paper_meta": dict(projection_meta.get("paper_meta") or {}),
            "paragraphs": [dict(item.get("item") or {}) for item in text_rows],
            "sections": [dict(item.get("item") or {}) for item in clean_text_rows],
            "tables": [dict(item.get("item") or {}) for item in clean_table_rows],
            "summary": dict(projection_meta.get("text_summary") or {}),
        }
        visuals_payload = {
            "run_id": run_id,
            "paper_id": paper_id,
            "phase": "phase0",
            "generated_at": str(projection_meta.get("generated_at") or ""),
            "source_paths": dict(projection_meta.get("visuals_source_paths") or {}),
            "route": dict(projection_meta.get("route") or {}),
            "items": [dict(item.get("item") or {}) for item in clean_image_rows],
            "summary": dict(projection_meta.get("visuals_summary") or {}),
        }
        chunk_payload = {
            "run_id": run_id,
            "paper_id": paper_id,
            "phase": "phase0",
            "generated_at": str(projection_meta.get("generated_at") or ""),
            "items": [dict(item.get("item") or {}) for item in fused_chunk_rows],
            "summary": dict(projection_meta.get("chunk_summary") or {}),
        }
        return {
            "text_payload": text_payload,
            "visuals_payload": visuals_payload,
            "prepared_markdown": str(projection_meta.get("prepared_markdown") or ""),
            "phase0_gate": dict(projection_meta.get("phase0_gate") or {}),
            "artifact_paths": [
                str(item) for item in (projection_meta.get("artifact_paths") or [])
            ],
            "chunk_payload": chunk_payload,
        }

    @classmethod
    def count_rows_by_table(cls, connection, *, run_id: str) -> dict[str, int]:
        result: dict[str, int] = {}
        with connection.cursor() as cursor:
            for table in (
                "text_blocks",
                "raw_tables",
                "raw_images",
                "block_index",
                "clean_texts",
                "clean_images",
                "clean_tables",
                "fused_chunks",
            ):
                cursor.execute(cls._count_rows_sql(table), {"run_id": run_id})
                row = cursor.fetchone()
                result[table] = int(row[0]) if row else 0
        return result
