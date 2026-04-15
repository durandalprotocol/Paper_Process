from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import json
import time
from pathlib import Path
from zipfile import ZipFile

import httpx

from server.core.settings import MineruSettings, load_settings
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


@dataclass(frozen=True)
class MineruBundleInspection:
    bundle_root: str
    workspace_path: str
    result_zip_path: str | None
    files: list[str]
    structured_files: dict[str, object]
    image_count: int
    table_object_count: int
    block_object_count: int
    parse_markdown_ready: bool
    parse_structured_ready: bool
    parse_batch_id: str | None
    parse_task_id: str | None
    manifest_complete: bool


@dataclass(frozen=True)
class MineruExecutionPlan:
    route: str
    provider: str
    precise_mode_enabled: bool
    live_api_key_present: bool
    ready: bool
    reason: str


@dataclass(frozen=True)
class MineruBatchTarget:
    batch_id: str
    upload_url: str


class MineruClientRouter:
    def __init__(
        self,
        *,
        settings: MineruSettings | None = None,
        local_client: "LocalMineruBundleClient" | None = None,
        live_client: "LiveMineruPreciseClient" | None = None,
    ) -> None:
        self.settings = settings or load_settings().mineru
        self.local_client = local_client or LocalMineruBundleClient()
        self.live_client = live_client or LiveMineruPreciseClient(self.settings)

    def plan(self, *, paper_id: str, reuse_candidate: bool) -> MineruExecutionPlan:
        inspection = (
            self.local_client.inspect_bundle(paper_id) if reuse_candidate else None
        )
        if (
            inspection is not None
            and inspection.parse_markdown_ready
            and inspection.parse_structured_ready
        ):
            return MineruExecutionPlan(
                route="local_reuse",
                provider=self.settings.provider,
                precise_mode_enabled=self.settings.precise_mode_enabled,
                live_api_key_present=self.settings.api_key_present,
                ready=True,
                reason="existing mineru bundle satisfies structured authority requirements",
            )
        if self.settings.precise_mode_enabled and self.settings.api_key_present:
            return MineruExecutionPlan(
                route="live_precise_upload",
                provider=self.settings.provider,
                precise_mode_enabled=True,
                live_api_key_present=True,
                ready=True,
                reason="precise mode configured; live upload route is executable",
            )
        return MineruExecutionPlan(
            route="unavailable",
            provider=self.settings.provider,
            precise_mode_enabled=self.settings.precise_mode_enabled,
            live_api_key_present=self.settings.api_key_present,
            ready=False,
            reason="no reusable bundle and live precise MinerU config is incomplete",
        )

    def summarize_settings(self) -> dict[str, object]:
        return self.settings.summary()


class LocalMineruBundleClient:
    def __init__(self, workspace: PaperAssetWorkspace | None = None) -> None:
        self.workspace = workspace or PaperAssetWorkspace.from_settings()

    def inspect_bundle(self, paper_id: str) -> MineruBundleInspection:
        manifest_path = self.workspace.parse_manifest_path(paper_id)
        runtime_manifest_exists = manifest_path.exists()
        legacy_manifest_path = self.workspace.legacy_parse_manifest_path(paper_id)
        manifest = (
            self.workspace.load_parse_manifest(paper_id)
            if runtime_manifest_exists or legacy_manifest_path.exists()
            else {}
        )
        files = self.workspace.list_bundle_files(paper_id)
        parse_root = self.workspace.parse_root(paper_id)
        structured_files = self._structured_file_index(files)
        bundle_root = parse_root.as_posix()
        result_zip_path = (
            parse_root.joinpath("result.zip").as_posix()
            if parse_root.joinpath("result.zip").exists()
            else None
        )
        actual_structured_ready = (
            parse_root.joinpath("content_list_v2.json").exists()
            and parse_root.joinpath("layout.json").exists()
            and bool(list(parse_root.glob("*_content_list.json")))
            and bool(list(parse_root.glob("*_model.json")))
            and parse_root.joinpath("images").exists()
            and result_zip_path is not None
        )
        effective_manifest = manifest
        manifest_complete = self._manifest_matches_bundle(
            manifest=manifest,
            bundle_root=bundle_root,
            result_zip_path=result_zip_path,
            files=files,
            structured_files=structured_files,
        )
        if actual_structured_ready:
            effective_manifest = self._build_manifest_payload(
                manifest=manifest,
                bundle_root=bundle_root,
                result_zip_path=result_zip_path,
                files=files,
                structured_files=structured_files,
                parse_root=parse_root,
            )
            manifest_complete = True
            serialized_manifest = json.dumps(
                effective_manifest, ensure_ascii=False, indent=2
            )
            if (
                not runtime_manifest_exists
                or manifest_path.read_text(encoding="utf-8") != serialized_manifest
            ):
                self.workspace.write_parse_manifest(paper_id, effective_manifest)
        return MineruBundleInspection(
            bundle_root=bundle_root,
            workspace_path=bundle_root,
            result_zip_path=result_zip_path,
            files=files,
            structured_files=structured_files,
            image_count=sum(1 for item in files if item.startswith("images/")),
            table_object_count=self._count_table_objects(parse_root),
            block_object_count=self._count_blocks(parse_root),
            parse_markdown_ready=bool(parse_root.joinpath("full.md").exists()),
            parse_structured_ready=actual_structured_ready and manifest_complete,
            parse_batch_id=self._string_or_none(
                effective_manifest.get("parse_batch_id")
            ),
            parse_task_id=self._string_or_none(effective_manifest.get("parse_task_id")),
            manifest_complete=manifest_complete,
        )

    @classmethod
    def _build_manifest_payload(
        cls,
        *,
        manifest: dict[str, object],
        bundle_root: str,
        result_zip_path: str | None,
        files: list[str],
        structured_files: dict[str, object],
        parse_root: Path,
    ) -> dict[str, object]:
        payload = {
            "parse_provider": str(manifest.get("parse_provider") or "mineru"),
            "parse_task_id": cls._string_or_none(manifest.get("parse_task_id")),
            "parse_batch_id": cls._string_or_none(manifest.get("parse_batch_id")),
            "parse_markdown_ready": bool(parse_root.joinpath("full.md").exists()),
            "parse_structured_ready": True,
            "bundle_root": bundle_root,
            "result_zip_path": result_zip_path,
            "workspace_path": bundle_root,
            "files": files,
            "structured_files": structured_files,
            "image_count": sum(1 for item in files if item.startswith("images/")),
            "table_object_count": cls._count_table_objects(parse_root),
            "block_object_count": cls._count_blocks(parse_root),
            "manifest_complete": True,
        }
        stub_kind = cls._string_or_none(manifest.get("stub_kind"))
        if stub_kind:
            payload["stub_kind"] = stub_kind
        return payload

    @staticmethod
    def _structured_file_index(files: list[str]) -> dict[str, object]:
        index: dict[str, object] = {
            "flat_content_lists": [],
            "model_jsons": [],
        }
        for item in files:
            if item.endswith("_model.json"):
                cast_list = list(index["model_jsons"])
                cast_list.append(item)
                index["model_jsons"] = sorted(cast_list)
            elif item.endswith("_content_list.json") and item != "content_list_v2.json":
                cast_list = list(index["flat_content_lists"])
                cast_list.append(item)
                index["flat_content_lists"] = sorted(cast_list)
            elif item == "content_list_v2.json":
                index["content_list_v2"] = item
            elif item == "layout.json":
                index["layout"] = item
            elif item == "full.md":
                index["markdown"] = item
            elif item.startswith("images/"):
                index["images_dir"] = "images"
        return index

    @classmethod
    def _manifest_matches_bundle(
        cls,
        *,
        manifest: dict[str, object],
        bundle_root: str,
        result_zip_path: str | None,
        files: list[str],
        structured_files: dict[str, object],
    ) -> bool:
        if not manifest:
            return False
        manifest_bundle_root = cls._string_or_none(manifest.get("bundle_root"))
        manifest_workspace_path = cls._string_or_none(manifest.get("workspace_path"))
        manifest_result_zip_path = cls._string_or_none(manifest.get("result_zip_path"))
        manifest_files_raw = manifest.get("files")
        manifest_files = (
            sorted(str(item) for item in manifest_files_raw)
            if isinstance(manifest_files_raw, list)
            else None
        )
        manifest_structured = manifest.get("structured_files")
        return bool(
            manifest_bundle_root == bundle_root
            and manifest_workspace_path == bundle_root
            and manifest_result_zip_path == result_zip_path
            and manifest_files == sorted(files)
            and manifest_structured == structured_files
        )

    @staticmethod
    def _count_table_objects(parse_root: Path) -> int:
        return sum(
            1
            for item in LocalMineruBundleClient._content_list_items(parse_root)
            if str(item.get("type") or "").lower() == "table"
        )

    @staticmethod
    def _count_blocks(parse_root: Path) -> int:
        return len(LocalMineruBundleClient._content_list_items(parse_root))

    @classmethod
    def _content_list_items(cls, parse_root: Path) -> list[dict[str, object]]:
        content_list = parse_root / "content_list_v2.json"
        if not content_list.exists():
            return []
        payload = json.loads(content_list.read_text(encoding="utf-8"))
        return cls._flatten_content_list_payload(payload)

    @classmethod
    def _flatten_content_list_payload(cls, payload: object) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        if isinstance(payload, list):
            for entry in payload:
                items.extend(cls._flatten_content_list_payload(entry))
            return items
        if not isinstance(payload, dict):
            return items
        for key in ("blocks", "items", "content_list", "page_items", "pages"):
            if key in payload:
                return cls._flatten_content_list_payload(payload.get(key))
        if "type" in payload:
            items.append(dict(payload))
        return items

    @staticmethod
    def _string_or_none(value: object) -> str | None:
        return str(value) if value not in {None, ""} else None


class LiveMineruPreciseClient:
    def __init__(self, settings: MineruSettings | None = None) -> None:
        self.settings = settings or load_settings().mineru

    def create_batch(self, *, file_name: str, data_id: str) -> MineruBatchTarget:
        payload = {
            "model_version": self.settings.model,
            "files": [{"name": file_name, "file_name": file_name, "data_id": data_id}],
        }
        with self._client(timeout=30.0) as client:
            response = client.post(
                f"{self.settings.base_url.rstrip('/')}/file-urls/batch",
                headers=self._headers(),
                json=payload,
            )
        response.raise_for_status()
        body = response.json()
        data = body.get("data") or {}
        file_entries = data.get("file_urls") or data.get("files") or []
        first_entry = file_entries[0] if file_entries else {}
        upload_url = (
            first_entry.get("file_url")
            if isinstance(first_entry, dict)
            else first_entry
            if isinstance(first_entry, str)
            else None
        )
        batch_id = str(data.get("batch_id") or "")
        if not batch_id or not upload_url:
            raise RuntimeError("invalid_batch")
        return MineruBatchTarget(batch_id=batch_id, upload_url=str(upload_url))

    def upload(self, *, upload_url: str, pdf_bytes: bytes) -> None:
        with self._client(timeout=float(self.settings.request_timeout_sec)) as client:
            response = client.put(upload_url, content=pdf_bytes)
        response.raise_for_status()

    def poll(self, batch_id: str, *, max_attempts: int = 40) -> dict[str, object]:
        url = f"{self.settings.base_url.rstrip('/')}/extract-results/batch/{batch_id}"
        last_payload: dict[str, object] = {}
        with self._client(timeout=30.0) as client:
            for attempt in range(max_attempts):
                response = client.get(url, headers=self._headers())
                response.raise_for_status()
                payload = response.json()
                last_payload = payload if isinstance(payload, dict) else {}
                extract_result = (last_payload.get("data") or {}).get(
                    "extract_result"
                ) or []
                item = extract_result[0] if extract_result else {}
                state = str(item.get("state") or "").lower()
                if item.get("full_zip_url") or state in {"done", "failed"}:
                    return last_payload
                if attempt < max_attempts - 1:
                    time.sleep(self.settings.poll_interval_sec)
        return last_payload

    def download(self, zip_url: str) -> bytes:
        with self._client(
            timeout=float(self.settings.request_timeout_sec), follow_redirects=True
        ) as client:
            response = client.get(zip_url)
        response.raise_for_status()
        return response.content

    def extract(self, *, zip_bytes: bytes, destination: Path) -> list[str]:
        destination.mkdir(parents=True, exist_ok=True)
        with ZipFile(BytesIO(zip_bytes)) as archive:
            archive.extractall(destination)
        return sorted(
            str(path.relative_to(destination)).replace("\\", "/")
            for path in destination.rglob("*")
            if path.is_file()
        )

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        return headers

    @staticmethod
    def _client(**kwargs: object) -> httpx.Client:
        return httpx.Client(**kwargs)
