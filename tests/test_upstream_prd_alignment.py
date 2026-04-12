import json
import os
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from server.core.settings import MineruSettings
from server.domain.enums.upstream import ContentFetchStatus, ParseStatus
from server.domain.models.upstream import (
    PaperContentsContentAcquisitionRecord,
    PaperParseResult,
    PaperParsesMineruStructuredExtractionRecord,
    ParseBundlesMineruStructuredExtractionRecord,
)
from server.infrastructure.clients.mineru_client import MineruClientRouter
from server.infrastructure.clients.mineru_client import LocalMineruBundleClient
from server.infrastructure.db.models.upstream_authority import upstream_table_specs
from server.infrastructure.db.repositories.upstream_authority import (
    InMemoryUpstreamAuthorityRepository,
)
from server.infrastructure.db.repositories.structured_preprocess import (
    InMemoryStructuredPreprocessRepository,
)
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace
from server.orchestrator.pipeline import ArchitectAdditionPipeline
from server.stages.paper_intake.service import PaperIntakeService
from server.stages.paper_parse.service import PaperParseService
from server.stages.plugin_preprocess.service import PluginPreprocessService
from server.stages.structured_preprocess.consumer import StructuredPreprocessConsumer
from paper_claim_graph.cli import run_runtime_legacy_cleanup


class _StubSeed:
    def __init__(self, *, paper_id: str, pdf_path: str | None) -> None:
        self.paper_id = paper_id
        self.pmid = "123"
        self.pmcid = "PMC123"
        self.doi = "10.1000/demo"
        self.title = "Demo title"
        self.abstract = "Demo abstract"
        self.journal = "Demo journal"
        self.publication_date = "2024-01-01"
        self.source_id = "123"
        self.source_basis = "full_text" if pdf_path else "abstract_only"
        self.provider_payload_ref = {"seed": True}
        self.pdf_path = pdf_path
        self.oa_url = None
        self.canonical_key = "pmid:123"
        self.dedup_hash = "dedup"


class _StubRetrievalClient:
    def __init__(self, seed: _StubSeed) -> None:
        self.seed = seed

    def search(self, **_: object) -> list[_StubSeed]:
        return [self.seed]


class _StubLiveMineruPreciseClient:
    def __init__(self, zip_bytes: bytes) -> None:
        self.zip_bytes = zip_bytes

    def create_batch(self, *, file_name: str, data_id: str):
        return type(
            "Batch",
            (),
            {"batch_id": f"batch-{data_id}", "upload_url": "memory://upload"},
        )()

    def upload(self, *, upload_url: str, pdf_bytes: bytes) -> None:
        self.upload_url = upload_url
        self.uploaded_pdf_bytes = pdf_bytes

    def poll(self, batch_id: str, *, max_attempts: int = 40) -> dict[str, object]:
        return {
            "data": {
                "extract_result": [
                    {
                        "task_id": f"task-{batch_id}",
                        "state": "done",
                        "full_zip_url": "memory://result.zip",
                    }
                ]
            }
        }

    def download(self, zip_url: str) -> bytes:
        self.download_url = zip_url
        return self.zip_bytes

    def extract(self, *, zip_bytes: bytes, destination: Path) -> list[str]:
        destination.mkdir(parents=True, exist_ok=True)
        with ZipFile(BytesIO(zip_bytes)) as archive:
            archive.extractall(destination)
        return sorted(
            str(path.relative_to(destination)).replace("\\", "/")
            for path in destination.rglob("*")
            if path.is_file()
        )


def _build_structured_zip_bytes() -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("full.md", "demo")
        archive.writestr("content_list_v2.json", "[]")
        archive.writestr("layout.json", "{}")
        archive.writestr("page_1_content_list.json", "[]")
        archive.writestr("page_1_model.json", "{}")
        archive.writestr("images/fig-1.png", b"png")
    return buffer.getvalue()


def _build_nested_structured_zip_bytes() -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        archive.writestr("mineru-output/full.md", "demo")
        archive.writestr(
            "mineru-output/content_list_v2.json",
            json.dumps(
                [
                    [
                        {"type": "title", "content": {}},
                        {"type": "table", "content": {}},
                    ],
                    [{"type": "paragraph", "content": {}}],
                ]
            ),
        )
        archive.writestr("mineru-output/layout.json", "{}")
        archive.writestr("mineru-output/page_1_content_list.json", "[]")
        archive.writestr("mineru-output/page_1_model.json", "{}")
        archive.writestr("mineru-output/images/fig-1.png", b"png")
    return buffer.getvalue()


def _write_matching_parse_manifest(
    workspace: PaperAssetWorkspace, paper_id: str
) -> dict[str, object]:
    parse_root = workspace.parse_root(paper_id)
    files = workspace.list_bundle_files(paper_id)
    structured_files = LocalMineruBundleClient._structured_file_index(files)
    manifest = {
        "parse_provider": "mineru",
        "parse_task_id": f"task-{paper_id}",
        "parse_batch_id": f"batch-{paper_id}",
        "parse_markdown_ready": parse_root.joinpath("full.md").exists(),
        "parse_structured_ready": True,
        "bundle_root": parse_root.as_posix(),
        "result_zip_path": parse_root.joinpath("result.zip").as_posix()
        if parse_root.joinpath("result.zip").exists()
        else None,
        "workspace_path": parse_root.as_posix(),
        "files": files,
        "structured_files": structured_files,
        "image_count": sum(1 for item in files if item.startswith("images/")),
        "table_object_count": sum(
            1 for item in files if item.endswith("_content_list.json")
        ),
        "block_object_count": 0,
    }
    workspace.write_parse_manifest(paper_id, manifest)
    return manifest


class UpstreamPrdAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.repo_root = Path(__file__).resolve().parents[1]

    def test_paper_intake_marks_full_text_parse_as_pending(self) -> None:
        repository = InMemoryUpstreamAuthorityRepository()
        service = PaperIntakeService(
            _StubRetrievalClient(
                _StubSeed(paper_id="paper-a", pdf_path="paper-a/content/content.pdf")
            )
        )

        service.run(run_id="run-1", query="demo", repository=repository)

        snapshot = repository.snapshot()["run_paper_links_paper_retrieval"]
        self.assertEqual(snapshot[0]["parse_status"], "pending")

    def test_preprocess_rejects_incomplete_bundle_reuse_and_indexes_authority_requirements(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-a"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")
            parse_root = workspace.parse_root(paper_id)
            parse_root.mkdir(parents=True, exist_ok=True)
            (parse_root / "full.md").write_text("demo", encoding="utf-8")

            repository = InMemoryUpstreamAuthorityRepository()
            repository.upsert_paper_contents_content_acquisition(
                PaperContentsContentAcquisitionRecord(
                    id="content-1",
                    paper_id=paper_id,
                    source_basis="full_text",
                    abstract_text="demo",
                    oa_url=None,
                    pdf_object_key=str(pdf_path.relative_to(root)),
                    xml_object_key=None,
                    fetch_status=ContentFetchStatus.FULL_TEXT_READY,
                    provider="local",
                    provider_payload_ref={},
                )
            )
            repository.upsert_paper_parses_mineru_structured_extraction(
                PaperParsesMineruStructuredExtractionRecord(
                    id="parse-1",
                    paper_id=paper_id,
                    parse_provider="mineru",
                    parse_task_id="task-1",
                    parse_batch_id="batch-1",
                    parse_markdown_ready=True,
                    parse_structured_ready=False,
                    bundle_root=str(parse_root),
                    result_zip_path=None,
                    workspace_path=str(parse_root),
                    files=["full.md"],
                    structured_files={
                        "markdown": "full.md",
                        "flat_content_lists": [],
                        "model_jsons": [],
                    },
                )
            )

            service = PluginPreprocessService(workspace)
            manifest = service.run(
                run_id="run-1", paper_id=paper_id, repository=repository
            )

            prepared = repository.get_plugin_prepared_assets_asset_normalization(
                run_id="run-1", paper_id=paper_id
            )
            self.assertIsNotNone(prepared)
            assert prepared is not None
            self.assertFalse(prepared["parse_reuse_candidate"])
            self.assertEqual(prepared["reuse_decision"], "parse_required")
            self.assertEqual(
                prepared["degraded_flags"], {"parse_bundle_incomplete": True}
            )
            payload = manifest.manifest_payload
            self.assertIn("parse_authority_required_patterns", payload)
            self.assertEqual(
                payload["parse_authority_required_directories"], ["images"]
            )
            self.assertFalse(payload["parse_reuse_candidate"])
            self.assertEqual(payload["inspection_status"], "rerun_required")
            self.assertEqual(payload["reuse_decision"], "parse_required")
            normalized_pdf = root / str(payload["normalized_pdf_path"])
            self.assertTrue(normalized_pdf.exists())
            self.assertEqual(normalized_pdf.read_bytes(), pdf_path.read_bytes())

    def test_preprocess_blocks_when_formal_pdf_object_key_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-a"
            workspace = PaperAssetWorkspace(root)
            fallback_pdf_path = workspace.content_pdf_path(paper_id)
            fallback_pdf_path.parent.mkdir(parents=True, exist_ok=True)
            fallback_pdf_path.write_bytes(b"%PDF-1.4 fallback")

            repository = InMemoryUpstreamAuthorityRepository()
            repository.upsert_paper_contents_content_acquisition(
                PaperContentsContentAcquisitionRecord(
                    id="content-1",
                    paper_id=paper_id,
                    source_basis="full_text",
                    abstract_text="demo",
                    oa_url=None,
                    pdf_object_key="paper-a/content/missing.pdf",
                    xml_object_key=None,
                    fetch_status=ContentFetchStatus.FULL_TEXT_READY,
                    provider="local",
                    provider_payload_ref={},
                )
            )

            manifest = PluginPreprocessService(workspace).run(
                run_id="run-1", paper_id=paper_id, repository=repository
            )

            prepared = repository.get_plugin_prepared_assets_asset_normalization(
                run_id="run-1", paper_id=paper_id
            )
            assert prepared is not None
            self.assertEqual(prepared["reuse_decision"], "blocked_missing_pdf")
            self.assertEqual(prepared["degraded_flags"], {"pdf_missing": True})
            self.assertFalse(prepared["pdf_ready"])
            self.assertIsNone(prepared["normalized_pdf_path"])
            self.assertEqual(
                manifest.manifest_payload["blocking_reason"],
                "pdf_object_key_missing_or_unreadable",
            )

    def test_preprocess_accepts_repo_relative_pdf_object_key(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            workspace_root = root / "paper-assets"
            paper_id = "paper-a"
            workspace = PaperAssetWorkspace(workspace_root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")

            repository = InMemoryUpstreamAuthorityRepository()
            repository.upsert_paper_contents_content_acquisition(
                PaperContentsContentAcquisitionRecord(
                    id="content-1",
                    paper_id=paper_id,
                    source_basis="full_text",
                    abstract_text="demo",
                    oa_url=None,
                    pdf_object_key=f"paper-assets/{paper_id}/content/content.pdf",
                    xml_object_key=None,
                    fetch_status=ContentFetchStatus.FULL_TEXT_READY,
                    provider="local",
                    provider_payload_ref={},
                )
            )

            manifest = PluginPreprocessService(workspace).run(
                run_id="run-1", paper_id=paper_id, repository=repository
            )

            prepared = repository.get_plugin_prepared_assets_asset_normalization(
                run_id="run-1", paper_id=paper_id
            )
            assert prepared is not None
            self.assertTrue(prepared["pdf_ready"])
            self.assertEqual(prepared["reuse_decision"], "parse_required")
            self.assertEqual(prepared["degraded_flags"], {})
            self.assertTrue(manifest.manifest_payload["pdf_object_key_exists"])
            normalized_pdf = workspace_root / str(
                manifest.manifest_payload["normalized_pdf_path"]
            )
            self.assertTrue(normalized_pdf.exists())
            self.assertEqual(normalized_pdf.read_bytes(), pdf_path.read_bytes())

    def test_preprocess_uses_runtime_root_outside_tracked_paper_assets_tree(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            workspace_root = root / "paper-assets"
            runtime_root = (
                root / ".cache" / "paper_claim_graph" / "paper-assets-runtime"
            )
            paper_id = "paper-a"
            workspace = PaperAssetWorkspace(workspace_root, runtime_root=runtime_root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")

            repository = InMemoryUpstreamAuthorityRepository()
            repository.upsert_paper_contents_content_acquisition(
                PaperContentsContentAcquisitionRecord(
                    id="content-1",
                    paper_id=paper_id,
                    source_basis="full_text",
                    abstract_text="demo",
                    oa_url=None,
                    pdf_object_key=f"paper-assets/{paper_id}/content/content.pdf",
                    xml_object_key=None,
                    fetch_status=ContentFetchStatus.FULL_TEXT_READY,
                    provider="local",
                    provider_payload_ref={},
                )
            )

            manifest = PluginPreprocessService(workspace).run(
                run_id="run-1", paper_id=paper_id, repository=repository
            )

            normalized_pdf_path = str(manifest.manifest_payload["normalized_pdf_path"])
            normalized_asset_root = str(
                manifest.manifest_payload["normalized_asset_root"]
            )
            self.assertTrue(normalized_pdf_path.startswith(".cache/"))
            self.assertTrue(normalized_asset_root.startswith(".cache/"))
            self.assertTrue(workspace.normalized_pdf_path(paper_id).exists())
            self.assertTrue(
                str(workspace.normalized_pdf_path(paper_id)).startswith(
                    str(runtime_root)
                )
            )

    def test_pipeline_build_injects_runtime_root_for_formal_paper_assets_entrypoint(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            paper_assets_root = repo_root / "paper-assets"
            runtime_root = (
                repo_root / ".cache" / "paper_claim_graph" / "paper-assets-runtime"
            )
            env = {
                "ARCHITECT_ADDITION_PAPER_ASSETS_ROOT": str(paper_assets_root),
                "ARCHITECT_ADDITION_PAPER_ASSETS_RUNTIME_ROOT": str(runtime_root),
                "ARCHITECT_ADDITION_UPSTREAM_REPOSITORY_MODE": "memory",
            }

            with patch.dict(os.environ, env, clear=False):
                pipeline = ArchitectAdditionPipeline.build(
                    paper_assets_root=paper_assets_root,
                    repository_mode="memory",
                )

            self.assertEqual(
                pipeline.preprocess_service.workspace.runtime_root,
                runtime_root,
            )
            self.assertEqual(
                pipeline.parse_service.workspace.runtime_root,
                runtime_root,
            )
            self.assertEqual(
                pipeline.preprocess_service.workspace.normalized_pdf_path("paper-a"),
                runtime_root
                / "paper-a"
                / "preprocess"
                / "plugin-prepared"
                / "normalized"
                / "input.pdf",
            )
            self.assertEqual(
                pipeline.parse_service.workspace.parse_manifest_path("paper-a"),
                runtime_root / "paper-a" / "parse" / "parse-artifact-manifest.json",
            )
            self.assertFalse(
                str(
                    pipeline.preprocess_service.workspace.normalized_pdf_path("paper-a")
                ).startswith(str(paper_assets_root / ".runtime"))
            )
            self.assertFalse(
                str(
                    pipeline.parse_service.workspace.parse_manifest_path("paper-a")
                ).startswith(str(paper_assets_root / ".runtime"))
            )

    def test_pipeline_build_seed_path_writes_runtime_artifacts_outside_paper_assets_dot_runtime(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            paper_assets_root = repo_root / "paper-assets"
            runtime_root = (
                repo_root / ".cache" / "paper_claim_graph" / "paper-assets-runtime"
            )
            paper_id = "paper-seed"
            workspace = PaperAssetWorkspace(
                paper_assets_root, runtime_root=runtime_root
            )
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 seed")
            workspace.content_json_path(paper_id).write_text(
                json.dumps(
                    {
                        "title": "Seed paper",
                        "abstract_text": "Seed abstract",
                        "source_basis": "full_text",
                        "pdf_object_key": f"paper-assets/{paper_id}/content/content.pdf",
                        "provider_payload_ref": {},
                    }
                ),
                encoding="utf-8",
            )

            parse_root = workspace.parse_root(paper_id)
            (parse_root / "images").mkdir(parents=True, exist_ok=True)
            (parse_root / "full.md").write_text("demo", encoding="utf-8")
            (parse_root / "content_list_v2.json").write_text("[]", encoding="utf-8")
            (parse_root / "layout.json").write_text("{}", encoding="utf-8")
            (parse_root / "page_1_content_list.json").write_text("[]", encoding="utf-8")
            (parse_root / "page_1_model.json").write_text("{}", encoding="utf-8")
            (parse_root / "images" / "fig-1.png").write_bytes(b"png")
            (parse_root / "result.zip").write_bytes(_build_structured_zip_bytes())

            env = {
                "ARCHITECT_ADDITION_PAPER_ASSETS_ROOT": str(paper_assets_root),
                "ARCHITECT_ADDITION_PAPER_ASSETS_RUNTIME_ROOT": str(runtime_root),
                "ARCHITECT_ADDITION_UPSTREAM_REPOSITORY_MODE": "memory",
            }

            with patch.dict(os.environ, env, clear=False):
                pipeline = ArchitectAdditionPipeline.build(
                    paper_assets_root=paper_assets_root,
                    repository_mode="memory",
                )
                pipeline.repository.upsert_paper_parses_mineru_structured_extraction(
                    PaperParsesMineruStructuredExtractionRecord(
                        id="parse-1",
                        paper_id=paper_id,
                        parse_provider="mineru",
                        parse_task_id="task-1",
                        parse_batch_id="batch-1",
                        parse_markdown_ready=True,
                        parse_structured_ready=True,
                        bundle_root=str(parse_root),
                        result_zip_path=str(parse_root / "result.zip"),
                        workspace_path=str(parse_root),
                        files=workspace.list_bundle_files(paper_id),
                        structured_files=LocalMineruBundleClient._structured_file_index(
                            workspace.list_bundle_files(paper_id)
                        ),
                    )
                )
                result = pipeline.seed_upstream_authority(
                    run_id="run-1",
                    query=paper_id,
                    paper_ids=[paper_id],
                    prefer_paper_id=paper_id,
                )

            processed = result["processed_papers"][0]
            self.assertEqual(processed["parse_status"], ParseStatus.REUSED.value)
            manifest_row = (
                pipeline.repository.get_parse_input_manifests_asset_normalization(
                    run_id="run-1",
                    paper_id=paper_id,
                )
            )
            assert manifest_row is not None
            manifest_payload = manifest_row["manifest_payload"]
            self.assertTrue(
                str(manifest_payload["normalized_pdf_path"]).startswith(".cache/")
            )
            self.assertTrue(
                str(manifest_payload["normalized_asset_root"]).startswith(".cache/")
            )
            self.assertTrue(workspace.parse_manifest_path(paper_id).exists())
            self.assertFalse((paper_assets_root / ".runtime" / paper_id).exists())

    def test_runtime_legacy_cleanup_only_purges_legacy_runtime_when_external_runtime_root_is_active(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            repo_root = Path(tmpdir)
            paper_assets_root = repo_root / "paper-assets"
            runtime_root = (
                repo_root / ".cache" / "paper_claim_graph" / "paper-assets-runtime"
            )
            legacy_manifest = (
                paper_assets_root
                / ".runtime"
                / "paper-a"
                / "parse"
                / "parse-artifact-manifest.json"
            )
            legacy_manifest.parent.mkdir(parents=True, exist_ok=True)
            legacy_manifest.write_text("{}", encoding="utf-8")
            readme = paper_assets_root / ".runtime" / "README.md"
            readme.write_text("legacy marker", encoding="utf-8")

            env = {
                "ARCHITECT_ADDITION_PAPER_ASSETS_ROOT": str(paper_assets_root),
                "ARCHITECT_ADDITION_PAPER_ASSETS_RUNTIME_ROOT": str(runtime_root),
            }

            with patch.dict(os.environ, env, clear=False):
                preview = run_runtime_legacy_cleanup(
                    str(paper_assets_root), apply=False
                )
                result = run_runtime_legacy_cleanup(str(paper_assets_root), apply=True)

            self.assertTrue(preview["cleanup_allowed"])
            self.assertEqual(preview["legacy_entries_before"], [".runtime/paper-a"])
            self.assertEqual(result["removed_entries"], [".runtime/paper-a"])
            self.assertFalse((paper_assets_root / ".runtime" / "paper-a").exists())
            self.assertTrue(readme.exists())

    def test_preprocess_job_uses_run_paper_business_key_in_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-a"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")

            repository = InMemoryUpstreamAuthorityRepository()
            repository.upsert_paper_contents_content_acquisition(
                PaperContentsContentAcquisitionRecord(
                    id="content-1",
                    paper_id=paper_id,
                    source_basis="full_text",
                    abstract_text="demo",
                    oa_url=None,
                    pdf_object_key=str(pdf_path.relative_to(root)),
                    xml_object_key=None,
                    fetch_status=ContentFetchStatus.FULL_TEXT_READY,
                    provider="local",
                    provider_payload_ref={},
                )
            )

            service = PluginPreprocessService(workspace)
            service.run(run_id="run-1", paper_id=paper_id, repository=repository)
            first_job = repository.snapshot()[
                "plugin_preprocess_jobs_asset_normalization"
            ][0]
            service.run(run_id="run-1", paper_id=paper_id, repository=repository)

            jobs = repository.snapshot()["plugin_preprocess_jobs_asset_normalization"]
            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0]["inspection_status"], "rerun_required")
            self.assertNotEqual(
                jobs[0]["preprocess_job_id"], first_job["preprocess_job_id"]
            )

    def test_plugin_preprocess_job_db_contract_alignment(self) -> None:
        migration_sql = (
            self.repo_root
            / "migrations"
            / "0009_g10_plugin_preprocess_job_idempotence.sql"
        ).read_text(encoding="utf-8")
        registry_md = (
            self.repo_root
            / "human_input_doc"
            / "2026-04-01-architect-addition"
            / "PSQL-Schema-Registry.md"
        ).read_text(encoding="utf-8")
        repository_code = (
            self.repo_root
            / "server"
            / "infrastructure"
            / "db"
            / "repositories"
            / "upstream_authority.py"
        ).read_text(encoding="utf-8")

        self.assertIn(
            "DELETE FROM plugin_preprocess_jobs_asset_normalization AS jobs",
            migration_sql,
        )
        self.assertIn("PARTITION BY run_id, paper_id", migration_sql)
        self.assertIn(
            "UNIQUE (run_id, paper_id)",
            migration_sql,
        )
        self.assertIn(
            "UNIQUE(run_id, paper_id)",
            registry_md,
        )
        self.assertIn(
            "ON CONFLICT (run_id, paper_id) DO UPDATE SET",
            repository_code,
        )
        self.assertNotIn(
            "SELECT preprocess_job_id\n                FROM plugin_preprocess_jobs_asset_normalization",
            repository_code,
        )

    def test_plugin_preprocess_job_schema_metadata_exposes_unique_business_key(
        self,
    ) -> None:
        job_spec = next(
            spec
            for spec in upstream_table_specs()
            if spec.name == "plugin_preprocess_jobs_asset_normalization"
        )

        self.assertIn(("run_id", "paper_id"), job_spec.unique_keys)

    def test_parse_reuse_normalizes_manifest_and_updates_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-a"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")
            parse_root = workspace.parse_root(paper_id)
            (parse_root / "images").mkdir(parents=True, exist_ok=True)
            (parse_root / "full.md").write_text("demo", encoding="utf-8")
            (parse_root / "content_list_v2.json").write_text("[]", encoding="utf-8")
            (parse_root / "layout.json").write_text("{}", encoding="utf-8")
            (parse_root / "page_1_content_list.json").write_text("[]", encoding="utf-8")
            (parse_root / "page_1_model.json").write_text("{}", encoding="utf-8")
            (parse_root / "images" / "fig-1.png").write_bytes(b"png")
            (parse_root / "result.zip").write_bytes(_build_structured_zip_bytes())
            _write_matching_parse_manifest(workspace, paper_id)

            repository = InMemoryUpstreamAuthorityRepository()
            repository._run_paper_links[("run-1", paper_id)] = {
                "run_id": "run-1",
                "paper_id": paper_id,
                "parse_status": "pending",
            }
            repository._input_manifests[("run-1", paper_id)] = {
                "run_id": "run-1",
                "paper_id": paper_id,
                "parse_reuse_candidate": True,
                "manifest_payload": {
                    "paper_id": paper_id,
                    "source_basis": "full_text",
                    "parse_eligible": True,
                    "normalized_pdf_path": str(pdf_path.relative_to(root)),
                },
            }

            service = PaperParseService(
                MineruClientRouter(local_client=LocalMineruBundleClient(workspace)),
                workspace,
            )
            result = service.run(
                run_id="run-1",
                paper_id=paper_id,
                repository=repository,
                parse_reuse_candidate=True,
            )

            self.assertIsNotNone(result.bundle)
            assert result.bundle is not None
            self.assertTrue(result.bundle.parse_structured_ready)
            self.assertEqual(result.parse_status, ParseStatus.REUSED)
            self.assertEqual(
                repository.snapshot()["run_paper_links_paper_retrieval"][0][
                    "parse_status"
                ],
                "reused",
            )
            manifest = json.loads(
                workspace.parse_manifest_path(paper_id).read_text(encoding="utf-8")
            )
            self.assertIn("structured_files", manifest)
            self.assertEqual(manifest["structured_files"]["images_dir"], "images")

    def test_bundle_inspection_requires_manifest_completeness_and_counts_blocks(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-inspect"
            workspace = PaperAssetWorkspace(root)
            parse_root = workspace.parse_root(paper_id)
            (parse_root / "images").mkdir(parents=True, exist_ok=True)
            (parse_root / "full.md").write_text("demo", encoding="utf-8")
            (parse_root / "content_list_v2.json").write_text(
                json.dumps(
                    [
                        [
                            {"type": "title", "content": {}},
                            {"type": "table", "content": {}},
                        ],
                        [{"type": "paragraph", "content": {}}],
                    ]
                ),
                encoding="utf-8",
            )
            (parse_root / "layout.json").write_text("{}", encoding="utf-8")
            (parse_root / "page_1_content_list.json").write_text("[]", encoding="utf-8")
            (parse_root / "page_1_model.json").write_text("{}", encoding="utf-8")
            (parse_root / "images" / "fig-1.png").write_bytes(b"png")
            (parse_root / "result.zip").write_bytes(_build_structured_zip_bytes())

            client = LocalMineruBundleClient(workspace)
            incomplete = client.inspect_bundle(paper_id)
            self.assertTrue(incomplete.manifest_complete)
            self.assertTrue(incomplete.parse_structured_ready)
            self.assertEqual(incomplete.table_object_count, 1)
            self.assertEqual(incomplete.block_object_count, 3)
            self.assertTrue(workspace.parse_manifest_path(paper_id).exists())

            _write_matching_parse_manifest(workspace, paper_id)
            complete = client.inspect_bundle(paper_id)
            self.assertTrue(complete.manifest_complete)
            self.assertTrue(complete.parse_structured_ready)
            self.assertEqual(complete.table_object_count, 1)
            self.assertEqual(complete.block_object_count, 3)

    def test_parse_non_eligible_returns_skip_outcome_without_parse_rows(self) -> None:
        repository = InMemoryUpstreamAuthorityRepository()
        repository._run_paper_links[("run-1", "paper-a")] = {
            "run_id": "run-1",
            "paper_id": "paper-a",
            "parse_status": "pending",
        }
        repository._input_manifests[("run-1", "paper-a")] = {
            "run_id": "run-1",
            "paper_id": "paper-a",
            "parse_reuse_candidate": False,
            "manifest_payload": {
                "paper_id": "paper-a",
                "source_basis": "abstract_only",
                "parse_eligible": False,
                "normalized_pdf_path": None,
            },
        }

        result = PaperParseService(
            MineruClientRouter(local_client=LocalMineruBundleClient()),
        ).run(run_id="run-1", paper_id="paper-a", repository=repository)

        self.assertFalse(result.has_bundle)
        self.assertEqual(result.disposition, "skipped")
        self.assertEqual(result.parse_status, ParseStatus.NOT_APPLICABLE)
        self.assertEqual(result.reason, ParseStatus.NOT_APPLICABLE.value)
        snapshot = repository.snapshot()
        self.assertEqual(
            snapshot["run_paper_links_paper_retrieval"][0]["parse_status"],
            ParseStatus.NOT_APPLICABLE.value,
        )
        self.assertEqual(snapshot["paper_parses_mineru_structured_extraction"], [])
        self.assertEqual(snapshot["parse_bundles_mineru_structured_extraction"], [])

    def test_pipeline_abstract_only_skips_parse_and_structured_preprocess(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            workspace = PaperAssetWorkspace(Path(tmpdir))
            pipeline = ArchitectAdditionPipeline(
                repository=InMemoryUpstreamAuthorityRepository(),
                structured_repository=InMemoryStructuredPreprocessRepository(),
                intake_service=PaperIntakeService(
                    _StubRetrievalClient(_StubSeed(paper_id="paper-a", pdf_path=None))
                ),
                preprocess_service=PluginPreprocessService(workspace),
                parse_service=PaperParseService(
                    MineruClientRouter(local_client=LocalMineruBundleClient(workspace)),
                    workspace,
                ),
                structured_consumer=StructuredPreprocessConsumer(),
            )

            result = pipeline.seed_upstream_authority(
                run_id="run-1",
                query="demo",
                paper_ids=["paper-a"],
            )

            processed = result["processed_papers"][0]
            self.assertEqual(processed["parse_disposition"], "skipped")
            self.assertEqual(
                processed["parse_status"], ParseStatus.NOT_APPLICABLE.value
            )
            self.assertTrue(processed["structured_preprocess_skipped"])
            self.assertEqual(
                processed["structured_preprocess_skip_reason"],
                ParseStatus.NOT_APPLICABLE.value,
            )
            self.assertIsNone(processed["structured_preprocess_preview"])
            self.assertEqual(processed["structured_preprocess_row_counts"], {})
            upstream_snapshot = pipeline.repository.snapshot()
            self.assertEqual(
                upstream_snapshot["run_paper_links_paper_retrieval"][0]["parse_status"],
                ParseStatus.NOT_APPLICABLE.value,
            )
            self.assertEqual(
                upstream_snapshot["paper_parses_mineru_structured_extraction"], []
            )
            self.assertEqual(
                upstream_snapshot["parse_bundles_mineru_structured_extraction"], []
            )
            structured_counts = pipeline.structured_repository.count_rows_by_table(
                "run-1"
            )
            self.assertTrue(all(count == 0 for count in structured_counts.values()))

    def test_pipeline_structured_preprocess_rereads_db_authority_not_transient_bundle(
        self,
    ) -> None:
        class _MutatingParseService:
            def __init__(self, inner: PaperParseService) -> None:
                self._inner = inner
                self.mineru_router = inner.mineru_router

            def run(self, **kwargs):
                result = self._inner.run(**kwargs)
                assert result.bundle is not None
                result.bundle.workspace_path = "/tmp/not-the-db-authority"
                result.bundle.bundle_root = "/tmp/not-the-db-authority"
                result.bundle.files = ["full.md"]
                return result

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-db-handoff"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")
            parse_root = workspace.parse_root(paper_id)
            (parse_root / "images").mkdir(parents=True, exist_ok=True)
            (parse_root / "full.md").write_text("demo", encoding="utf-8")
            (parse_root / "content_list_v2.json").write_text(
                json.dumps(
                    [
                        [
                            {
                                "type": "paragraph",
                                "content": {
                                    "paragraph_content": [
                                        {"content": "DB handoff paragraph"}
                                    ]
                                },
                            }
                        ]
                    ]
                ),
                encoding="utf-8",
            )
            (parse_root / "layout.json").write_text("{}", encoding="utf-8")
            (parse_root / "page_1_content_list.json").write_text("[]", encoding="utf-8")
            (parse_root / "page_1_model.json").write_text("{}", encoding="utf-8")
            (parse_root / "images" / "fig-1.png").write_bytes(b"png")
            (parse_root / "result.zip").write_bytes(_build_structured_zip_bytes())
            manifest = _write_matching_parse_manifest(workspace, paper_id)

            repository = InMemoryUpstreamAuthorityRepository()
            repository.upsert_paper_parses_mineru_structured_extraction(
                PaperParsesMineruStructuredExtractionRecord(
                    id="parse-db-handoff",
                    paper_id=paper_id,
                    parse_provider="mineru",
                    parse_task_id=str(manifest["parse_task_id"]),
                    parse_batch_id=str(manifest["parse_batch_id"]),
                    parse_markdown_ready=bool(manifest["parse_markdown_ready"]),
                    parse_structured_ready=bool(manifest["parse_structured_ready"]),
                    bundle_root=str(manifest["bundle_root"]),
                    result_zip_path=str(manifest["result_zip_path"]),
                    workspace_path=str(manifest["workspace_path"]),
                    files=list(manifest["files"]),
                    structured_files=dict(manifest["structured_files"]),
                )
            )
            repository.upsert_parse_bundles_mineru_structured_extraction(
                ParseBundlesMineruStructuredExtractionRecord(
                    paper_id=paper_id,
                    parse_provider="mineru",
                    parse_task_id=str(manifest["parse_task_id"]),
                    parse_batch_id=str(manifest["parse_batch_id"]),
                    parse_markdown_ready=bool(manifest["parse_markdown_ready"]),
                    parse_structured_ready=bool(manifest["parse_structured_ready"]),
                    bundle_root=str(manifest["bundle_root"]),
                    result_zip_path=str(manifest["result_zip_path"]),
                    workspace_path=str(manifest["workspace_path"]),
                    files=list(manifest["files"]),
                    structured_files=dict(manifest["structured_files"]),
                    image_count=int(manifest["image_count"]),
                    table_object_count=int(manifest["table_object_count"]),
                    block_object_count=int(manifest["block_object_count"]),
                )
            )

            pipeline = ArchitectAdditionPipeline(
                repository=repository,
                structured_repository=InMemoryStructuredPreprocessRepository(),
                intake_service=PaperIntakeService(
                    _StubRetrievalClient(
                        _StubSeed(paper_id=paper_id, pdf_path=str(pdf_path))
                    )
                ),
                preprocess_service=PluginPreprocessService(workspace),
                parse_service=_MutatingParseService(
                    PaperParseService(
                        MineruClientRouter(
                            local_client=LocalMineruBundleClient(workspace)
                        ),
                        workspace,
                    )
                ),
                structured_consumer=StructuredPreprocessConsumer(),
            )

            result = pipeline.seed_upstream_authority(
                run_id="run-1",
                query="demo",
                paper_ids=[paper_id],
            )

            processed = result["processed_papers"][0]
            preview = processed["structured_preprocess_preview"]
            self.assertEqual(
                preview["workspace_path"], workspace.parse_root(paper_id).as_posix()
            )
            self.assertTrue(preview["ready_for_structured_preprocess"])
            structured_counts = pipeline.structured_repository.count_rows_by_table(
                "run-1"
            )
            self.assertGreater(
                structured_counts["canonical_text_nodes_physical_splitting"], 0
            )

    def test_pipeline_fails_closed_when_db_authority_is_missing_even_if_parse_returns_bundle(
        self,
    ) -> None:
        class _NonPersistingParseService:
            def __init__(self, workspace: PaperAssetWorkspace) -> None:
                self.mineru_router = type(
                    "Router", (), {"summarize_settings": lambda self: {}}
                )()
                self._workspace = workspace

            def run(self, **kwargs):
                paper_id = kwargs["paper_id"]
                parse_root = self._workspace.parse_root(paper_id)
                return PaperParseResult(
                    paper_id=paper_id,
                    parse_status=ParseStatus.READY,
                    disposition="bundle_ready",
                    bundle=ParseBundlesMineruStructuredExtractionRecord(
                        paper_id=paper_id,
                        parse_provider="mineru",
                        parse_task_id="task-missing-db",
                        parse_batch_id="batch-missing-db",
                        parse_markdown_ready=True,
                        parse_structured_ready=True,
                        bundle_root=parse_root.as_posix(),
                        result_zip_path=(parse_root / "result.zip").as_posix(),
                        workspace_path=parse_root.as_posix(),
                        files=[
                            "full.md",
                            "content_list_v2.json",
                            "layout.json",
                            "page_1_content_list.json",
                            "page_1_model.json",
                        ],
                        structured_files={
                            "markdown": "full.md",
                            "content_list_v2": "content_list_v2.json",
                            "flat_content_lists": ["page_1_content_list.json"],
                            "layout": "layout.json",
                            "model_jsons": ["page_1_model.json"],
                            "images_dir": "images",
                        },
                        image_count=0,
                        table_object_count=1,
                        block_object_count=1,
                    ),
                )

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-missing-db"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 demo")

            pipeline = ArchitectAdditionPipeline(
                repository=InMemoryUpstreamAuthorityRepository(),
                structured_repository=InMemoryStructuredPreprocessRepository(),
                intake_service=PaperIntakeService(
                    _StubRetrievalClient(
                        _StubSeed(paper_id=paper_id, pdf_path=str(pdf_path))
                    )
                ),
                preprocess_service=PluginPreprocessService(workspace),
                parse_service=_NonPersistingParseService(workspace),
                structured_consumer=StructuredPreprocessConsumer(),
            )

            with self.assertRaisesRegex(
                RuntimeError, f"missing_structured_preprocess_authority:{paper_id}"
            ):
                pipeline.seed_upstream_authority(
                    run_id="run-1",
                    query="demo",
                    paper_ids=[paper_id],
                )

    def test_parse_live_route_normalizes_manifest_and_updates_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-live"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 live")

            repository = InMemoryUpstreamAuthorityRepository()
            repository._run_paper_links[("run-1", paper_id)] = {
                "run_id": "run-1",
                "paper_id": paper_id,
                "parse_status": "pending",
            }
            repository._input_manifests[("run-1", paper_id)] = {
                "run_id": "run-1",
                "paper_id": paper_id,
                "parse_reuse_candidate": False,
                "manifest_payload": {
                    "paper_id": paper_id,
                    "source_basis": "full_text",
                    "parse_eligible": True,
                    "normalized_pdf_path": str(pdf_path.relative_to(root)),
                },
            }

            router = MineruClientRouter(
                settings=MineruSettings(
                    provider="mineru",
                    base_url="https://example.test",
                    model="vlm",
                    api_key="token",
                    mode="precise",
                    poll_interval_sec=1,
                    request_timeout_sec=30,
                ),
                local_client=LocalMineruBundleClient(workspace),
                live_client=_StubLiveMineruPreciseClient(_build_structured_zip_bytes()),
            )
            result = PaperParseService(router, workspace).run(
                run_id="run-1",
                paper_id=paper_id,
                repository=repository,
                parse_reuse_candidate=False,
            )

            self.assertIsNotNone(result.bundle)
            assert result.bundle is not None
            self.assertEqual(result.parse_status, ParseStatus.READY)
            self.assertTrue(result.bundle.parse_structured_ready)
            self.assertEqual(
                repository.snapshot()["run_paper_links_paper_retrieval"][0][
                    "parse_status"
                ],
                ParseStatus.READY.value,
            )
            manifest = json.loads(
                workspace.parse_manifest_path(paper_id).read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["structured_files"]["images_dir"], "images")
            self.assertIn(
                "page_1_model.json", manifest["structured_files"]["model_jsons"]
            )

    def test_parse_live_route_flattens_nested_mineru_bundle_into_formal_root(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            paper_id = "paper-nested"
            workspace = PaperAssetWorkspace(root)
            pdf_path = workspace.content_pdf_path(paper_id)
            pdf_path.parent.mkdir(parents=True, exist_ok=True)
            pdf_path.write_bytes(b"%PDF-1.4 nested")

            repository = InMemoryUpstreamAuthorityRepository()
            repository._run_paper_links[("run-1", paper_id)] = {
                "run_id": "run-1",
                "paper_id": paper_id,
                "parse_status": "pending",
            }
            repository._input_manifests[("run-1", paper_id)] = {
                "run_id": "run-1",
                "paper_id": paper_id,
                "parse_reuse_candidate": False,
                "manifest_payload": {
                    "paper_id": paper_id,
                    "source_basis": "full_text",
                    "parse_eligible": True,
                    "normalized_pdf_path": str(pdf_path.relative_to(root)),
                },
            }

            router = MineruClientRouter(
                settings=MineruSettings(
                    provider="mineru",
                    base_url="https://example.test",
                    model="vlm",
                    api_key="token",
                    mode="precise",
                    poll_interval_sec=1,
                    request_timeout_sec=30,
                ),
                local_client=LocalMineruBundleClient(workspace),
                live_client=_StubLiveMineruPreciseClient(
                    _build_nested_structured_zip_bytes()
                ),
            )

            result = PaperParseService(router, workspace).run(
                run_id="run-1",
                paper_id=paper_id,
                repository=repository,
                parse_reuse_candidate=False,
            )

            self.assertIsNotNone(result.bundle)
            assert result.bundle is not None
            self.assertTrue(result.bundle.parse_structured_ready)
            self.assertTrue(workspace.parse_root(paper_id).joinpath("full.md").exists())
            self.assertTrue(
                workspace.parse_root(paper_id).joinpath("content_list_v2.json").exists()
            )
            self.assertTrue(
                workspace.parse_root(paper_id).joinpath("images", "fig-1.png").exists()
            )
            self.assertFalse(
                workspace.parse_root(paper_id).joinpath("mineru-output").exists()
            )
            self.assertIn("full.md", result.bundle.files)
            self.assertNotIn("mineru-output/full.md", result.bundle.files)


if __name__ == "__main__":
    unittest.main()
