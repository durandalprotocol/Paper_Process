from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StructuredTableSpec:
    name: str
    primary_key: str
    columns: tuple[str, ...]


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
                "payload",
                "created_at",
                "updated_at",
            ),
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
                "payload",
                "created_at",
                "updated_at",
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
                "text_rendering",
                "extraction_confidence",
                "payload",
                "created_at",
                "updated_at",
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
                "fused_text",
                "section_type",
                "priority",
                "has_stats",
                "payload",
                "created_at",
                "updated_at",
            ),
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
                "status",
                "note",
                "payload",
                "created_at",
            ),
        ),
    )


def structured_preprocess_table_names() -> list[str]:
    return [item.name for item in structured_preprocess_table_specs()]
