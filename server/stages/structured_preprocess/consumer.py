from __future__ import annotations

from pathlib import Path

from server.domain.models.structured_preprocess import StructuredPreprocessOutputSet
from server.domain.models.upstream import ParseBundlesMineruStructuredExtractionRecord
from server.stages.structured_preprocess.chunk_fusion import run_chunk_fusion
from server.stages.structured_preprocess.cross_source_validation import (
    run_cross_source_validation,
)
from server.stages.structured_preprocess.image_understanding import (
    run_image_understanding,
)
from server.stages.structured_preprocess.physical_splitting import (
    inspect_parse_root,
    run_physical_splitting_from_parse_root,
)
from server.stages.structured_preprocess.provider_gateway import (
    StructuredPreprocessProviderContext,
)
from server.stages.structured_preprocess.table_structuring import run_table_structuring
from server.stages.structured_preprocess.text_cleaning import run_text_cleaning


class StructuredPreprocessConsumer:
    def preview(
        self, bundle: ParseBundlesMineruStructuredExtractionRecord
    ) -> dict[str, object]:
        parse_root = Path(bundle.workspace_path)
        preview = inspect_parse_root(parse_root)
        return {
            **preview,
            "image_count": bundle.image_count,
            "block_object_count": bundle.block_object_count,
        }

    def run(
        self,
        *,
        run_id: str,
        bundle: ParseBundlesMineruStructuredExtractionRecord,
        repository,
        provider_context: StructuredPreprocessProviderContext | None = None,
    ) -> StructuredPreprocessOutputSet:
        (
            canonical_text_nodes,
            canonical_table_bundles,
            canonical_image_bundles,
            block_index,
        ) = run_physical_splitting_from_parse_root(
            run_id=run_id,
            paper_id=bundle.paper_id,
            parse_root=Path(bundle.workspace_path),
        )
        clean_texts = run_text_cleaning(
            run_id=run_id,
            paper_id=bundle.paper_id,
            canonical_text_nodes=canonical_text_nodes,
            block_index=block_index,
            provider_context=provider_context,
        )
        clean_tables = run_table_structuring(
            run_id=run_id,
            paper_id=bundle.paper_id,
            canonical_table_bundles=canonical_table_bundles,
            provider_context=provider_context,
        )
        clean_images = run_image_understanding(
            run_id=run_id,
            paper_id=bundle.paper_id,
            canonical_image_bundles=canonical_image_bundles,
            provider_context=provider_context,
        )
        fused_chunks = run_chunk_fusion(
            run_id=run_id,
            paper_id=bundle.paper_id,
            canonical_text_nodes=canonical_text_nodes,
            block_index=block_index,
            clean_texts=clean_texts,
            clean_tables=clean_tables,
            clean_images=clean_images,
        )
        cross_source_flags = run_cross_source_validation(
            run_id=run_id,
            paper_id=bundle.paper_id,
            clean_texts=clean_texts,
            clean_tables=clean_tables,
            clean_images=clean_images,
            fused_chunks=fused_chunks,
            provider_context=provider_context,
        )
        outputs = StructuredPreprocessOutputSet(
            canonical_text_nodes=canonical_text_nodes,
            canonical_table_bundles=canonical_table_bundles,
            canonical_image_bundles=canonical_image_bundles,
            block_index=block_index,
            clean_texts=clean_texts,
            clean_tables=clean_tables,
            clean_images=clean_images,
            fused_chunks=fused_chunks,
            cross_source_flags=cross_source_flags,
        )
        repository.replace_paper_outputs(run_id, bundle.paper_id, outputs)
        return outputs
