from __future__ import annotations

from typing import Protocol

from server.domain.models.upstream import (
    PaperContentsContentAcquisitionRecord,
    PaperParsesMineruStructuredExtractionRecord,
    PapersPaperRetrievalRecord,
    ParseBundlesMineruStructuredExtractionRecord,
    ParseInputManifestsAssetNormalizationRecord,
    PluginPreparedAssetsAssetNormalizationRecord,
    PluginPreprocessJobsAssetNormalizationRecord,
    RunPaperLinksPaperRetrievalRecord,
)


class UpstreamAuthorityRepository(Protocol):
    def upsert_papers_paper_retrieval(
        self, record: PapersPaperRetrievalRecord
    ) -> None: ...

    def upsert_run_paper_links_paper_retrieval(
        self, record: RunPaperLinksPaperRetrievalRecord
    ) -> None: ...

    def prune_run_paper_links_paper_retrieval(
        self, *, run_id: str, paper_ids: list[str]
    ) -> None: ...

    def upsert_paper_contents_content_acquisition(
        self, record: PaperContentsContentAcquisitionRecord
    ) -> None: ...

    def get_paper_contents_content_acquisition(
        self, *, paper_id: str
    ) -> dict[str, object] | None: ...

    def upsert_plugin_prepared_assets_asset_normalization(
        self, record: PluginPreparedAssetsAssetNormalizationRecord
    ) -> None: ...

    def get_plugin_prepared_assets_asset_normalization(
        self, *, run_id: str, paper_id: str
    ) -> dict[str, object] | None: ...

    def upsert_plugin_preprocess_jobs_asset_normalization(
        self, record: PluginPreprocessJobsAssetNormalizationRecord
    ) -> None: ...

    def upsert_parse_input_manifests_asset_normalization(
        self, record: ParseInputManifestsAssetNormalizationRecord
    ) -> None: ...

    def get_parse_input_manifests_asset_normalization(
        self, *, run_id: str, paper_id: str
    ) -> dict[str, object] | None: ...

    def get_paper_parses_mineru_structured_extraction(
        self, *, paper_id: str
    ) -> dict[str, object] | None: ...

    def get_parse_bundles_mineru_structured_extraction(
        self, *, paper_id: str
    ) -> dict[str, object] | None: ...

    def upsert_paper_parses_mineru_structured_extraction(
        self, record: PaperParsesMineruStructuredExtractionRecord
    ) -> None: ...

    def upsert_parse_bundles_mineru_structured_extraction(
        self, record: ParseBundlesMineruStructuredExtractionRecord
    ) -> None: ...

    def update_run_paper_link_parse_status(
        self, *, run_id: str, paper_id: str, parse_status: str
    ) -> None: ...

    def snapshot(self) -> dict[str, list[dict[str, object]]]: ...
