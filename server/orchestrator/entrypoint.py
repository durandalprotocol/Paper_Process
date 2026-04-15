from __future__ import annotations

import argparse
import json
from pathlib import Path

from server.api.app import build_app_metadata
from server.infrastructure.clients.local_retrieval import LocalPaperAssetRetrievalClient
from server.infrastructure.db.models.upstream_authority import upstream_table_specs
from server.orchestrator.pipeline import ArchitectAdditionPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m server.orchestrator.entrypoint")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("skeleton-status")
    subparsers.add_parser("schema-plan")

    demo = subparsers.add_parser("demo-upstream")
    demo.add_argument("--run-id", required=True)
    demo.add_argument("--query", required=True)
    demo.add_argument("--prefer-paper-id")

    topic = subparsers.add_parser("run-topic")
    topic.add_argument("--run-id", required=True)
    topic.add_argument("--query", required=True)
    topic.add_argument("--paper-limit", type=int, default=10)
    topic.add_argument(
        "--retrieval-source",
        choices=["pubmed", "local_paper_assets"],
        default="pubmed",
    )
    topic.add_argument("--paper-ids-file")
    return parser


def _load_paper_ids(path: str | None) -> list[str] | None:
    if not path:
        return None
    payload = Path(path).read_text(encoding="utf-8")
    paper_ids = [line.strip() for line in payload.splitlines() if line.strip()]
    return paper_ids or None


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "skeleton-status":
        print(json.dumps(build_app_metadata(), ensure_ascii=False, indent=2))
        return
    if args.command == "schema-plan":
        payload = {
            "table_count": len(upstream_table_specs()),
            "tables": [
                {
                    "name": table.name,
                    "unique_keys": [list(key) for key in table.unique_keys],
                    "columns": [
                        {
                            "name": column.name,
                            "db_type": column.db_type,
                            "required": column.required,
                        }
                        for column in table.columns
                    ],
                }
                for table in upstream_table_specs()
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    retrieval_client = (
        LocalPaperAssetRetrievalClient()
        if getattr(args, "retrieval_source", "pubmed") == "local_paper_assets"
        else None
    )
    pipeline = ArchitectAdditionPipeline.build(retrieval_client=retrieval_client)
    if args.command == "demo-upstream":
        payload = pipeline.run_demo(
            run_id=args.run_id,
            query=args.query,
            prefer_paper_id=args.prefer_paper_id,
        )
    else:
        paper_ids = _load_paper_ids(args.paper_ids_file)
        payload = pipeline.run_topic_research(
            run_id=args.run_id,
            query=args.query,
            paper_limit=args.paper_limit,
            paper_ids=paper_ids,
            retrieval_source=args.retrieval_source,
        )
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
