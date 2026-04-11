from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from paper_claim_graph.db.base import BaseRepository, RepositorySurface, TableBinding


def _decode_jsonb_payload(value):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, memoryview):
        value = value.tobytes().decode("utf-8")
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    if isinstance(value, str):
        return json.loads(value)
    return value


def _json_dumps(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _row_payloads(cursor) -> list[dict[str, Any]]:
    return [_decode_jsonb_payload(row[0]) for row in cursor.fetchall()]


def _infer_phase1_paper_id(payload: dict[str, Any], *, id_column: str) -> str:
    direct = str(payload.get("paper_id") or "").strip()
    if direct:
        return direct
    candidates = [
        payload.get(id_column),
        payload.get("registry_id"),
        payload.get("normalized_claim_id"),
        payload.get("reviewed_claim_id"),
        payload.get("final_claim_id"),
        payload.get("context_claim_id"),
        payload.get("context_evidence_id"),
        payload.get("final_evidence_id"),
        payload.get("claim_id"),
    ]
    for candidate in candidates:
        token = str(candidate or "").strip()
        if token and ":" in token:
            return token.split(":", 1)[0]
    return ""


def _fallback_phase1_object_id(
    payload: dict[str, Any], *, group_name: str, id_column: str, order_index: int
) -> str:
    direct = str(payload.get(id_column) or "").strip()
    if direct:
        return direct
    fallback_keys = {
        "entity_registry": ("registry_id",),
        "entity_registry_claim_links": (
            "link_id",
            "registry_id",
            "normalized_claim_id",
        ),
        "final_release_checks": (
            "final_release_check_id",
            "claim_id",
            "reviewed_claim_id",
        ),
        "context_claims": ("context_claim_id", "claim_id"),
        "context_evidences": ("context_evidence_id", "evidence_id"),
        "final_claims": ("final_claim_id", "claim_id"),
        "final_evidences": ("final_evidence_id", "evidence_id"),
    }
    for key in fallback_keys.get(group_name, (id_column,)):
        candidate = str(payload.get(key) or "").strip()
        if candidate:
            payload[id_column] = candidate
            return candidate
    if group_name == "entity_registry_claim_links":
        candidate = (
            f"{payload.get('registry_id') or 'registry'}"
            f"::{payload.get('normalized_claim_id') or order_index}"
        )
        payload[id_column] = candidate
        return candidate
    return ""


class Phase1Repository(BaseRepository):
    surface = RepositorySurface(
        repository="Phase1Repository",
        tables=(
            TableBinding(
                "phase1",
                "paper_extractions",
                "Legacy per-paper runtime payload projection",
            ),
            TableBinding(
                "phase1", "graph_artifacts", "Legacy phase1 artifact projection surface"
            ),
            TableBinding(
                "phase1",
                "entity_registry_claim_normalization",
                "Authoritative entity registry rows",
            ),
            TableBinding(
                "phase1",
                "entity_registry_claim_links_claim_normalization",
                "Entity-to-claim lineage rows",
            ),
            TableBinding(
                "phase1",
                "final_release_checks_review_application",
                "Authoritative final gate trace rows",
            ),
            TableBinding(
                "phase1",
                "context_claims_reference_context",
                "Authoritative context claim rows",
            ),
            TableBinding(
                "phase1",
                "context_evidences_reference_context",
                "Authoritative context evidence rows",
            ),
            TableBinding(
                "phase1",
                "final_claims_semantic_deduplication",
                "Authoritative final claim rows",
            ),
            TableBinding(
                "phase1",
                "final_evidences_semantic_deduplication",
                "Authoritative final evidence rows",
            ),
        ),
        notes=(
            "Phase1 authoritative consumption must come from PRD-named object tables.",
            "Legacy blob tables remain projection/debug surfaces only.",
        ),
    )

    _OBJECT_TABLES: dict[str, tuple[str, str]] = {
        "entity_registry": (
            "entity_registry_claim_normalization",
            "registry_id",
        ),
        "entity_registry_claim_links": (
            "entity_registry_claim_links_claim_normalization",
            "link_id",
        ),
        "final_release_checks": (
            "final_release_checks_review_application",
            "final_release_check_id",
        ),
        "context_claims": (
            "context_claims_reference_context",
            "context_claim_id",
        ),
        "context_evidences": (
            "context_evidences_reference_context",
            "context_evidence_id",
        ),
        "final_claims": (
            "final_claims_semantic_deduplication",
            "final_claim_id",
        ),
        "final_evidences": (
            "final_evidences_semantic_deduplication",
            "final_evidence_id",
        ),
    }

    @staticmethod
    def upsert_paper_extraction_sql() -> str:
        return (
            "INSERT INTO phase1.paper_extractions (run_id, paper_id, payload) "
            "VALUES (%(run_id)s, %(paper_id)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, paper_id) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def load_paper_extraction_sql() -> str:
        return (
            "SELECT payload FROM phase1.paper_extractions "
            "WHERE run_id = %(run_id)s AND paper_id = %(paper_id)s"
        )

    @staticmethod
    def upsert_graph_artifact_sql() -> str:
        return (
            "INSERT INTO phase1.graph_artifacts (run_id, artifact_name, payload) "
            "VALUES (%(run_id)s, %(artifact_name)s, %(payload)s::jsonb) "
            "ON CONFLICT (run_id, artifact_name) DO UPDATE SET "
            "payload = EXCLUDED.payload, updated_at = NOW()"
        )

    @staticmethod
    def load_graph_artifact_sql() -> str:
        return (
            "SELECT payload FROM phase1.graph_artifacts "
            "WHERE run_id = %(run_id)s AND artifact_name = %(artifact_name)s"
        )

    @staticmethod
    def _delete_object_rows_sql(table_name: str) -> str:
        return f"DELETE FROM phase1.{table_name} WHERE run_id = %(run_id)s"

    @staticmethod
    def _upsert_object_row_sql(table_name: str, id_column: str) -> str:
        return (
            f"INSERT INTO phase1.{table_name} "
            f"(run_id, paper_id, {id_column}, order_index, payload) "
            f"VALUES (%(run_id)s, %(paper_id)s, %({id_column})s, %(order_index)s, %(payload)s::jsonb) "
            f"ON CONFLICT (run_id, {id_column}) DO UPDATE SET "
            "paper_id = EXCLUDED.paper_id, "
            "order_index = EXCLUDED.order_index, "
            "payload = EXCLUDED.payload, "
            "updated_at = NOW()"
        )

    @staticmethod
    def _load_object_rows_by_paper_sql(table_name: str) -> str:
        return (
            f"SELECT payload FROM phase1.{table_name} "
            "WHERE run_id = %(run_id)s AND paper_id = %(paper_id)s "
            "ORDER BY order_index, created_at"
        )

    @classmethod
    def _store_object_rows(
        cls,
        cursor,
        *,
        run_id: str,
        phase1_artifacts: dict[str, dict],
    ) -> None:
        phase1d = dict(phase1_artifacts.get("phase1d") or {})
        phase1n = dict(phase1_artifacts.get("phase1n") or {})
        payload_groups: dict[str, list[dict[str, Any]]] = {
            "entity_registry": list(phase1n.get("entity_registry") or []),
            "entity_registry_claim_links": list(
                phase1n.get("entity_registry_claim_links") or []
            ),
            "final_release_checks": list(phase1d.get("final_release_checks") or []),
            "context_claims": list(phase1d.get("context_claims") or []),
            "context_evidences": list(phase1d.get("context_evidences") or []),
            "final_claims": list(phase1d.get("final_claims") or []),
            "final_evidences": list(phase1d.get("final_evidences") or []),
        }
        for table_name, _id_column in cls._OBJECT_TABLES.values():
            cursor.execute(cls._delete_object_rows_sql(table_name), {"run_id": run_id})
        for group_name, items in payload_groups.items():
            table_name, id_column = cls._OBJECT_TABLES[group_name]
            sql = cls._upsert_object_row_sql(table_name, id_column)
            for order_index, payload in enumerate(items, start=1):
                projected = dict(payload)
                paper_id = _infer_phase1_paper_id(projected, id_column=id_column)
                object_id = _fallback_phase1_object_id(
                    projected,
                    group_name=group_name,
                    id_column=id_column,
                    order_index=order_index,
                )
                if not object_id:
                    raise RuntimeError(
                        f"Phase1 authoritative row missing {id_column} for group={group_name}: {projected}"
                    )
                if not paper_id:
                    raise RuntimeError(
                        f"Phase1 authoritative row missing paper_id for group={group_name}: {projected}"
                    )
                cursor.execute(
                    sql,
                    {
                        "run_id": run_id,
                        "paper_id": paper_id,
                        id_column: object_id,
                        "order_index": order_index,
                        "payload": _json_dumps(projected),
                    },
                )

    @classmethod
    def store_phase1_run(
        cls,
        connection,
        *,
        run_id: str,
        extraction_payloads_by_paper: dict[str, dict],
        phase1_artifacts: dict[str, dict],
    ) -> None:
        with connection.cursor() as cursor:
            for paper_id, payload in extraction_payloads_by_paper.items():
                cursor.execute(
                    cls.upsert_paper_extraction_sql(),
                    {
                        "run_id": run_id,
                        "paper_id": paper_id,
                        "payload": _json_dumps(payload),
                    },
                )
            for artifact_name, payload in phase1_artifacts.items():
                cursor.execute(
                    cls.upsert_graph_artifact_sql(),
                    {
                        "run_id": run_id,
                        "artifact_name": artifact_name,
                        "payload": _json_dumps(payload),
                    },
                )
            cls._store_object_rows(
                cursor,
                run_id=run_id,
                phase1_artifacts=phase1_artifacts,
            )

    @classmethod
    def load_paper_extraction(
        cls, connection, *, run_id: str, paper_id: str
    ) -> dict | None:
        with connection.cursor() as cursor:
            cursor.execute(
                cls.load_paper_extraction_sql(),
                {"run_id": run_id, "paper_id": paper_id},
            )
            row = cursor.fetchone()
        return _decode_jsonb_payload(row[0]) if row else None

    @classmethod
    def _load_object_rows_by_paper(
        cls,
        connection,
        *,
        run_id: str,
        paper_id: str,
        group_name: str,
    ) -> list[dict[str, Any]]:
        table_name, _id_column = cls._OBJECT_TABLES[group_name]
        with connection.cursor() as cursor:
            cursor.execute(
                cls._load_object_rows_by_paper_sql(table_name),
                {"run_id": run_id, "paper_id": paper_id},
            )
            return _row_payloads(cursor)

    @classmethod
    def load_claim_surface_by_paper(
        cls, connection, *, run_id: str, paper_ids: list[str]
    ) -> tuple[dict[str, dict], dict[str, dict], dict[str, dict]]:
        claims_by_paper: dict[str, dict] = {}
        evidences_by_paper: dict[str, dict] = {}
        entities_by_paper: dict[str, dict] = {}
        for paper_id in paper_ids:
            extraction = cls.load_paper_extraction(
                connection, run_id=run_id, paper_id=paper_id
            )
            if extraction is None:
                raise RuntimeError(
                    f"Phase1 DB projection missing for run_id={run_id} paper_id={paper_id}"
                )
            final_claims = cls._load_object_rows_by_paper(
                connection,
                run_id=run_id,
                paper_id=paper_id,
                group_name="final_claims",
            )
            final_evidences = cls._load_object_rows_by_paper(
                connection,
                run_id=run_id,
                paper_id=paper_id,
                group_name="final_evidences",
            )
            entity_registry = cls._load_object_rows_by_paper(
                connection,
                run_id=run_id,
                paper_id=paper_id,
                group_name="entity_registry",
            )
            entity_links = cls._load_object_rows_by_paper(
                connection,
                run_id=run_id,
                paper_id=paper_id,
                group_name="entity_registry_claim_links",
            )
            missing_authority_claims = [
                str(item.get("claim_id") or "")
                for item in final_claims
                if not str(item.get("relation_authority_lane") or "").strip()
            ]
            if missing_authority_claims:
                raise RuntimeError(
                    "Phase1 authoritative final claims missing relation authority lane for "
                    f"run_id={run_id} paper_id={paper_id}: {missing_authority_claims}."
                )
            final_claim_id_by_normalized = {
                str(item.get("normalized_claim_id") or ""): str(
                    item.get("final_claim_id") or item.get("claim_id") or ""
                )
                for item in final_claims
                if str(item.get("normalized_claim_id") or "")
            }
            linked_final_claim_ids_by_registry: defaultdict[str, list[str]] = (
                defaultdict(list)
            )
            for link in entity_links:
                registry_id = str(link.get("registry_id") or "")
                normalized_claim_id = str(link.get("normalized_claim_id") or "")
                final_claim_id = final_claim_id_by_normalized.get(normalized_claim_id)
                if registry_id and final_claim_id:
                    linked_final_claim_ids_by_registry[registry_id].append(
                        final_claim_id
                    )
            final_entities = []
            for item in entity_registry:
                registry_id = str(item.get("registry_id") or "")
                linked_claim_ids = [
                    claim_id
                    for claim_id in linked_final_claim_ids_by_registry.get(
                        registry_id, []
                    )
                    if claim_id
                ]
                if not linked_claim_ids:
                    continue
                final_entities.append(
                    {
                        **item,
                        "entity_id": registry_id,
                        "linked_claim_ids": linked_claim_ids,
                    }
                )
            claims_by_paper[paper_id] = {
                "items": final_claims,
                "route": extraction.get("route", {}),
                "summary": {
                    "claim_count": len(final_claims),
                    "priority_chunk_count": extraction.get("summary", {}).get(
                        "priority_chunk_count", 0
                    ),
                    "context_claim_count": len(
                        cls._load_object_rows_by_paper(
                            connection,
                            run_id=run_id,
                            paper_id=paper_id,
                            group_name="context_claims",
                        )
                    ),
                },
                "rejected_claims": extraction.get("rejected_claims", []),
                "review_notes": (
                    phase1d := cls.load_graph_artifact(
                        connection, run_id=run_id, artifact_name="phase1d"
                    )
                    or {}
                ).get("review_notes", []),
            }
            evidences_by_paper[paper_id] = {
                "items": final_evidences,
                "summary": {"evidence_count": len(final_evidences)},
            }
            entities_by_paper[paper_id] = {
                "items": final_entities,
                "summary": {"entity_count": len(final_entities)},
            }
        return claims_by_paper, evidences_by_paper, entities_by_paper

    @classmethod
    def load_graph_artifact(
        cls, connection, *, run_id: str, artifact_name: str
    ) -> dict | None:
        with connection.cursor() as cursor:
            cursor.execute(
                cls.load_graph_artifact_sql(),
                {"run_id": run_id, "artifact_name": artifact_name},
            )
            row = cursor.fetchone()
        return _decode_jsonb_payload(row[0]) if row else None

    @classmethod
    def load_authoritative_phase1_snapshot(
        cls, connection, *, run_id: str, paper_ids: list[str]
    ) -> dict[str, Any]:
        final_claims: list[dict[str, Any]] = []
        final_evidences: list[dict[str, Any]] = []
        context_claims: list[dict[str, Any]] = []
        context_evidences: list[dict[str, Any]] = []
        final_release_checks: list[dict[str, Any]] = []
        entity_registry: list[dict[str, Any]] = []
        entity_registry_claim_links: list[dict[str, Any]] = []
        for paper_id in paper_ids:
            final_claims.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="final_claims",
                )
            )
            final_evidences.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="final_evidences",
                )
            )
            context_claims.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="context_claims",
                )
            )
            context_evidences.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="context_evidences",
                )
            )
            final_release_checks.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="final_release_checks",
                )
            )
            entity_registry.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="entity_registry",
                )
            )
            entity_registry_claim_links.extend(
                cls._load_object_rows_by_paper(
                    connection,
                    run_id=run_id,
                    paper_id=paper_id,
                    group_name="entity_registry_claim_links",
                )
            )
        return {
            "final_claims": final_claims,
            "final_evidences": final_evidences,
            "context_claims": context_claims,
            "context_evidences": context_evidences,
            "final_release_checks": final_release_checks,
            "entity_registry": entity_registry,
            "entity_registry_claim_links": entity_registry_claim_links,
        }
