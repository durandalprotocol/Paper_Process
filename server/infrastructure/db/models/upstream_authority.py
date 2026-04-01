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
        ),
        TableSpec(
            "paper_contents_content_acquisition",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("source_basis", "TEXT", True),
                ColumnSpec("fetch_status", "TEXT", True),
            ),
        ),
        TableSpec(
            "plugin_prepared_assets_asset_normalization",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("parse_reuse_candidate", "BOOLEAN", True),
            ),
        ),
        TableSpec(
            "plugin_preprocess_jobs_asset_normalization",
            (
                ColumnSpec("preprocess_job_id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("inspection_status", "TEXT", True),
            ),
        ),
        TableSpec(
            "parse_input_manifests_asset_normalization",
            (
                ColumnSpec("input_manifest_id", "UUID", True),
                ColumnSpec("run_id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("manifest_payload", "JSONB", True),
            ),
        ),
        TableSpec(
            "paper_parses_mineru_structured_extraction",
            (
                ColumnSpec("id", "UUID", True),
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("parse_provider", "TEXT", True),
                ColumnSpec("workspace_ref", "TEXT", True),
            ),
        ),
        TableSpec(
            "parse_bundles_mineru_structured_extraction",
            (
                ColumnSpec("paper_id", "UUID", True),
                ColumnSpec("parse_provider", "TEXT", True),
                ColumnSpec("workspace_path", "TEXT", True),
                ColumnSpec("files", "TEXT[]", True),
            ),
        ),
    )


def table_names() -> list[str]:
    from server.infrastructure.db.models.structured_preprocess import (
        structured_preprocess_table_names,
    )

    return [
        item.name for item in upstream_table_specs()
    ] + structured_preprocess_table_names()
