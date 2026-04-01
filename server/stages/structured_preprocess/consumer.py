from __future__ import annotations

from pathlib import Path

from server.domain.models.upstream import ParseBundleRecord


class StructuredPreprocessConsumer:
    def preview(self, bundle: ParseBundleRecord) -> dict[str, object]:
        required = ["full_markdown", "content_list_v2", "layout"]
        available = {key for key in bundle.structured_files}
        parse_root = Path(bundle.workspace_path)
        return {
            "workspace_path": bundle.workspace_path,
            "required_structured_keys": required,
            "available_structured_keys": sorted(available),
            "ready_for_structured_preprocess": all(
                key in available for key in required
            ),
            "full_md_exists": parse_root.joinpath("full.md").exists(),
            "image_count": bundle.image_count,
            "block_object_count": bundle.block_object_count,
        }
