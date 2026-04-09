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
    uuid_array_columns: frozenset[str] = frozenset()


def structured_preprocess_table_specs() -> tuple[StructuredTableSpec, ...]:
    return (
        StructuredTableSpec(
            "canonical_text_nodes_physical_splitting",
            "canonical_text_node_id",
            (
                "canonical_text_node_id",
                "run_id",
                "paper_id",
                "page_index",
                "node_order",
                "node_type",
                "raw_text",
                "bbox_norm",
                "line_spans",
                "source_refs",
                "linked_table_bundle_ids",
                "linked_image_bundle_ids",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"bbox_norm", "line_spans", "source_refs"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"canonical_text_node_id", "run_id", "paper_id"}),
            uuid_array_columns=frozenset(
                {"linked_table_bundle_ids", "linked_image_bundle_ids"}
            ),
        ),
        StructuredTableSpec(
            "canonical_table_bundles_physical_splitting",
            "canonical_table_bundle_id",
            (
                "canonical_table_bundle_id",
                "run_id",
                "paper_id",
                "page_index",
                "table_order",
                "raw_html",
                "caption_text",
                "footnote_text",
                "image_path",
                "bbox_norm",
                "source_refs",
                "linkage_status",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"bbox_norm", "source_refs"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"canonical_table_bundle_id", "run_id", "paper_id"}),
        ),
        StructuredTableSpec(
            "canonical_image_bundles_physical_splitting",
            "canonical_image_bundle_id",
            (
                "canonical_image_bundle_id",
                "run_id",
                "paper_id",
                "page_index",
                "image_order",
                "image_path",
                "caption_text",
                "footnote_text",
                "bbox_norm",
                "nearby_text_refs",
                "source_refs",
                "linkage_status",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"bbox_norm", "source_refs"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"canonical_image_bundle_id", "run_id", "paper_id"}),
            uuid_array_columns=frozenset({"nearby_text_refs"}),
        ),
        StructuredTableSpec(
            "block_index_physical_splitting",
            "id",
            (
                "id",
                "run_id",
                "paper_id",
                "ref_type",
                "ref_id",
                "position",
                "page_index",
                "bbox_norm",
                "source_refs",
                "payload",
                "created_at",
            ),
            jsonb_columns=frozenset({"bbox_norm", "source_refs", "payload"}),
            timestamptz_columns=frozenset({"created_at"}),
            uuid_columns=frozenset({"id", "run_id", "paper_id", "ref_id"}),
        ),
        StructuredTableSpec(
            "clean_texts_text_cleaning",
            "clean_text_id",
            (
                "clean_text_id",
                "run_id",
                "paper_id",
                "canonical_text_node_id",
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
            uuid_columns=frozenset(
                {"clean_text_id", "run_id", "paper_id", "canonical_text_node_id"}
            ),
        ),
        StructuredTableSpec(
            "clean_tables_table_structuring",
            "clean_table_id",
            (
                "clean_table_id",
                "run_id",
                "paper_id",
                "canonical_table_bundle_id",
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
                {"clean_table_id", "run_id", "paper_id", "canonical_table_bundle_id"}
            ),
        ),
        StructuredTableSpec(
            "clean_images_image_understanding",
            "clean_image_id",
            (
                "clean_image_id",
                "run_id",
                "paper_id",
                "canonical_image_bundle_id",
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
                {"clean_image_id", "run_id", "paper_id", "canonical_image_bundle_id"}
            ),
        ),
        StructuredTableSpec(
            "fused_chunks_chunk_fusion",
            "chunk_id",
            (
                "chunk_id",
                "run_id",
                "paper_id",
                "chunk_order",
                "chunk_type",
                "chunk_text",
                "section_type",
                "priority",
                "has_stats",
                "source_text_node_ids",
                "source_table_bundle_ids",
                "source_image_bundle_ids",
                "provenance_refs",
                "payload",
                "created_at",
                "updated_at",
            ),
            jsonb_columns=frozenset({"provenance_refs", "payload"}),
            timestamptz_columns=frozenset({"created_at", "updated_at"}),
            uuid_columns=frozenset({"chunk_id", "run_id", "paper_id"}),
            uuid_array_columns=frozenset(
                {
                    "source_text_node_ids",
                    "source_table_bundle_ids",
                    "source_image_bundle_ids",
                }
            ),
        ),
        StructuredTableSpec(
            "cross_source_flags_cross_source_validation",
            "flag_id",
            (
                "flag_id",
                "run_id",
                "paper_id",
                "chunk_ref",
                "text_node_refs",
                "table_bundle_refs",
                "image_bundle_refs",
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
            uuid_columns=frozenset({"flag_id", "run_id", "paper_id", "chunk_ref"}),
            uuid_array_columns=frozenset(
                {"text_node_refs", "table_bundle_refs", "image_bundle_refs"}
            ),
        ),
    )


def structured_preprocess_table_names() -> list[str]:
    return [item.name for item in structured_preprocess_table_specs()]
