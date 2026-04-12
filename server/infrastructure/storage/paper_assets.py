from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from server.core.json_io import read_json, write_json
from server.core.settings import load_settings


@dataclass(frozen=True)
class PaperAssetWorkspace:
    root: Path
    runtime_root: Path | None = None

    @classmethod
    def from_settings(cls) -> "PaperAssetWorkspace":
        settings = load_settings()
        return cls(
            settings.paper_assets_root,
            runtime_root=settings.paper_assets_runtime_root,
        )

    def runtime_assets_root(self) -> Path:
        return self.runtime_root or self.root / ".runtime"

    def legacy_runtime_root(self) -> Path:
        return self.root / ".runtime"

    def using_legacy_runtime_root(self) -> bool:
        return (
            self.runtime_assets_root().resolve() == self.legacy_runtime_root().resolve()
        )

    def paper_root(self, paper_id: str) -> Path:
        return self.root / paper_id

    def paper_runtime_root(self, paper_id: str) -> Path:
        return self.runtime_assets_root() / paper_id

    def list_legacy_runtime_entries(self) -> list[str]:
        legacy_root = self.legacy_runtime_root()
        if not legacy_root.exists():
            return []
        return sorted(
            str(path.relative_to(self.root)).replace("\\", "/")
            for path in legacy_root.iterdir()
            if path.name != "README.md"
        )

    def clear_legacy_runtime_entries(self) -> list[str]:
        if self.using_legacy_runtime_root():
            return []
        legacy_root = self.legacy_runtime_root()
        if not legacy_root.exists():
            return []
        removed_entries: list[str] = []
        for child in sorted(legacy_root.iterdir(), key=lambda item: item.name):
            if child.name == "README.md":
                continue
            removed_entries.append(str(child.relative_to(self.root)).replace("\\", "/"))
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
        return removed_entries

    def content_json_path(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "content" / "content.json"

    def content_pdf_path(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "content" / "content.pdf"

    def parse_root(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "parse" / "mineru"

    def parse_manifest_path(self, paper_id: str) -> Path:
        return (
            self.paper_runtime_root(paper_id) / "parse" / "parse-artifact-manifest.json"
        )

    def legacy_parse_manifest_path(self, paper_id: str) -> Path:
        return self.paper_root(paper_id) / "parse" / "parse-artifact-manifest.json"

    def preprocess_root(self, paper_id: str) -> Path:
        return self.paper_runtime_root(paper_id) / "preprocess" / "plugin-prepared"

    def normalized_pdf_path(self, paper_id: str) -> Path:
        return self.preprocess_root(paper_id) / "normalized" / "input.pdf"

    def load_content_payload(self, paper_id: str) -> dict[str, object]:
        return read_json(self.content_json_path(paper_id))

    def load_parse_manifest(self, paper_id: str) -> dict[str, object]:
        runtime_path = self.parse_manifest_path(paper_id)
        if runtime_path.exists():
            return read_json(runtime_path)
        return read_json(self.legacy_parse_manifest_path(paper_id))

    def write_parse_manifest(self, paper_id: str, payload: dict[str, object]) -> Path:
        return write_json(self.parse_manifest_path(paper_id), payload)

    def write_content_payload(self, paper_id: str, payload: dict[str, object]) -> Path:
        return write_json(self.content_json_path(paper_id), payload)

    def reset_parse_root(self, paper_id: str) -> Path:
        parse_root = self.parse_root(paper_id)
        if parse_root.exists():
            shutil.rmtree(parse_root)
        parse_root.mkdir(parents=True, exist_ok=True)
        return parse_root

    def write_bytes(self, path: Path, payload: bytes) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    def copy_pdf_to_normalized_path(self, paper_id: str, source_path: Path) -> Path:
        destination = self.normalized_pdf_path(paper_id)
        payload = source_path.read_bytes()
        if destination.exists() and destination.read_bytes() == payload:
            return destination
        return self.write_bytes(destination, payload)

    @staticmethod
    def file_sha256(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def extract_zip_to_parse_root(self, paper_id: str, zip_bytes: bytes) -> list[str]:
        parse_root = self.parse_root(paper_id)
        parse_root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=parse_root.parent) as tmpdir:
            extracted_root = Path(tmpdir)
            with ZipFile(BytesIO(zip_bytes)) as archive:
                archive.extractall(extracted_root)
            authority_root = self._resolve_mineru_authority_root(extracted_root)
            for child in authority_root.iterdir():
                target = parse_root / child.name
                if target.exists():
                    if target.is_dir():
                        shutil.rmtree(target)
                    else:
                        target.unlink()
                shutil.move(str(child), str(target))
        return self.list_bundle_files(paper_id)

    def materialize_abstract_stub_bundle(
        self,
        paper_id: str,
        *,
        title: str,
        abstract_text: str,
        parse_provider: str = "abstract_stub",
        parse_task_id: str | None = None,
        parse_batch_id: str | None = None,
    ) -> dict[str, object]:
        parse_root = self.reset_parse_root(paper_id)
        normalized_title = title.strip() or f"Abstract-only paper {paper_id}"
        normalized_abstract = abstract_text.strip()
        markdown = (
            f"# {normalized_title}\n\n## Abstract\n\n{normalized_abstract}\n"
            if normalized_abstract
            else f"# {normalized_title}\n"
        )
        title_nodes = [{"content": normalized_title}] if normalized_title else []
        abstract_nodes = (
            [{"content": normalized_abstract}] if normalized_abstract else []
        )
        content_list_v2 = [
            [
                {
                    "type": "title",
                    "bbox": [0, 0, 1000, 120],
                    "content": {"title_content": title_nodes},
                },
                {
                    "type": "paragraph",
                    "bbox": [0, 140, 1000, 820],
                    "content": {"paragraph_content": abstract_nodes},
                },
            ]
        ]
        flat_content_list = [
            {
                "page_idx": 0,
                "type": "title",
                "bbox": [0, 0, 1000, 120],
                "text": normalized_title,
            },
            {
                "page_idx": 0,
                "type": "paragraph",
                "bbox": [0, 140, 1000, 820],
                "text": normalized_abstract,
            },
        ]
        layout = {
            "pdf_info": [
                {
                    "page_idx": 0,
                    "width": 1000,
                    "height": 1000,
                    "para_blocks": [
                        {"bbox": [0, 0, 1000, 120], "block_type": "title"},
                        {
                            "bbox": [0, 140, 1000, 820],
                            "block_type": "paragraph",
                        },
                    ],
                }
            ]
        }
        model_payload: list[list[dict[str, object]]] = [[]]
        images_dir = parse_root / "images"
        images_dir.mkdir(parents=True, exist_ok=True)
        (parse_root / "full.md").write_text(markdown, encoding="utf-8")
        write_json(parse_root / "content_list_v2.json", content_list_v2)
        write_json(parse_root / "page_1_content_list.json", flat_content_list)
        write_json(parse_root / "layout.json", layout)
        write_json(parse_root / "page_1_model.json", model_payload)
        (parse_root / "result.zip").unlink(missing_ok=True)
        with ZipFile(parse_root / "result.zip", "w") as archive:
            archive.writestr("full.md", markdown)
            archive.writestr(
                "content_list_v2.json",
                json.dumps(content_list_v2, ensure_ascii=False, indent=2),
            )
            archive.writestr(
                "page_1_content_list.json",
                json.dumps(flat_content_list, ensure_ascii=False, indent=2),
            )
            archive.writestr(
                "layout.json",
                json.dumps(layout, ensure_ascii=False, indent=2),
            )
            archive.writestr(
                "page_1_model.json",
                json.dumps(model_payload, ensure_ascii=False, indent=2),
            )
        manifest_payload = {
            "parse_provider": parse_provider,
            "parse_task_id": parse_task_id,
            "parse_batch_id": parse_batch_id,
            "parse_markdown_ready": True,
            "parse_structured_ready": True,
            "bundle_root": parse_root.as_posix(),
            "result_zip_path": (parse_root / "result.zip").as_posix(),
            "workspace_path": parse_root.as_posix(),
            "files": self.list_bundle_files(paper_id),
            "structured_files": {
                "markdown": "full.md",
                "content_list_v2": "content_list_v2.json",
                "flat_content_lists": ["page_1_content_list.json"],
                "layout": "layout.json",
                "model_jsons": ["page_1_model.json"],
                "images_dir": "images",
            },
            "image_count": 0,
            "table_object_count": 0,
            "block_object_count": 2,
            "manifest_complete": True,
            "stub_kind": "abstract_only",
        }
        write_json(self.legacy_parse_manifest_path(paper_id), manifest_payload)
        return manifest_payload

    @classmethod
    def _resolve_mineru_authority_root(cls, extracted_root: Path) -> Path:
        if cls._looks_like_mineru_authority_root(extracted_root):
            return extracted_root
        top_level_dirs = [item for item in extracted_root.iterdir() if item.is_dir()]
        if len(top_level_dirs) == 1 and cls._looks_like_mineru_authority_root(
            top_level_dirs[0]
        ):
            return top_level_dirs[0]
        return extracted_root

    @staticmethod
    def _looks_like_mineru_authority_root(path: Path) -> bool:
        return bool(
            path.joinpath("full.md").exists()
            or path.joinpath("content_list_v2.json").exists()
            or path.joinpath("layout.json").exists()
            or path.joinpath("images").exists()
            or any(path.glob("*_content_list.json"))
            or any(path.glob("*_model.json"))
        )

    def list_bundle_files(self, paper_id: str) -> list[str]:
        parse_root = self.parse_root(paper_id)
        if not parse_root.exists():
            return []
        return sorted(
            str(path.relative_to(parse_root)).replace("\\", "/")
            for path in parse_root.rglob("*")
            if path.is_file()
        )
