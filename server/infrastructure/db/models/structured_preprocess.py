from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StructuredTableSpec:
    name: str
    primary_key: str
    columns: tuple[str, ...]
    jsonb_columns: frozenset[str] = frozenset()
    timestamptz_columns: frozenset[str] = frozenset()
    uuid_columns: frozenset[str] = frozenset()


def structured_preprocess_table_specs() -> tuple[StructuredTableSpec, ...]:
    return (
        StructuredTableSpec(
            "text_blocks_physical_splitting",
            "block_id",
            (
                "block_id",
                "run_id",
                "paper_id",
                "block_index",
                "raw_text",
                "char_start",
                "char_end",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"block_id", "run_id", "paper_id"}),
        ),
        StructuredTableSpec(
            "raw_tables_physical_splitting",
            "raw_table_id",
            (
                "raw_table_id",
                "run_id",
                "paper_id",
                "block_id",
                "table_index",
                "raw_html",
                "caption",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"raw_table_id", "run_id", "paper_id", "block_id"}),
        ),
        StructuredTableSpec(
            "raw_images_physical_splitting",
            "raw_image_id",
            (
                "raw_image_id",
                "run_id",
                "paper_id",
                "block_id",
                "image_index",
                "file_path",
                "caption",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"raw_image_id", "run_id", "paper_id", "block_id"}),
        ),
        StructuredTableSpec(
            "block_index_physical_splitting",
            "id",
            (
                "id",
                "run_id",
                "paper_id",
                "block_id",
                "ref_type",
                "ref_id",
                "position",
                "payload",
                "created_at",
            ),
            jsonb_columns=frozenset({"payload"}),
            timestamptz_columns=frozenset({"created_at"}),
            uuid_columns=frozenset({"id", "run_id", "paper_id", "block_id", "ref_id"}),
        ),
        StructuredTableSpec(
            "clean_texts_text_cleaning",
            "clean_text_id",
            (
                "clean_text_id",
                "run_id",
                "paper_id",
                "block_id",
                "cleaned_text",
                "section_type",
                "priority",
                "analytical_value",
                "content_nature",
                "table_slots",
                "figure_slots",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"table_slots", "figure_slots", "payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"clean_text_id", "run_id", "paper_id", "block_id"}),
        ),
        StructuredTableSpec(
            "clean_tables_table_structuring",
            "clean_table_id",
            (
                "clean_table_id",
                "run_id",
                "paper_id",
                "raw_table_id",
                "table_type",
                "caption",
                "summary",
                "structured_data",
                "key_datapoints",
                "text_rendering",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"structured_data", "key_datapoints", "payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset(
                {"clean_table_id", "run_id", "paper_id", "raw_table_id"}
            ),
        ),
        StructuredTableSpec(
            "clean_images_image_understanding",
            "clean_image_id",
            (
                "clean_image_id",
                "run_id",
                "paper_id",
                "raw_image_id",
                "figure_type",
                "has_data",
                "description",
                "structured_data",
                "key_datapoints",
                "text_rendering",
                "extraction_confidence",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"structured_data", "key_datapoints", "payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset(
                {"clean_image_id", "run_id", "paper_id", "raw_image_id"}
            ),
        ),
        StructuredTableSpec(
            "fused_chunks_chunk_fusion",
            "chunk_id",
            (
                "chunk_id",
                "run_id",
                "paper_id",
                "block_id",
                "chunk_order",
                "chunk_type",
                "raw_text",
                "fused_text",
                "section_type",
                "priority",
                "analytical_value",
                "content_nature",
                "embedded_tables",
                "embedded_figures",
                "char_start",
                "char_end",
                "has_stats",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"embedded_tables", "embedded_figures", "payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"chunk_id", "run_id", "paper_id", "block_id"}),
        ),
        StructuredTableSpec(
            "cross_source_flags_cross_source_validation",
            "flag_id",
            (
                "flag_id",
                "run_id",
                "paper_id",
                "chunk_id",
                "data_point",
                "text_value",
                "table_value",
                "figure_value",
                "status",
                "note",
                "payload",
                "created_at",
            ),
            jsonb_columns=frozenset({"payload"}),
            timestamptz_columns=frozenset({"created_at"}),
            uuid_columns=frozenset({"flag_id", "run_id", "paper_id", "chunk_id"}),
        ),
    )


def structured_preprocess_table_names() -> list[str]:
    return [item.name for item in structured_preprocess_table_specs()]
