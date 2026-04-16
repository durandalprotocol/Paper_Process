from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from server.core.db_runtime import load_database_runtime_config
from server.core.json_io import write_json
from server.core.settings import load_settings
from server.infrastructure.clients.pubmed_client import PubMedPaperRetrievalClient
from server.infrastructure.clients.mineru_client import (
    LocalMineruBundleClient,
    MineruClientRouter,
)
from server.infrastructure.db.models.upstream_authority import table_names
from server.infrastructure.db.models.analysis_results import (
    analysis_results_table_specs,
)
from server.infrastructure.db.repositories.analysis_results import (
    InMemoryAnalysisRepository,
    PostgresAnalysisRepository,
)
from server.infrastructure.db.repositories.upstream_authority import (
    InMemoryUpstreamAuthorityRepository,
    PostgresUpstreamAuthorityRepository,
)
from server.infrastructure.db.repositories.structured_preprocess import (
    InMemoryStructuredPreprocessRepository,
    PostgresStructuredPreprocessRepository,
)
from server.infrastructure.storage.paper_assets import PaperAssetWorkspace
from server.stages.claim_relation_build.service import ClaimRelationBuildService
from server.stages.final_claim_extract.service import FinalClaimExtractService
from server.stages.paper_intake.service import (
    PaperIntakeBlockedError,
    PaperIntakeService,
)
from server.stages.paper_parse.service import PaperParseService
from server.stages.plugin_preprocess.service import PluginPreprocessService
from server.stages.report_assemble.service import ReportAssembleService
from server.stages.report_assemble.final_report_assembly import build_final_report
from server.stages.structured_preprocess.consumer import (
    StructuredPreprocessBlockedError,
    StructuredPreprocessConsumer,
    empty_structured_preprocess_outputs,
)


_PHASE1_OUTPUT_NAMES = tuple(
    spec.output_name
    for spec in analysis_results_table_specs()
    if spec.schema == "phase1"
)
_PHASE2_OUTPUT_NAMES = tuple(
    spec.output_name
    for spec in analysis_results_table_specs()
    if spec.schema == "phase2"
)


def _empty_analysis_outputs() -> dict[str, list[dict[str, object]]]:
    return {spec.output_name: [] for spec in analysis_results_table_specs()}


def _structured_blocked_report_outputs(
    *,
    run_id: str,
    papers: list[dict[str, object]],
    failure_reason: str,
) -> dict[str, list[dict[str, object]]]:
    return build_final_report(
        run_id=run_id,
        papers=papers,
        clusters=[],
        cluster_blockers=[],
        cluster_members=[],
        cluster_details=[],
        matrix_rows=[],
        controversies=[],
        controversy_blockers=[],
        final_evidences=[],
        confidence_scores=[],
        report_status_override="blocked",
        failure_reason_override=failure_reason,
    )


def _paper_retrieval_blocked_report_outputs(
    *,
    run_id: str,
    failure_reason: str,
) -> dict[str, list[dict[str, object]]]:
    return build_final_report(
        run_id=run_id,
        papers=[],
        clusters=[],
        cluster_blockers=[],
        cluster_members=[],
        cluster_details=[],
        matrix_rows=[],
        controversies=[],
        controversy_blockers=[],
        final_evidences=[],
        confidence_scores=[],
        report_status_override="blocked",
        failure_reason_override=failure_reason,
    )


@dataclass
class ArchitectAdditionPipeline:
    repository: object
    structured_repository: object
    intake_service: PaperIntakeService
    preprocess_service: PluginPreprocessService
    parse_service: PaperParseService
    structured_consumer: StructuredPreprocessConsumer
    final_claim_extract_service: FinalClaimExtractService
    claim_relation_build_service: ClaimRelationBuildService
    report_assemble_service: ReportAssembleService
    analysis_repository: InMemoryAnalysisRepository | PostgresAnalysisRepository
    workspace: PaperAssetWorkspace

    @classmethod
    def build(
        cls,
        *,
        paper_assets_root: Path | None = None,
        repository_mode: str | None = None,
        retrieval_client: object | None = None,
    ) -> "ArchitectAdditionPipeline":
        settings = load_settings()
        resolved_paper_assets_root = paper_assets_root or settings.paper_assets_root
        runtime_root = None
        if resolved_paper_assets_root.resolve() == settings.paper_assets_root.resolve():
            runtime_root = settings.paper_assets_runtime_root
        workspace = PaperAssetWorkspace(
            resolved_paper_assets_root,
            runtime_root=runtime_root,
        )
        database_ready = load_database_runtime_config(strict=False).configured
        resolved_repository_mode = (
            repository_mode or settings.upstream_repository_mode
        ).lower()
        if resolved_repository_mode == "postgres" or (
            resolved_repository_mode == "auto" and database_ready
        ):
            repository: object = PostgresUpstreamAuthorityRepository()
            structured_repository: object = PostgresStructuredPreprocessRepository()
            analysis_repository: (
                InMemoryAnalysisRepository | PostgresAnalysisRepository
            ) = PostgresAnalysisRepository()
        else:
            repository = InMemoryUpstreamAuthorityRepository()
            structured_repository = InMemoryStructuredPreprocessRepository()
            analysis_repository = InMemoryAnalysisRepository()
        return cls(
            repository=repository,
            structured_repository=structured_repository,
            intake_service=PaperIntakeService(
                retrieval_client or PubMedPaperRetrievalClient(),
                workspace,
            ),
            preprocess_service=PluginPreprocessService(workspace),
            parse_service=PaperParseService(
                MineruClientRouter(local_client=LocalMineruBundleClient(workspace)),
                workspace,
            ),
            structured_consumer=StructuredPreprocessConsumer(),
            final_claim_extract_service=FinalClaimExtractService(),
            claim_relation_build_service=ClaimRelationBuildService(),
            report_assemble_service=ReportAssembleService(),
            analysis_repository=analysis_repository,
            workspace=workspace,
        )

    def seed_upstream_authority(
        self,
        *,
        run_id: str,
        query: str,
        paper_limit: int | None = None,
        prefer_paper_id: str | None = None,
        paper_ids: list[str] | None = None,
    ) -> dict[str, object]:
        resolved_limit = paper_limit or max(1, len(paper_ids or [])) or 1
        from server.stages.structured_preprocess.provider_gateway import (
            build_structured_preprocess_provider_context,
        )

        provider_context = build_structured_preprocess_provider_context(
            probe_l1_route=False
        )
        papers = self.intake_service.run(
            run_id=run_id,
            query=query,
            repository=self.repository,
            prefer_paper_id=prefer_paper_id,
            paper_ids=paper_ids,
            limit=resolved_limit,
        )
        processed_papers: list[dict[str, object]] = []
        structured_preprocess_blockers: list[dict[str, object]] = []
        for paper in papers:
            parse_input = self.preprocess_service.run(
                run_id=run_id,
                paper_id=paper.paper_id,
                repository=self.repository,
            )
            try:
                parse_result = self.parse_service.run(
                    run_id=run_id,
                    paper_id=paper.paper_id,
                    repository=self.repository,
                    parse_reuse_candidate=parse_input.parse_reuse_candidate,
                )
            except Exception as exc:  # noqa: BLE001
                parse_result = None
                parse_failure_reason = str(exc)
            else:
                parse_failure_reason = None
            processed_payload = {
                "paper_id": paper.paper_id,
                "parse_input_manifest_id": parse_input.input_manifest_id,
                "parse_disposition": (
                    parse_result.disposition if parse_result else "parse_failed"
                ),
                "parse_status": (
                    parse_result.parse_status.value if parse_result else "failed"
                ),
                "parse_bundle_present": bool(parse_result and parse_result.has_bundle),
                "structured_preprocess_skipped": not bool(
                    parse_result and parse_result.has_bundle
                ),
                "structured_preprocess_skip_reason": (
                    parse_result.reason
                    if parse_result and not parse_result.has_bundle
                    else parse_failure_reason
                ),
            }
            if parse_result and parse_result.bundle:
                try:
                    structured_outputs = self.structured_consumer.run(
                        run_id=run_id,
                        paper_id=paper.paper_id,
                        upstream_repository=self.repository,
                        repository=self.structured_repository,
                        provider_context=provider_context,
                    )
                except StructuredPreprocessBlockedError as exc:
                    self.structured_repository.replace_paper_outputs(
                        run_id,
                        paper.paper_id,
                        empty_structured_preprocess_outputs(),
                    )
                    blocker = {
                        "paper_id": paper.paper_id,
                        "failure_reason": exc.failure_reason,
                        "provider_route": exc.route_summary,
                    }
                    structured_preprocess_blockers.append(blocker)
                    processed_payload["structured_preprocess_preview"] = None
                    processed_payload["structured_preprocess_row_counts"] = {}
                    processed_payload["structured_preprocess_blocked"] = True
                    processed_payload["structured_preprocess_failure_reason"] = (
                        exc.failure_reason
                    )
                    processed_payload["structured_preprocess_provider_route"] = (
                        exc.route_summary
                    )
                else:
                    processed_payload["structured_preprocess_preview"] = (
                        self.structured_consumer.preview(
                            paper_id=paper.paper_id,
                            upstream_repository=self.repository,
                        )
                    )
                    processed_payload["structured_preprocess_row_counts"] = (
                        structured_outputs.count_summary()
                    )
                    processed_payload["structured_preprocess_blocked"] = False
                    processed_payload["structured_preprocess_failure_reason"] = ""
                    processed_payload["structured_preprocess_provider_route"] = (
                        provider_context.l1_route_summary()
                    )
            else:
                processed_payload["structured_preprocess_preview"] = None
                processed_payload["structured_preprocess_row_counts"] = {}
                processed_payload["structured_preprocess_blocked"] = False
                processed_payload["structured_preprocess_failure_reason"] = ""
                processed_payload["structured_preprocess_provider_route"] = (
                    provider_context.l1_route_summary()
                )
            processed_papers.append(processed_payload)
        return {
            "run_id": run_id,
            "matched_papers": len(processed_papers),
            "paper_ids": [item["paper_id"] for item in processed_papers],
            "processed_papers": processed_papers,
            "structured_preprocess_blockers": structured_preprocess_blockers,
            "structured_preprocess_provider_route": provider_context.l1_route_summary(),
            "authority_tables": table_names(),
        }

    def run_demo(
        self, *, run_id: str, query: str, prefer_paper_id: str | None = None
    ) -> dict[str, object]:
        result = self.seed_upstream_authority(
            run_id=run_id,
            query=query,
            prefer_paper_id=prefer_paper_id,
        )
        if not result["matched_papers"]:
            return {
                "run_id": run_id,
                "query": query,
                "matched_papers": 0,
                "authority_tables": table_names(),
            }
        snapshot = self.repository.snapshot()
        return {
            "run_id": run_id,
            "query": query,
            "matched_papers": result["matched_papers"],
            "paper_id": result["paper_ids"][0],
            "authority_tables": table_names(),
            "repository_kind": type(self.repository).__name__,
            "mineru_settings": self.parse_service.mineru_router.summarize_settings(),
            "structured_preprocess_preview": result["processed_papers"][0][
                "structured_preprocess_preview"
            ],
            "structured_preprocess_row_counts": result["processed_papers"][0][
                "structured_preprocess_row_counts"
            ],
            "table_row_counts": {key: len(value) for key, value in snapshot.items()},
            "snapshot": snapshot,
        }

    def run_topic_research(
        self,
        *,
        run_id: str,
        query: str,
        paper_limit: int = 10,
        paper_ids: list[str] | None = None,
        retrieval_source: str = "pubmed",
    ) -> dict[str, object]:
        debug_dir = load_settings().runs_root / run_id / "debug"
        debug_dir.mkdir(parents=True, exist_ok=True)
        retrieval_context_path = write_json(
            debug_dir / "retrieval-context.json",
            {
                "run_id": run_id,
                "query": query,
                "paper_limit": paper_limit,
                "paper_ids": paper_ids or [],
                "retrieval_source": retrieval_source,
            },
        )
        try:
            upstream_result = self.seed_upstream_authority(
                run_id=run_id,
                query=query,
                paper_limit=paper_limit,
                paper_ids=paper_ids,
            )
        except PaperIntakeBlockedError as exc:
            upstream_snapshot = self.repository.snapshot()
            structured_snapshot = self.structured_repository.snapshot()
            report_outputs = _paper_retrieval_blocked_report_outputs(
                run_id=run_id,
                failure_reason=exc.failure_reason,
            )
            analysis_outputs = _empty_analysis_outputs()
            analysis_outputs.update(report_outputs)
            self.analysis_repository.replace_run_outputs(run_id, analysis_outputs)
            analysis_snapshot = self.analysis_repository.snapshot()
            paper_retrieval_blocker_path = write_json(
                debug_dir / "paper-retrieval-blocker.json",
                {
                    "run_id": run_id,
                    "query": query,
                    "paper_limit": paper_limit,
                    "paper_ids": paper_ids or [],
                    "retrieval_source": exc.retrieval_source,
                    "failure_reason": exc.failure_reason,
                },
            )
            upstream_snapshot_path = write_json(
                debug_dir / "upstream-snapshot.json", upstream_snapshot
            )
            structured_snapshot_path = write_json(
                debug_dir / "structured-snapshot.json", structured_snapshot
            )
            analysis_snapshot_path = write_json(
                debug_dir / "analysis-snapshot.json", analysis_snapshot
            )
            final_report = report_outputs["final_reports_final_report_assembly"][0]
            return {
                "run_id": run_id,
                "query": query,
                "retrieval_source": exc.retrieval_source,
                "validation_scope": "full_chain_authoritative_run",
                "full_chain_authoritative_input": True,
                "matched_papers": 0,
                "paper_ids": [],
                "retrieved_papers": [],
                "authority_tables": table_names(),
                "paper_retrieval_blocked": True,
                "paper_retrieval_blocker": {
                    "run_id": run_id,
                    "retrieval_source": exc.retrieval_source,
                    "failure_reason": exc.failure_reason,
                },
                "structured_preprocess_provider_route": None,
                "structured_preprocess_blockers": [],
                "structured_table_counts": self.structured_repository.count_rows_by_table(
                    run_id
                ),
                "analysis_table_counts": self.analysis_repository.count_rows_by_table(
                    run_id
                ),
                "report_status": final_report["report_status"],
                "failure_reason": final_report["failure_reason"],
                "final_report_output_path": final_report["output_path"],
                "final_report_preview": str(final_report["full_report"]).splitlines()[
                    :20
                ],
                "snapshot_paths": {
                    "retrieval_context": str(retrieval_context_path),
                    "paper_retrieval_blocker": str(paper_retrieval_blocker_path),
                    "upstream": str(upstream_snapshot_path),
                    "structured": str(structured_snapshot_path),
                    "analysis": str(analysis_snapshot_path),
                },
            }
        current_paper_ids = {str(item) for item in upstream_result["paper_ids"]}
        authoritative_paper_ids_path = write_json(
            debug_dir / "authoritative-paper-ids.json",
            {
                "run_id": run_id,
                "retrieval_source": retrieval_source,
                "paper_ids": upstream_result["paper_ids"],
            },
        )
        prune_structured_outputs = getattr(
            self.structured_repository, "prune_run_to_paper_ids", None
        )
        if callable(prune_structured_outputs):
            prune_structured_outputs(run_id, sorted(current_paper_ids))
        upstream_snapshot = self.repository.snapshot()
        structured_snapshot = self.structured_repository.snapshot()
        papers_by_id = {
            str(row.get("paper_id") or ""): row
            for row in upstream_snapshot.get("papers_paper_retrieval", [])
            if str(row.get("paper_id") or "") in current_paper_ids
        }
        contents_by_paper_id = {
            str(row.get("paper_id") or ""): row
            for row in upstream_snapshot.get("paper_contents_content_acquisition", [])
            if str(row.get("paper_id") or "") in current_paper_ids
        }
        papers = [
            {
                **papers_by_id[paper_id],
                "source_basis": contents_by_paper_id.get(paper_id, {}).get(
                    "source_basis"
                ),
            }
            for paper_id in upstream_result["paper_ids"]
            if paper_id in papers_by_id
        ]
        structured_blockers = list(
            upstream_result.get("structured_preprocess_blockers") or []
        )
        if structured_blockers:
            structured_snapshot = self.structured_repository.snapshot()
            report_failure_reason = str(
                structured_blockers[0].get("failure_reason")
                or "structured_preprocess_provider_failure"
            )
            report_outputs = _structured_blocked_report_outputs(
                run_id=run_id,
                papers=papers,
                failure_reason=report_failure_reason,
            )
            analysis_outputs = _empty_analysis_outputs()
            analysis_outputs.update(report_outputs)
            self.analysis_repository.replace_run_outputs(run_id, analysis_outputs)
            analysis_snapshot = self.analysis_repository.snapshot()
            upstream_snapshot_path = write_json(
                debug_dir / "upstream-snapshot.json", upstream_snapshot
            )
            structured_snapshot_path = write_json(
                debug_dir / "structured-snapshot.json", structured_snapshot
            )
            analysis_snapshot_path = write_json(
                debug_dir / "analysis-snapshot.json", analysis_snapshot
            )
            structured_blockers_path = write_json(
                debug_dir / "structured-blockers.json",
                {"run_id": run_id, "blockers": structured_blockers},
            )
            final_report = report_outputs["final_reports_final_report_assembly"][0]
            return {
                "run_id": run_id,
                "query": query,
                "retrieval_source": retrieval_source,
                "validation_scope": "full_chain_authoritative_run",
                "full_chain_authoritative_input": True,
                "matched_papers": upstream_result["matched_papers"],
                "paper_ids": upstream_result["paper_ids"],
                "retrieved_papers": [
                    {
                        "paper_id": row["paper_id"],
                        "pmid": row.get("pmid"),
                        "title": row.get("title"),
                    }
                    for row in papers
                ],
                "authority_tables": table_names(),
                "structured_preprocess_provider_route": upstream_result.get(
                    "structured_preprocess_provider_route"
                ),
                "structured_preprocess_blockers": structured_blockers,
                "structured_table_counts": self.structured_repository.count_rows_by_table(
                    run_id
                ),
                "analysis_table_counts": self.analysis_repository.count_rows_by_table(
                    run_id
                ),
                "report_status": final_report["report_status"],
                "failure_reason": final_report["failure_reason"],
                "final_report_output_path": final_report["output_path"],
                "final_report_preview": str(final_report["full_report"]).splitlines()[
                    :20
                ],
                "snapshot_paths": {
                    "retrieval_context": str(retrieval_context_path),
                    "authoritative_paper_ids": str(authoritative_paper_ids_path),
                    "structured_blockers": str(structured_blockers_path),
                    "upstream": str(upstream_snapshot_path),
                    "structured": str(structured_snapshot_path),
                    "analysis": str(analysis_snapshot_path),
                },
            }
        fused_chunks = [
            row
            for row in structured_snapshot.get("fused_chunks_chunk_fusion", [])
            if row.get("run_id") == run_id
            and str(row.get("paper_id") or "") in current_paper_ids
        ]
        final_claim_extract_outputs = self.final_claim_extract_service.run(
            run_id=run_id,
            papers=papers,
            fused_chunks=fused_chunks,
            clean_tables=[
                row
                for row in structured_snapshot.get("clean_tables_table_structuring", [])
                if row.get("run_id") == run_id
                and str(row.get("paper_id") or "") in current_paper_ids
            ],
            clean_images=[
                row
                for row in structured_snapshot.get(
                    "clean_images_image_understanding", []
                )
                if row.get("run_id") == run_id
                and str(row.get("paper_id") or "") in current_paper_ids
            ],
            cross_source_flags=[
                row
                for row in structured_snapshot.get(
                    "cross_source_flags_cross_source_validation", []
                )
                if row.get("run_id") == run_id
                and str(row.get("paper_id") or "") in current_paper_ids
            ],
        )
        ensure_context = getattr(self.analysis_repository, "ensure_context", None)
        if callable(ensure_context):
            ensure_context(run_id, papers)
        self.analysis_repository.replace_run_outputs(
            run_id, final_claim_extract_outputs
        )
        fetch_run_outputs = getattr(self.analysis_repository, "fetch_run_outputs", None)
        if callable(fetch_run_outputs):
            final_claim_extract_outputs = fetch_run_outputs(
                run_id,
                output_names=_PHASE1_OUTPUT_NAMES,
            )
        claim_relation_outputs = self.claim_relation_build_service.run(
            run_id=run_id,
            papers=papers,
            final_claim_extract_outputs=final_claim_extract_outputs,
            coverage_gaps=final_claim_extract_outputs[
                "coverage_gaps_embedding_cluster_recall"
            ],
            cross_source_flags=[
                row
                for row in structured_snapshot.get(
                    "cross_source_flags_cross_source_validation", []
                )
                if row.get("run_id") == run_id
                and str(row.get("paper_id") or "") in current_paper_ids
            ],
        )
        self.analysis_repository.replace_run_outputs(run_id, claim_relation_outputs)
        if callable(fetch_run_outputs):
            claim_relation_outputs = fetch_run_outputs(
                run_id,
                output_names=_PHASE2_OUTPUT_NAMES,
            )
        report_outputs = self.report_assemble_service.run(
            run_id=run_id,
            papers=papers,
            final_claim_extract_outputs=final_claim_extract_outputs,
            claim_relation_outputs=claim_relation_outputs,
        )
        analysis_outputs = {
            **final_claim_extract_outputs,
            **claim_relation_outputs,
            **report_outputs,
        }
        self.analysis_repository.replace_run_outputs(run_id, analysis_outputs)
        analysis_snapshot = self.analysis_repository.snapshot()
        upstream_snapshot_path = write_json(
            debug_dir / "upstream-snapshot.json", upstream_snapshot
        )
        structured_snapshot_path = write_json(
            debug_dir / "structured-snapshot.json", structured_snapshot
        )
        analysis_snapshot_path = write_json(
            debug_dir / "analysis-snapshot.json", analysis_snapshot
        )
        final_report = report_outputs["final_reports_final_report_assembly"][0]
        run_links = [
            row
            for row in upstream_snapshot.get("run_paper_links_paper_retrieval", [])
            if str(row.get("run_id") or "") == run_id
            and str(row.get("paper_id") or "") in current_paper_ids
        ]
        content_rows = {
            str(row.get("paper_id") or ""): row
            for row in upstream_snapshot.get("paper_contents_content_acquisition", [])
            if str(row.get("paper_id") or "") in current_paper_ids
        }
        content_status_counts = Counter(
            str(row.get("content_status") or "unknown") for row in run_links
        )
        source_basis_counts = Counter(
            str(row.get("source_basis") or "unknown") for row in run_links
        )
        parse_status_counts = Counter(
            str(row.get("parse_status") or "unknown") for row in run_links
        )
        return {
            "run_id": run_id,
            "query": query,
            "retrieval_source": retrieval_source,
            "validation_scope": "full_chain_authoritative_run",
            "full_chain_authoritative_input": True,
            "matched_papers": upstream_result["matched_papers"],
            "paper_ids": upstream_result["paper_ids"],
            "retrieved_papers": [
                {
                    "paper_id": row["paper_id"],
                    "pmid": row.get("pmid"),
                    "title": row.get("title"),
                }
                for row in papers
            ],
            "upstream_authoritative_input_summary": {
                "source_basis_counts": dict(source_basis_counts),
                "content_status_counts": dict(content_status_counts),
                "parse_status_counts": dict(parse_status_counts),
                "paper_level": [
                    {
                        "paper_id": row["paper_id"],
                        "pmid": papers_by_id.get(row["paper_id"], {}).get("pmid"),
                        "title": papers_by_id.get(row["paper_id"], {}).get("title"),
                        "source_basis": row.get("source_basis"),
                        "content_status": row.get("content_status"),
                        "parse_status": row.get("parse_status"),
                        "provider": content_rows.get(row["paper_id"], {}).get(
                            "provider"
                        ),
                        "pdf_object_key_present": bool(
                            content_rows.get(row["paper_id"], {}).get("pdf_object_key")
                        ),
                    }
                    for row in sorted(
                        run_links,
                        key=lambda item: int(item.get("retrieval_rank") or 0),
                    )
                ],
            },
            "authority_tables": table_names(),
            "structured_table_counts": self.structured_repository.count_rows_by_table(
                run_id
            ),
            "analysis_table_counts": self.analysis_repository.count_rows_by_table(
                run_id
            ),
            "report_status": final_report["report_status"],
            "failure_reason": final_report["failure_reason"],
            "final_report_output_path": final_report["output_path"],
            "final_report_preview": str(final_report["full_report"]).splitlines()[:20],
            "snapshot_paths": {
                "retrieval_context": str(retrieval_context_path),
                "authoritative_paper_ids": str(authoritative_paper_ids_path),
                "upstream": str(upstream_snapshot_path),
                "structured": str(structured_snapshot_path),
                "analysis": str(analysis_snapshot_path),
            },
        }
