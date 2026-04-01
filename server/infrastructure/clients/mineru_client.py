from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from server.core.settings import MineruSettings, load_settings
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace


@dataclass(frozen=True)
class MineruBundleInspection:
    workspace_path: str
    result_zip_path: str | None
    files: list[str]
    structured_files: dict[str, str]
    image_count: int
    table_object_count: int
    block_object_count: int
    parse_markdown_ready: bool
    parse_structured_ready: bool
    parse_batch_id: str | None
    parse_task_id: str | None


@dataclass(frozen=True)
class MineruExecutionPlan:
    route: str
    provider: str
    precise_mode_enabled: bool
    live_api_key_present: bool
    ready: bool
    reason: str


class MineruClientRouter:
    def __init__(
        self,
        *,
        settings: MineruSettings | None = None,
        local_client: "LocalMineruBundleClient" | None = None,
    ) -> None:
        self.settings = settings or load_settings().mineru
        self.local_client = local_client or LocalMineruBundleClient()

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
                ready=False,
                reason="precise mode configured; live upload seam is available but not implemented in this round",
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
        manifest = (
            self.workspace.load_parse_manifest(paper_id)
            if manifest_path.exists()
            else {}
        )
        files = self.workspace.list_bundle_files(paper_id)
        parse_root = self.workspace.parse_root(paper_id)
        structured_files = self._structured_file_index(files)
        return MineruBundleInspection(
            workspace_path=str(parse_root),
            result_zip_path=self._string_or_none(manifest.get("result_zip_path")),
            files=files,
            structured_files=structured_files,
            image_count=sum(1 for item in files if item.startswith("images/")),
            table_object_count=self._count_table_objects(parse_root),
            block_object_count=self._count_blocks(parse_root),
            parse_markdown_ready=bool(parse_root.joinpath("full.md").exists()),
            parse_structured_ready=all(
                parse_root.joinpath(name).exists()
                for name in ("content_list_v2.json", "layout.json")
            ),
            parse_batch_id=self._string_or_none(manifest.get("parse_batch_id")),
            parse_task_id=self._string_or_none(manifest.get("parse_task_id")),
        )

    @staticmethod
    def _structured_file_index(files: list[str]) -> dict[str, str]:
        index: dict[str, str] = {}
        for item in files:
            if item.endswith("_model.json"):
                index["model_json"] = item
            elif item == "content_list_v2.json":
                index["content_list_v2"] = item
            elif item == "layout.json":
                index["layout"] = item
            elif item == "full.md":
                index["full_markdown"] = item
        return index

    @staticmethod
    def _count_table_objects(parse_root: Path) -> int:
        return sum(1 for item in parse_root.glob("*_content_list.json"))

    @staticmethod
    def _count_blocks(parse_root: Path) -> int:
        content_list = parse_root / "content_list_v2.json"
        if not content_list.exists():
            return 0
        import json

        payload = json.loads(content_list.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return len(payload)
        if isinstance(payload, dict):
            blocks = payload.get("blocks")
            if isinstance(blocks, list):
                return len(blocks)
        return 0

    @staticmethod
    def _string_or_none(value: object) -> str | None:
        return str(value) if value not in {None, ""} else None
