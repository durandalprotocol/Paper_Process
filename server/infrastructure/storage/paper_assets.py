from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from server.core.json_io import read_json
from server.core.settings import load_settings


@dataclass(frozen=True)
class PaperAssetWorkspace:
    root: Path

    @classmethod
    def from_settings(cls) -> "PaperAssetWorkspace":
        return cls(load_settings().paper_assets_root)

    def paper_root(self, paper_id: str) -> Path:
        return self.root / paper_id

    def content_json_path(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "content" / "content.json"

    def content_pdf_path(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "content" / "content.pdf"

    def parse_root(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "parse" / "mineru"

    def parse_manifest_path(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "parse" / "parse-artifact-manifest.json"

    def load_content_payload(self, paper_id: str) -> dict[str, object]:
        return read_json(self.content_json_path(paper_id))

    def load_parse_manifest(self, paper_id: str) -> dict[str, object]:
        return read_json(self.parse_manifest_path(paper_id))

    def list_bundle_files(self, paper_id: str) -> list[str]:
        parse_root = self.parse_root(paper_id)
        if not parse_root.exists():
            return []
        return sorted(
            str(path.relative_to(parse_root)).replace("\\", "/")
            for path in parse_root.rglob("*")
            if path.is_file()
        )
