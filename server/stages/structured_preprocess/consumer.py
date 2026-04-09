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
from server.stages.structured_preprocess.parse_authority import load_parse_authority
from server.stages.structured_preprocess.physical_splitting import (
    run_physical_splitting,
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
        required = [
            "full_markdown",
            "content_list_v2",
            "flat_content_lists",
            "layout",
            "model_jsons",
            "images_dir",
        ]
        available = {key for key in bundle.structured_files}
        parse_root = Path(bundle.workspace_path)
        model_files = sorted(parse_root.glob("*_model.json"))
        flat_content_lists = sorted(parse_root.glob("*_content_list.json"))
        return {
            "workspace_path": bundle.workspace_path,
            "required_structured_keys": required,
            "available_structured_keys": sorted(available),
            "ready_for_structured_preprocess": all(
                key in available for key in required
            ),
            "full_md_exists": parse_root.joinpath("full.md").exists(),
            "content_list_exists": parse_root.joinpath("content_list_v2.json").exists(),
            "layout_exists": parse_root.joinpath("layout.json").exists(),
            "flat_content_list_count": len(flat_content_lists),
            "model_file_count": len(model_files),
            "images_dir_exists": parse_root.joinpath("images").exists(),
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
        authority = load_parse_authority(Path(bundle.workspace_path))
        text_blocks, raw_tables, raw_images, block_index = run_physical_splitting(
            run_id=run_id,
            paper_id=bundle.paper_id,
            authority=authority,
        )
        clean_texts = run_text_cleaning(
            run_id=run_id,
            paper_id=bundle.paper_id,
            text_blocks=text_blocks,
            block_index=block_index,
            provider_context=provider_context,
        )
        clean_tables = run_table_structuring(
            run_id=run_id,
            paper_id=bundle.paper_id,
            raw_tables=raw_tables,
            provider_context=provider_context,
        )
        clean_images = run_image_understanding(
            run_id=run_id,
            paper_id=bundle.paper_id,
            raw_images=raw_images,
            provider_context=provider_context,
        )
        fused_chunks = run_chunk_fusion(
            run_id=run_id,
            paper_id=bundle.paper_id,
            text_blocks=text_blocks,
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
            canonical_text_nodes=text_blocks,
            canonical_table_bundles=raw_tables,
            canonical_image_bundles=raw_images,
            block_index=block_index,
            clean_texts=clean_texts,
            clean_tables=clean_tables,
            clean_images=clean_images,
            fused_chunks=fused_chunks,
            cross_source_flags=cross_source_flags,
        )
        repository.replace_paper_outputs(run_id, bundle.paper_id, outputs)
        return outputs
