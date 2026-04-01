from __future__ import annotations

from typing import Protocol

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


class UpstreamAuthorityRepository(Protocol):
    def upsert_paper(self, record: PaperRecord) -> None: ...

    def upsert_run_paper_link(self, record: RunPaperLinkRecord) -> None: ...

    def upsert_paper_content(self, record: PaperContentRecord) -> None: ...

    def upsert_plugin_prepared_asset(
        self, record: PluginPreparedAssetRecord
    ) -> None: ...

    def upsert_plugin_preprocess_job(
        self, record: PluginPreprocessJobRecord
    ) -> None: ...

    def upsert_parse_input_manifest(self, record: ParseInputManifestRecord) -> None: ...

    def upsert_paper_parse(self, record: PaperParseRecord) -> None: ...

    def upsert_parse_bundle(self, record: ParseBundleRecord) -> None: ...
