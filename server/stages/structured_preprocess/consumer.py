from __future__ import annotations

from pathlib import Path

from server.domain.models.structured_preprocess import StructuredPreprocessOutputSet
from server.domain.models.upstream import StructuredPreprocessAuthoritySource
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
    @staticmethod
    def _resolve_authority_source(
        *, paper_id: str, upstream_repository
    ) -> StructuredPreprocessAuthoritySource:
        source = upstream_repository.resolve_structured_preprocess_authority_source(
            paper_id=paper_id
        )
        if source is None:
            raise RuntimeError(f"missing_structured_preprocess_authority:{paper_id}")
        if not source.parse_structured_ready:
            raise RuntimeError(f"structured_preprocess_authority_not_ready:{paper_id}")
        return source

    def preview(self, *, paper_id: str, upstream_repository) -> dict[str, object]:
        source = self._resolve_authority_source(
            paper_id=paper_id, upstream_repository=upstream_repository
        )
        parse_root = Path(source.workspace_path)
        preview = inspect_parse_root(parse_root)
        return {
            **preview,
            "image_count": source.image_count,
            "block_object_count": source.block_object_count,
        }

    def run(
        self,
        *,
        run_id: str,
        paper_id: str,
        upstream_repository,
        repository,
        provider_context: StructuredPreprocessProviderContext | None = None,
    ) -> StructuredPreprocessOutputSet:
        source = self._resolve_authority_source(
            paper_id=paper_id, upstream_repository=upstream_repository
        )
        (
            canonical_text_nodes,
            canonical_table_bundles,
            canonical_image_bundles,
            block_index,
        ) = run_physical_splitting_from_parse_root(
            run_id=run_id,
            paper_id=paper_id,
            parse_root=Path(source.workspace_path),
        )
        clean_texts = run_text_cleaning(
            run_id=run_id,
            paper_id=paper_id,
            canonical_text_nodes=canonical_text_nodes,
            block_index=block_index,
            provider_context=provider_context,
        )
        clean_tables = run_table_structuring(
            run_id=run_id,
            paper_id=paper_id,
            canonical_table_bundles=canonical_table_bundles,
            provider_context=provider_context,
        )
        clean_images = run_image_understanding(
            run_id=run_id,
            paper_id=paper_id,
            canonical_image_bundles=canonical_image_bundles,
            provider_context=provider_context,
        )
        fused_chunks = run_chunk_fusion(
            run_id=run_id,
            paper_id=paper_id,
            canonical_text_nodes=canonical_text_nodes,
            block_index=block_index,
            clean_texts=clean_texts,
            clean_tables=clean_tables,
            clean_images=clean_images,
        )
        cross_source_flags = run_cross_source_validation(
            run_id=run_id,
            paper_id=paper_id,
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
        repository.replace_paper_outputs(run_id, paper_id, outputs)
        return outputs
