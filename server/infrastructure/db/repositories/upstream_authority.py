from __future__ import annotations

import json
from typing import Any

from server.core.db_runtime import connect_database
from server.domain.models.upstream import (
    PaperContentsContentAcquisitionRecord,
    PaperParsesMineruStructuredExtractionRecord,
    PapersPaperRetrievalRecord,
    ParseBundlesMineruStructuredExtractionRecord,
    ParseInputManifestsAssetNormalizationRecord,
    PluginPreparedAssetsAssetNormalizationRecord,
    PluginPreprocessJobsAssetNormalizationRecord,
    RunPaperLinksPaperRetrievalRecord,
    StructuredPreprocessAuthoritySource,
)


def _json_dump(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _resolve_structured_preprocess_authority_source(
    *,
    parse_row: dict[str, object] | None,
    bundle_row: dict[str, object] | None,
) -> StructuredPreprocessAuthoritySource | None:
    if not isinstance(parse_row, dict) or not isinstance(bundle_row, dict):
        return None
    if not bool(parse_row.get("parse_structured_ready")):
        return None
    if not bool(bundle_row.get("parse_structured_ready")):
        return None
    parse_workspace_path = str(parse_row.get("workspace_path") or "")
    bundle_workspace_path = str(bundle_row.get("workspace_path") or "")
    if not parse_workspace_path or parse_workspace_path != bundle_workspace_path:
        return None
    parse_bundle_root = str(parse_row.get("bundle_root") or "")
    bundle_root = str(bundle_row.get("bundle_root") or "")
    if not bundle_root or parse_bundle_root != bundle_root:
        return None
    files = bundle_row.get("files")
    structured_files = bundle_row.get("structured_files")
    if not isinstance(files, list) or not isinstance(structured_files, dict):
        return None
    return StructuredPreprocessAuthoritySource(
        paper_id=str(bundle_row.get("paper_id") or parse_row.get("paper_id") or ""),
        parse_provider=str(
            bundle_row.get("parse_provider")
            or parse_row.get("parse_provider")
            or "mineru"
        ),
        parse_task_id=str(
            bundle_row.get("parse_task_id") or parse_row.get("parse_task_id") or ""
        )
        or None,
        parse_batch_id=str(
            bundle_row.get("parse_batch_id") or parse_row.get("parse_batch_id") or ""
        )
        or None,
        parse_markdown_ready=bool(bundle_row.get("parse_markdown_ready")),
        parse_structured_ready=True,
        bundle_root=bundle_root,
        result_zip_path=str(
            bundle_row.get("result_zip_path") or parse_row.get("result_zip_path") or ""
        )
        or None,
        workspace_path=bundle_workspace_path,
        files=[str(item) for item in files],
        structured_files=dict(structured_files),
        image_count=int(bundle_row.get("image_count") or 0),
        table_object_count=int(bundle_row.get("table_object_count") or 0),
        block_object_count=int(bundle_row.get("block_object_count") or 0),
    )


class InMemoryUpstreamAuthorityRepository:
    def __init__(self) -> None:
        self._papers: dict[str, dict[str, Any]] = {}
        self._run_paper_links: dict[tuple[str, str], dict[str, Any]] = {}
        self._paper_contents: dict[str, dict[str, Any]] = {}
        self._prepared_assets: dict[tuple[str, str], dict[str, Any]] = {}
        self._preprocess_jobs: dict[tuple[str, str], dict[str, Any]] = {}
        self._input_manifests: dict[tuple[str, str], dict[str, Any]] = {}
        self._paper_parses: dict[str, dict[str, Any]] = {}
        self._parse_bundles: dict[str, dict[str, Any]] = {}

    def upsert_papers_paper_retrieval(self, record: PapersPaperRetrievalRecord) -> None:
        self._papers[record.paper_id] = record.to_dict()

    def find_paper_by_canonical_key(
        self, canonical_key: str
    ) -> dict[str, object] | None:
        for payload in self._papers.values():
            if payload.get("canonical_key") == canonical_key:
                return dict(payload)
        return None

    def upsert_run_paper_links_paper_retrieval(
        self, record: RunPaperLinksPaperRetrievalRecord
    ) -> None:
        self._run_paper_links[(record.run_id, record.paper_id)] = record.to_dict()

    def prune_run_paper_links_paper_retrieval(
        self, *, run_id: str, paper_ids: list[str]
    ) -> None:
        allowed_paper_ids = {str(paper_id) for paper_id in paper_ids}
        stale_keys = [
            key
            for key in self._run_paper_links
            if key[0] == run_id and key[1] not in allowed_paper_ids
        ]
        for key in stale_keys:
            self._run_paper_links.pop(key, None)

    def upsert_paper_contents_content_acquisition(
        self, record: PaperContentsContentAcquisitionRecord
    ) -> None:
        self._paper_contents[record.paper_id] = record.to_dict()

    def get_paper_contents_content_acquisition(
        self, *, paper_id: str
    ) -> dict[str, object] | None:
        payload = self._paper_contents.get(paper_id)
        return dict(payload) if payload else None

    def upsert_plugin_prepared_assets_asset_normalization(
        self, record: PluginPreparedAssetsAssetNormalizationRecord
    ) -> None:
        self._prepared_assets[(record.run_id, record.paper_id)] = record.to_dict()

    def get_plugin_prepared_assets_asset_normalization(
        self, *, run_id: str, paper_id: str
    ) -> dict[str, object] | None:
        payload = self._prepared_assets.get((run_id, paper_id))
        return dict(payload) if payload else None

    def upsert_plugin_preprocess_jobs_asset_normalization(
        self, record: PluginPreprocessJobsAssetNormalizationRecord
    ) -> None:
        self._preprocess_jobs[record.business_key] = record.to_dict()

    def upsert_parse_input_manifests_asset_normalization(
        self, record: ParseInputManifestsAssetNormalizationRecord
    ) -> None:
        self._input_manifests[(record.run_id, record.paper_id)] = record.to_dict()

    def get_parse_input_manifests_asset_normalization(
        self, *, run_id: str, paper_id: str
    ) -> dict[str, object] | None:
        payload = self._input_manifests.get((run_id, paper_id))
        return dict(payload) if payload else None

    def get_paper_parses_mineru_structured_extraction(
        self, *, paper_id: str
    ) -> dict[str, object] | None:
        payload = self._paper_parses.get(paper_id)
        return dict(payload) if payload else None

    def get_parse_bundles_mineru_structured_extraction(
        self, *, paper_id: str
    ) -> dict[str, object] | None:
        payload = self._parse_bundles.get(paper_id)
        return dict(payload) if payload else None

    def resolve_structured_preprocess_authority_source(
        self, *, paper_id: str
    ) -> StructuredPreprocessAuthoritySource | None:
        return _resolve_structured_preprocess_authority_source(
            parse_row=self.get_paper_parses_mineru_structured_extraction(
                paper_id=paper_id
            ),
            bundle_row=self.get_parse_bundles_mineru_structured_extraction(
                paper_id=paper_id
            ),
        )

    def upsert_paper_parses_mineru_structured_extraction(
        self, record: PaperParsesMineruStructuredExtractionRecord
    ) -> None:
        self._paper_parses[record.paper_id] = record.to_dict()

    def upsert_parse_bundles_mineru_structured_extraction(
        self, record: ParseBundlesMineruStructuredExtractionRecord
    ) -> None:
        self._parse_bundles[record.paper_id] = record.to_dict()

    def update_run_paper_link_parse_status(
        self, *, run_id: str, paper_id: str, parse_status: str
    ) -> None:
        key = (run_id, paper_id)
        current = dict(self._run_paper_links.get(key) or {})
        if not current:
            return
        current["parse_status"] = parse_status
        self._run_paper_links[key] = current

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        return {
            "papers_paper_retrieval": list(self._papers.values()),
            "run_paper_links_paper_retrieval": list(self._run_paper_links.values()),
            "paper_contents_content_acquisition": list(self._paper_contents.values()),
            "plugin_prepared_assets_asset_normalization": list(
                self._prepared_assets.values()
            ),
            "plugin_preprocess_jobs_asset_normalization": list(
                self._preprocess_jobs.values()
            ),
            "parse_input_manifests_asset_normalization": list(
                self._input_manifests.values()
            ),
            "paper_parses_mineru_structured_extraction": list(
                self._paper_parses.values()
            ),
            "parse_bundles_mineru_structured_extraction": list(
                self._parse_bundles.values()
            ),
        }


class PostgresUpstreamAuthorityRepository:
    def find_paper_by_canonical_key(
        self, canonical_key: str
    ) -> dict[str, object] | None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT row_to_json(t)
                FROM papers_paper_retrieval AS t
                WHERE canonical_key = %s
                """,
                (canonical_key,),
            )
            row = cursor.fetchone()
        return dict(row[0]) if row and row[0] else None

    def upsert_papers_paper_retrieval(self, record: PapersPaperRetrievalRecord) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO papers_paper_retrieval (
                    paper_id, pmid, pmcid, doi, title, abstract, journal,
                    publication_date, canonical_key, dedup_hash, metadata_status,
                    created_at, updated_at
                ) VALUES (
                    %s::uuid, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s::timestamptz, %s::timestamptz
                )
                ON CONFLICT (paper_id) DO UPDATE SET
                    pmid = EXCLUDED.pmid,
                    pmcid = EXCLUDED.pmcid,
                    doi = EXCLUDED.doi,
                    title = EXCLUDED.title,
                    abstract = EXCLUDED.abstract,
                    journal = EXCLUDED.journal,
                    publication_date = EXCLUDED.publication_date,
                    canonical_key = EXCLUDED.canonical_key,
                    dedup_hash = EXCLUDED.dedup_hash,
                    metadata_status = EXCLUDED.metadata_status,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    payload["paper_id"],
                    payload["pmid"],
                    payload["pmcid"],
                    payload["doi"],
                    payload["title"],
                    payload["abstract"],
                    payload["journal"],
                    payload["publication_date"],
                    payload["canonical_key"],
                    payload["dedup_hash"],
                    payload["metadata_status"],
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
            connection.commit()

    def upsert_run_paper_links_paper_retrieval(
        self, record: RunPaperLinksPaperRetrievalRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO run_paper_links_paper_retrieval (
                    id, run_id, paper_id, source, source_id, retrieval_rank,
                    selection_status, source_basis, content_status, parse_status,
                    extraction_status, score_snapshot, asset_reuse_status,
                    created_at, updated_at
                ) VALUES (
                    %s::uuid, %s::uuid, %s::uuid, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s::jsonb, %s,
                    %s::timestamptz, %s::timestamptz
                )
                ON CONFLICT (run_id, paper_id) DO UPDATE SET
                    source = EXCLUDED.source,
                    source_id = EXCLUDED.source_id,
                    retrieval_rank = EXCLUDED.retrieval_rank,
                    selection_status = EXCLUDED.selection_status,
                    source_basis = EXCLUDED.source_basis,
                    content_status = EXCLUDED.content_status,
                    parse_status = EXCLUDED.parse_status,
                    extraction_status = EXCLUDED.extraction_status,
                    score_snapshot = EXCLUDED.score_snapshot,
                    asset_reuse_status = EXCLUDED.asset_reuse_status,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    payload["id"],
                    payload["run_id"],
                    payload["paper_id"],
                    payload["source"],
                    payload["source_id"],
                    payload["retrieval_rank"],
                    payload["selection_status"],
                    payload["source_basis"],
                    payload["content_status"],
                    payload["parse_status"],
                    payload["extraction_status"],
                    _json_dump(payload["score_snapshot"]),
                    payload["asset_reuse_status"],
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
            connection.commit()

    def prune_run_paper_links_paper_retrieval(
        self, *, run_id: str, paper_ids: list[str]
    ) -> None:
        allowed_paper_ids = [str(paper_id) for paper_id in paper_ids if str(paper_id)]
        with connect_database() as connection, connection.cursor() as cursor:
            if allowed_paper_ids:
                cursor.execute(
                    """
                    DELETE FROM run_paper_links_paper_retrieval
                    WHERE run_id = %s::uuid
                      AND NOT (paper_id = ANY(%s::uuid[]))
                    """,
                    (run_id, allowed_paper_ids),
                )
            else:
                cursor.execute(
                    "DELETE FROM run_paper_links_paper_retrieval WHERE run_id = %s::uuid",
                    (run_id,),
                )
            connection.commit()

    def upsert_paper_contents_content_acquisition(
        self, record: PaperContentsContentAcquisitionRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO paper_contents_content_acquisition (
                    id, paper_id, source_basis, abstract_text, oa_url,
                    pdf_object_key, xml_object_key, fetch_status, provider,
                    provider_payload_ref, created_at, updated_at
                ) VALUES (
                    %s::uuid, %s::uuid, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s::jsonb, %s::timestamptz, %s::timestamptz
                )
                ON CONFLICT (paper_id) DO UPDATE SET
                    source_basis = EXCLUDED.source_basis,
                    abstract_text = EXCLUDED.abstract_text,
                    oa_url = EXCLUDED.oa_url,
                    pdf_object_key = EXCLUDED.pdf_object_key,
                    xml_object_key = EXCLUDED.xml_object_key,
                    fetch_status = EXCLUDED.fetch_status,
                    provider = EXCLUDED.provider,
                    provider_payload_ref = EXCLUDED.provider_payload_ref,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    payload["id"],
                    payload["paper_id"],
                    payload["source_basis"],
                    payload["abstract_text"],
                    payload["oa_url"],
                    payload["pdf_object_key"],
                    payload["xml_object_key"],
                    payload["fetch_status"],
                    payload["provider"],
                    _json_dump(payload["provider_payload_ref"]),
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
            connection.commit()

    def get_paper_contents_content_acquisition(
        self, *, paper_id: str
    ) -> dict[str, object] | None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT row_to_json(t)
                FROM paper_contents_content_acquisition AS t
                WHERE paper_id = %s::uuid
                """,
                (paper_id,),
            )
            row = cursor.fetchone()
        return dict(row[0]) if row and row[0] else None

    def upsert_plugin_prepared_assets_asset_normalization(
        self, record: PluginPreparedAssetsAssetNormalizationRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO plugin_prepared_assets_asset_normalization (
                    id, run_id, paper_id, normalized_pdf_path, normalized_asset_root,
                    pdf_ready, parse_reuse_candidate, reuse_decision, preprocess_flags,
                    issue_flags, input_manifest, created_at, updated_at
                ) VALUES (
                    %s::uuid, %s::uuid, %s::uuid, %s, %s,
                    %s, %s, %s, %s::jsonb,
                    %s::jsonb, %s::jsonb, %s::timestamptz, %s::timestamptz
                )
                ON CONFLICT (run_id, paper_id) DO UPDATE SET
                    normalized_pdf_path = EXCLUDED.normalized_pdf_path,
                    normalized_asset_root = EXCLUDED.normalized_asset_root,
                    pdf_ready = EXCLUDED.pdf_ready,
                    parse_reuse_candidate = EXCLUDED.parse_reuse_candidate,
                    reuse_decision = EXCLUDED.reuse_decision,
                    preprocess_flags = EXCLUDED.preprocess_flags,
                    issue_flags = EXCLUDED.issue_flags,
                    input_manifest = EXCLUDED.input_manifest,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    payload["id"],
                    payload["run_id"],
                    payload["paper_id"],
                    payload["normalized_pdf_path"],
                    payload["normalized_asset_root"],
                    payload["pdf_ready"],
                    payload["parse_reuse_candidate"],
                    payload["reuse_decision"],
                    _json_dump(payload["preprocess_flags"]),
                    _json_dump(payload["issue_flags"]),
                    _json_dump(payload["input_manifest"]),
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
            connection.commit()

    def get_plugin_prepared_assets_asset_normalization(
        self, *, run_id: str, paper_id: str
    ) -> dict[str, object] | None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT row_to_json(t)
                FROM plugin_prepared_assets_asset_normalization AS t
                WHERE run_id = %s::uuid AND paper_id = %s::uuid
                """,
                (run_id, paper_id),
            )
            row = cursor.fetchone()
        return dict(row[0]) if row and row[0] else None

    def upsert_plugin_preprocess_jobs_asset_normalization(
        self, record: PluginPreprocessJobsAssetNormalizationRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO plugin_preprocess_jobs_asset_normalization (
                    preprocess_job_id, run_id, paper_id, inspection_status,
                    reuse_decision, issue_flags, notes, completed_at
                ) VALUES (
                    %s::uuid, %s::uuid, %s::uuid, %s,
                    %s, %s::jsonb, %s, %s::timestamptz
                )
                ON CONFLICT (run_id, paper_id) DO UPDATE SET
                    preprocess_job_id = EXCLUDED.preprocess_job_id,
                    inspection_status = EXCLUDED.inspection_status,
                    reuse_decision = EXCLUDED.reuse_decision,
                    issue_flags = EXCLUDED.issue_flags,
                    notes = EXCLUDED.notes,
                    completed_at = EXCLUDED.completed_at
                """,
                (
                    payload["preprocess_job_id"],
                    payload["run_id"],
                    payload["paper_id"],
                    payload["inspection_status"],
                    payload["reuse_decision"],
                    _json_dump(payload["issue_flags"]),
                    payload["notes"],
                    payload["completed_at"],
                ),
            )
            connection.commit()

    def upsert_parse_input_manifests_asset_normalization(
        self, record: ParseInputManifestsAssetNormalizationRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO parse_input_manifests_asset_normalization (
                    input_manifest_id, run_id, paper_id, normalized_pdf_path,
                    normalized_asset_root, parse_reuse_candidate, manifest_payload,
                    created_at, updated_at
                ) VALUES (
                    %s::uuid, %s::uuid, %s::uuid, %s,
                    %s, %s, %s::jsonb,
                    %s::timestamptz, %s::timestamptz
                )
                ON CONFLICT (run_id, paper_id) DO UPDATE SET
                    normalized_pdf_path = EXCLUDED.normalized_pdf_path,
                    normalized_asset_root = EXCLUDED.normalized_asset_root,
                    parse_reuse_candidate = EXCLUDED.parse_reuse_candidate,
                    manifest_payload = EXCLUDED.manifest_payload,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    payload["input_manifest_id"],
                    payload["run_id"],
                    payload["paper_id"],
                    payload["normalized_pdf_path"],
                    payload["normalized_asset_root"],
                    payload["parse_reuse_candidate"],
                    _json_dump(payload["manifest_payload"]),
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
            connection.commit()

    def get_parse_input_manifests_asset_normalization(
        self, *, run_id: str, paper_id: str
    ) -> dict[str, object] | None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT row_to_json(t)
                FROM parse_input_manifests_asset_normalization AS t
                WHERE run_id = %s::uuid AND paper_id = %s::uuid
                """,
                (run_id, paper_id),
            )
            row = cursor.fetchone()
        return dict(row[0]) if row and row[0] else None

    def get_paper_parses_mineru_structured_extraction(
        self, *, paper_id: str
    ) -> dict[str, object] | None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT row_to_json(t)
                FROM paper_parses_mineru_structured_extraction AS t
                WHERE paper_id = %s::uuid
                """,
                (paper_id,),
            )
            row = cursor.fetchone()
        return dict(row[0]) if row and row[0] else None

    def get_parse_bundles_mineru_structured_extraction(
        self, *, paper_id: str
    ) -> dict[str, object] | None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT row_to_json(t)
                FROM parse_bundles_mineru_structured_extraction AS t
                WHERE paper_id = %s::uuid
                """,
                (paper_id,),
            )
            row = cursor.fetchone()
        return dict(row[0]) if row and row[0] else None

    def resolve_structured_preprocess_authority_source(
        self, *, paper_id: str
    ) -> StructuredPreprocessAuthoritySource | None:
        return _resolve_structured_preprocess_authority_source(
            parse_row=self.get_paper_parses_mineru_structured_extraction(
                paper_id=paper_id
            ),
            bundle_row=self.get_parse_bundles_mineru_structured_extraction(
                paper_id=paper_id
            ),
        )

    def upsert_paper_parses_mineru_structured_extraction(
        self, record: PaperParsesMineruStructuredExtractionRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO paper_parses_mineru_structured_extraction (
                    id, paper_id, parse_provider, parse_task_id, parse_batch_id,
                    parse_markdown_ready, parse_structured_ready, bundle_root,
                    result_zip_path, workspace_path, files, structured_files,
                    created_at, updated_at
                ) VALUES (
                    %s::uuid, %s::uuid, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s::jsonb,
                    %s::timestamptz, %s::timestamptz
                )
                ON CONFLICT (paper_id) DO UPDATE SET
                    parse_provider = EXCLUDED.parse_provider,
                    parse_task_id = EXCLUDED.parse_task_id,
                    parse_batch_id = EXCLUDED.parse_batch_id,
                    parse_markdown_ready = EXCLUDED.parse_markdown_ready,
                    parse_structured_ready = EXCLUDED.parse_structured_ready,
                    bundle_root = EXCLUDED.bundle_root,
                    result_zip_path = EXCLUDED.result_zip_path,
                    workspace_path = EXCLUDED.workspace_path,
                    files = EXCLUDED.files,
                    structured_files = EXCLUDED.structured_files,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    payload["id"],
                    payload["paper_id"],
                    payload["parse_provider"],
                    payload["parse_task_id"],
                    payload["parse_batch_id"],
                    payload["parse_markdown_ready"],
                    payload["parse_structured_ready"],
                    payload["bundle_root"],
                    payload["result_zip_path"],
                    payload["workspace_path"],
                    payload["files"],
                    _json_dump(payload["structured_files"]),
                    payload["created_at"],
                    payload["updated_at"],
                ),
            )
            connection.commit()

    def upsert_parse_bundles_mineru_structured_extraction(
        self, record: ParseBundlesMineruStructuredExtractionRecord
    ) -> None:
        payload = record.to_dict()
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO parse_bundles_mineru_structured_extraction (
                    paper_id, parse_provider, parse_task_id, parse_batch_id,
                    parse_markdown_ready, parse_structured_ready, bundle_root,
                    result_zip_path, workspace_path, files, structured_files, image_count,
                    table_object_count, block_object_count
                ) VALUES (
                    %s::uuid, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s::jsonb, %s,
                    %s, %s
                )
                ON CONFLICT (paper_id) DO UPDATE SET
                    parse_provider = EXCLUDED.parse_provider,
                    parse_task_id = EXCLUDED.parse_task_id,
                    parse_batch_id = EXCLUDED.parse_batch_id,
                    parse_markdown_ready = EXCLUDED.parse_markdown_ready,
                    parse_structured_ready = EXCLUDED.parse_structured_ready,
                    bundle_root = EXCLUDED.bundle_root,
                    result_zip_path = EXCLUDED.result_zip_path,
                    workspace_path = EXCLUDED.workspace_path,
                    files = EXCLUDED.files,
                    structured_files = EXCLUDED.structured_files,
                    image_count = EXCLUDED.image_count,
                    table_object_count = EXCLUDED.table_object_count,
                    block_object_count = EXCLUDED.block_object_count
                """,
                (
                    payload["paper_id"],
                    payload["parse_provider"],
                    payload["parse_task_id"],
                    payload["parse_batch_id"],
                    payload["parse_markdown_ready"],
                    payload["parse_structured_ready"],
                    payload["bundle_root"],
                    payload["result_zip_path"],
                    payload["workspace_path"],
                    payload["files"],
                    _json_dump(payload["structured_files"]),
                    payload["image_count"],
                    payload["table_object_count"],
                    payload["block_object_count"],
                ),
            )
            connection.commit()

    def update_run_paper_link_parse_status(
        self, *, run_id: str, paper_id: str, parse_status: str
    ) -> None:
        with connect_database() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE run_paper_links_paper_retrieval
                SET parse_status = %s, updated_at = NOW()
                WHERE run_id = %s::uuid AND paper_id = %s::uuid
                """,
                (parse_status, run_id, paper_id),
            )
            connection.commit()

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        table_names = [
            "papers_paper_retrieval",
            "run_paper_links_paper_retrieval",
            "paper_contents_content_acquisition",
            "plugin_prepared_assets_asset_normalization",
            "plugin_preprocess_jobs_asset_normalization",
            "parse_input_manifests_asset_normalization",
            "paper_parses_mineru_structured_extraction",
            "parse_bundles_mineru_structured_extraction",
        ]
        snapshot: dict[str, list[dict[str, Any]]] = {}
        with connect_database() as connection, connection.cursor() as cursor:
            for table_name in table_names:
                cursor.execute(f"SELECT row_to_json(t) FROM {table_name} AS t")
                snapshot[table_name] = [dict(row[0]) for row in cursor.fetchall()]
        return snapshot
