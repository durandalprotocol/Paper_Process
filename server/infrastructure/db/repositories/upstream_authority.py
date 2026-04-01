from __future__ import annotations

from dataclasses import asdict
from typing import Any

from server.domain.models.upstream import (
    PaperContentRecord,
    PaperParseRecord,
    PaperRecord,
    ParseBundleRecord,
    ParseInputManifestRecord,
    PluginPreparedAssetRecord,
    PluginPreprocessJobRecord,
    RunPaperLinkRecord,
)


class InMemoryUpstreamAuthorityRepository:
    def __init__(self) -> None:
        self._papers: dict[str, dict[str, Any]] = {}
        self._run_paper_links: dict[tuple[str, str], dict[str, Any]] = {}
        self._paper_contents: dict[str, dict[str, Any]] = {}
        self._prepared_assets: dict[tuple[str, str], dict[str, Any]] = {}
        self._preprocess_jobs: dict[str, dict[str, Any]] = {}
        self._input_manifests: dict[tuple[str, str], dict[str, Any]] = {}
        self._paper_parses: dict[str, dict[str, Any]] = {}
        self._parse_bundles: dict[str, dict[str, Any]] = {}

    def upsert_paper(self, record: PaperRecord) -> None:
        self._papers[record.paper_id] = record.to_dict()

    def upsert_run_paper_link(self, record: RunPaperLinkRecord) -> None:
        self._run_paper_links[(record.run_id, record.paper_id)] = record.to_dict()

    def upsert_paper_content(self, record: PaperContentRecord) -> None:
        self._paper_contents[record.paper_id] = record.to_dict()

    def upsert_plugin_prepared_asset(self, record: PluginPreparedAssetRecord) -> None:
        self._prepared_assets[(record.run_id, record.paper_id)] = record.to_dict()

    def upsert_plugin_preprocess_job(self, record: PluginPreprocessJobRecord) -> None:
        self._preprocess_jobs[record.preprocess_job_id] = record.to_dict()

    def upsert_parse_input_manifest(self, record: ParseInputManifestRecord) -> None:
        self._input_manifests[(record.run_id, record.paper_id)] = record.to_dict()

    def upsert_paper_parse(self, record: PaperParseRecord) -> None:
        self._paper_parses[record.paper_id] = record.to_dict()

    def upsert_parse_bundle(self, record: ParseBundleRecord) -> None:
        self._parse_bundles[record.paper_id] = record.to_dict()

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
