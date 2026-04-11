from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ColumnSpec:
    name: str
    db_type: str
    required: bool = False


@dataclass(frozen=True)
class TableSpec:
    name: str
    columns: tuple[ColumnSpec, ...]
    unique_keys: tuple[tuple[str, ...], ...] = ()


def upstream_table_specs() -> tuple[TableSpec, ...]:
    return (
        TableSpec(
            "papers_paper_retrieval",
            (
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("canonical_key", "TEXT", True),
                ColumnSpec("title", "TEXT", True),
                ColumnSpec("metadata_status", "TEXT", True),
            ),
            unique_keys=(("paper_id",), ("canonical_key",)),
        ),
        TableSpec(
            "run_paper_links_paper_retrieval",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("selection_status", "TEXT", True),
                ColumnSpec("parse_status", "TEXT", True),
            ),
            unique_keys=(("id",), ("run_id", "paper_id")),
        ),
        TableSpec(
            "paper_contents_content_acquisition",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("source_basis", "TEXT", True),
                ColumnSpec("fetch_status", "TEXT", True),
            ),
            unique_keys=(("id",), ("paper_id",)),
        ),
        TableSpec(
            "plugin_prepared_assets_asset_normalization",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("parse_reuse_candidate", "BOOLEAN", True),
            ),
            unique_keys=(("id",), ("run_id", "paper_id")),
        ),
        TableSpec(
            "plugin_preprocess_jobs_asset_normalization",
            (
                ColumnSpec("preprocess_job_id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("inspection_status", "TEXT", True),
            ),
            unique_keys=(("preprocess_job_id",), ("run_id", "paper_id")),
        ),
        TableSpec(
            "parse_input_manifests_asset_normalization",
            (
                ColumnSpec("input_manifest_id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("manifest_payload", "JSONB", True),
            ),
            unique_keys=(("input_manifest_id",), ("run_id", "paper_id")),
        ),
        TableSpec(
            "paper_parses_mineru_structured_extraction",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("parse_provider", "TEXT", True),
                ColumnSpec("parse_task_id", "TEXT", False),
                ColumnSpec("parse_batch_id", "TEXT", False),
                ColumnSpec("parse_markdown_ready", "BOOLEAN", True),
                ColumnSpec("parse_structured_ready", "BOOLEAN", True),
                ColumnSpec("bundle_root", "TEXT", True),
                ColumnSpec("result_zip_path", "TEXT", False),
                ColumnSpec("workspace_path", "TEXT", True),
                ColumnSpec("files", "TEXT[]", True),
                ColumnSpec("structured_files", "JSONB", True),
            ),
            unique_keys=(("id",), ("paper_id",)),
        ),
        TableSpec(
            "parse_bundles_mineru_structured_extraction",
            (
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("parse_provider", "TEXT", True),
                ColumnSpec("parse_task_id", "TEXT", False),
                ColumnSpec("parse_batch_id", "TEXT", False),
                ColumnSpec("parse_markdown_ready", "BOOLEAN", True),
                ColumnSpec("parse_structured_ready", "BOOLEAN", True),
                ColumnSpec("bundle_root", "TEXT", True),
                ColumnSpec("result_zip_path", "TEXT", False),
                ColumnSpec("workspace_path", "TEXT", True),
                ColumnSpec("files", "TEXT[]", True),
                ColumnSpec("structured_files", "JSONB", True),
                ColumnSpec("image_count", "INTEGER", False),
                ColumnSpec("table_object_count", "INTEGER", False),
                ColumnSpec("block_object_count", "INTEGER", False),
            ),
            unique_keys=(("paper_id",),),
        ),
    )


def table_names() -> list[str]:
    from server.infrastructure.db.models.structured_preprocess import (
        structured_preprocess_table_names,
    )

    return [
        item.name for item in upstream_table_specs()
    ] + structured_preprocess_table_names()
