from __future__ import annotations

from collections import defaultdict, deque
import re
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5


def build_claim_clusters(
    *,
    run_id: str,
    final_claims: list[dict[str, Any]],
    relations: list[dict[str, Any]],
    confidence_scores: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    distinct_papers = {row["paper_id"] for row in final_claims}
    if len(distinct_papers) > 1 and not relations:
        return {
            "claim_clusters_claim_cluster_building": [],
            "cluster_members": [],
            "claim_cluster_build_blockers": [
                {
                    "blocker_id": str(uuid4()),
                    "run_id": run_id,
                    "blocker_status": "cluster_build_blocked",
                    "failure_reason": "no_cross_paper_relations_available_for_clustering",
                    "paper_ids": sorted(distinct_papers),
                }
            ],
        }
    confidence_by_claim = {row["final_claim_id"]: row for row in confidence_scores}
    claim_by_id = {row["final_claim_id"]: row for row in final_claims}
    positive_adjacency: dict[str, set[str]] = defaultdict(set)
    contradiction_pairs: set[tuple[str, str]] = set()
    contradiction_component_graph: dict[int, set[int]] = defaultdict(set)
    relation_ids_by_pair: dict[tuple[str, str], list[str]] = defaultdict(list)
    relation_types_by_pair: dict[tuple[str, str], list[str]] = defaultdict(list)
    contradiction_signatures: dict[tuple[str, str], str] = {}

    for relation in relations:
        left = str(relation.get("claim_a_id") or "")
        right = str(relation.get("claim_b_id") or "")
        if not left or not right:
            continue
        pair = tuple(sorted((left, right)))
        relation_ids_by_pair[pair].append(str(relation.get("relation_id") or ""))
        relation_type = str(relation.get("relation") or "")
        relation_types_by_pair[pair].append(relation_type)
        if relation_type in {"AGREE", "REFINE"}:
            positive_adjacency[left].add(right)
            positive_adjacency[right].add(left)
        elif relation_type == "CONTRADICT" and _is_auditable_contradiction(relation):
            contradiction_pairs.add(pair)
            contradiction_signatures[pair] = str(
                (relation.get("dimension_comparison") or {}).get("question_signature")
                or "question"
            )

    base_components = _collect_base_components(final_claims, positive_adjacency)
    component_index_by_claim: dict[str, int] = {}
    for index, component in enumerate(base_components):
        for claim_id in component:
            component_index_by_claim[claim_id] = index

    for pair in contradiction_pairs:
        left_component = component_index_by_claim.get(pair[0])
        right_component = component_index_by_claim.get(pair[1])
        if left_component is None or right_component is None:
            continue
        contradiction_component_graph[left_component].add(right_component)
        contradiction_component_graph[right_component].add(left_component)

    emitted_component_indices: set[int] = set()
    clusters: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    blockers: list[dict[str, Any]] = []
    for component_index, _component_claim_ids in enumerate(base_components):
        if component_index in emitted_component_indices:
            continue
        merged_indices = _collect_component_indices(
            component_index, contradiction_component_graph
        )
        emitted_component_indices.update(merged_indices)
        combined_claim_ids = sorted(
            {
                claim_id
                for merged_index in merged_indices
                for claim_id in base_components[merged_index]
            }
        )
        combined_claims = [claim_by_id[claim_id] for claim_id in combined_claim_ids]
        cluster_groups = [combined_claim_ids]
        for cluster_claim_ids in cluster_groups:
            cluster_claims = [claim_by_id[claim_id] for claim_id in cluster_claim_ids]
            cluster_relation_ids = sorted(
                {
                    relation_id
                    for left_index, left_id in enumerate(cluster_claim_ids)
                    for right_id in cluster_claim_ids[left_index + 1 :]
                    for relation_id in relation_ids_by_pair.get(
                        tuple(sorted((left_id, right_id))), []
                    )
                }
            )
            aggregate_confidence = sum(
                confidence_by_claim.get(claim_id, {}).get("global_confidence", 0.0)
                for claim_id in cluster_claim_ids
            ) / max(1, len(cluster_claim_ids))
            if (
                len({claim["paper_id"] for claim in cluster_claims}) > 1
                and not cluster_relation_ids
            ):
                return {
                    "claim_clusters_claim_cluster_building": [],
                    "cluster_members": [],
                    "claim_cluster_build_blockers": [
                        {
                            "blocker_id": str(uuid4()),
                            "run_id": run_id,
                            "blocker_status": "cluster_build_blocked",
                            "failure_reason": "cross_paper_relation_component_missing_relation_ids",
                            "paper_ids": sorted(
                                {claim["paper_id"] for claim in cluster_claims}
                            ),
                        }
                    ],
                }
            ordered_claims = sorted(
                cluster_claims,
                key=lambda row: (
                    -confidence_by_claim.get(row["final_claim_id"], {}).get(
                        "global_confidence", 0.0
                    ),
                    _stable_claim_signature(row),
                ),
            )
            anchor_claim_id = ordered_claims[0]["final_claim_id"]
            side_map = _build_side_map(
                claim_ids=cluster_claim_ids,
                anchor_claim_id=anchor_claim_id,
                contradiction_pairs=contradiction_pairs,
                positive_adjacency=positive_adjacency,
            )
            claim_basis = _build_claim_basis(
                claim_ids=cluster_claim_ids,
                anchor_claim_id=anchor_claim_id,
                relation_ids_by_pair=relation_ids_by_pair,
                relation_types_by_pair=relation_types_by_pair,
                positive_adjacency=positive_adjacency,
                contradiction_pairs=contradiction_pairs,
            )
            cluster_type = _cluster_type(
                claim_ids=cluster_claim_ids,
                contradiction_pairs=contradiction_pairs,
                claims=cluster_claims,
                relation_types_by_pair=relation_types_by_pair,
            )
            stable_member_signature = _stable_member_signature(cluster_claims)
            question_signatures = sorted(
                {
                    signature
                    for pair, signature in contradiction_signatures.items()
                    if pair[0] in cluster_claim_ids and pair[1] in cluster_claim_ids
                }
            )
            stable_controversy_signature = _stable_controversy_signature(
                cluster_claims=cluster_claims,
                cluster_claim_ids=cluster_claim_ids,
                contradiction_pairs=contradiction_pairs,
                contradiction_signatures=contradiction_signatures,
            )
            cluster_id = str(
                uuid5(NAMESPACE_URL, f"{run_id}:cluster:{stable_member_signature}")
            )
            clusters.append(
                {
                    "cluster_id": cluster_id,
                    "run_id": run_id,
                    "cluster_type": cluster_type,
                    "aggregate_confidence": round(aggregate_confidence, 3),
                    "claim_count": len(cluster_claim_ids),
                    "paper_count": len({claim["paper_id"] for claim in cluster_claims}),
                    "quality_flags": []
                    if len(question_signatures) <= 1
                    else ["multi_signature_cluster"],
                    "member_claim_ids": cluster_claim_ids,
                    "stable_member_signature": stable_member_signature,
                    "stable_controversy_signature": stable_controversy_signature,
                    "relation_ids": cluster_relation_ids,
                    "anchor_claim_id": anchor_claim_id,
                    "anchor_claim_signature": _stable_claim_signature(
                        claim_by_id[anchor_claim_id]
                    ),
                    "side_map": side_map,
                    "claim_basis": claim_basis,
                    "side_basis": _build_side_basis(
                        claim_basis=claim_basis,
                        side_map=side_map,
                        claim_by_id=claim_by_id,
                    ),
                    "question_signatures": question_signatures,
                }
            )
            if cluster_type == "controversy":
                blocker = _controversy_side_blocker(
                    run_id=run_id,
                    cluster_id=cluster_id,
                    cluster_claims=cluster_claims,
                    side_basis=clusters[-1]["side_basis"],
                    claim_basis=claim_basis,
                )
                if blocker is not None:
                    clusters[-1]["quality_flags"] = sorted(
                        set(clusters[-1]["quality_flags"])
                        | {"invalid_controversy_side_basis"}
                    )
                    blockers.append(blocker)
            for claim_id in cluster_claim_ids:
                members.append(
                    {
                        "cluster_id": cluster_id,
                        "final_claim_id": claim_id,
                        "membership_role": "member",
                        "score": confidence_by_claim.get(claim_id, {}).get(
                            "global_confidence", 0.0
                        ),
                    }
                )
    return {
        "claim_clusters_claim_cluster_building": clusters,
        "cluster_members": members,
        "claim_cluster_build_blockers": blockers,
    }


def _collect_base_components(
    final_claims: list[dict[str, Any]], adjacency: dict[str, set[str]]
) -> list[list[str]]:
    visited: set[str] = set()
    components: list[list[str]] = []
    for claim in final_claims:
        claim_id = claim["final_claim_id"]
        if claim_id in visited:
            continue
        queue: deque[str] = deque([claim_id])
        component: list[str] = []
        while queue:
            current = queue.popleft()
            if current in visited:
                continue
            visited.add(current)
            component.append(current)
            for neighbor in sorted(adjacency.get(current, set())):
                if neighbor not in visited:
                    queue.append(neighbor)
        components.append(sorted(component))
    return components


def _collect_component_indices(
    start_index: int, adjacency: dict[int, set[int]]
) -> list[int]:
    queue: deque[int] = deque([start_index])
    visited: set[int] = set()
    component: list[int] = []
    while queue:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        component.append(current)
        for neighbor in sorted(adjacency.get(current, set())):
            if neighbor not in visited:
                queue.append(neighbor)
    return component


def _cluster_type(
    *,
    claim_ids: list[str],
    contradiction_pairs: set[tuple[str, str]],
    claims: list[dict[str, Any]],
    relation_types_by_pair: dict[tuple[str, str], list[str]],
) -> str:
    for left_index, left_id in enumerate(claim_ids):
        for right_id in claim_ids[left_index + 1 :]:
            pair = tuple(sorted((left_id, right_id)))
            if pair in contradiction_pairs:
                return "controversy"
            relation_types = relation_types_by_pair.get(pair, [])
            if "REFINE" in relation_types and _claims_have_directional_tension(
                left_id=left_id,
                right_id=right_id,
                claims=claims,
            ):
                return "controversy"
    return (
        "cross_paper_consensus"
        if len({claim["paper_id"] for claim in claims}) > 1
        else "single_paper"
    )


def _claims_have_directional_tension(
    *, left_id: str, right_id: str, claims: list[dict[str, Any]]
) -> bool:
    claim_by_id = {claim["final_claim_id"]: claim for claim in claims}
    left_direction = str((claim_by_id.get(left_id) or {}).get("direction") or "")
    right_direction = str((claim_by_id.get(right_id) or {}).get("direction") or "")
    return {left_direction, right_direction} == {"supportive", "contradictory"}


def _stable_claim_signature(claim: dict[str, Any]) -> str:
    claim_text_signature = re.sub(
        r"[^a-z0-9]+", " ", str(claim.get("claim_text") or "").lower()
    ).strip()
    return "|".join(
        [
            str(claim.get("paper_id") or ""),
            str(claim.get("claim_role") or ""),
            str(claim.get("source_scope") or ""),
            str(claim.get("direction") or ""),
            claim_text_signature,
        ]
    )


def _stable_member_signature(cluster_claims: list[dict[str, Any]]) -> str:
    return "||".join(sorted(_stable_claim_signature(claim) for claim in cluster_claims))


def _stable_controversy_signature(
    *,
    cluster_claims: list[dict[str, Any]],
    cluster_claim_ids: list[str],
    contradiction_pairs: set[tuple[str, str]],
    contradiction_signatures: dict[tuple[str, str], str],
) -> str:
    claim_by_id = {claim["final_claim_id"]: claim for claim in cluster_claims}
    claim_id_set = set(cluster_claim_ids)
    contradiction_basis: list[str] = []
    for pair in sorted(contradiction_pairs):
        if pair[0] not in claim_id_set or pair[1] not in claim_id_set:
            continue
        contradiction_basis.append(
            "|".join(
                [
                    contradiction_signatures.get(pair, "question"),
                    _stable_claim_signature(claim_by_id[pair[0]]),
                    _stable_claim_signature(claim_by_id[pair[1]]),
                ]
            )
        )
    if not contradiction_basis:
        return _stable_member_signature(cluster_claims)
    return "~~".join(contradiction_basis)


def _build_side_map(
    *,
    claim_ids: list[str],
    anchor_claim_id: str,
    contradiction_pairs: set[tuple[str, str]],
    positive_adjacency: dict[str, set[str]],
) -> dict[str, str]:
    side_map: dict[str, str] = {anchor_claim_id: "side_a"}
    queue: deque[str] = deque([anchor_claim_id])
    claim_id_set = set(claim_ids)
    contradiction_adjacency: dict[str, set[str]] = defaultdict(set)
    for left_id, right_id in contradiction_pairs:
        if left_id in claim_id_set and right_id in claim_id_set:
            contradiction_adjacency[left_id].add(right_id)
            contradiction_adjacency[right_id].add(left_id)
    while queue:
        current = queue.popleft()
        current_side = side_map[current]
        for neighbor in positive_adjacency.get(current, set()):
            if neighbor not in claim_id_set or neighbor in side_map:
                continue
            side_map[neighbor] = current_side
            queue.append(neighbor)
        for neighbor in contradiction_adjacency.get(current, set()):
            if neighbor not in claim_id_set or neighbor in side_map:
                continue
            side_map[neighbor] = "side_b" if current_side == "side_a" else "side_a"
            queue.append(neighbor)
    for claim_id in claim_ids:
        side_map.setdefault(claim_id, "side_a")
    return side_map


def _build_claim_basis(
    *,
    claim_ids: list[str],
    anchor_claim_id: str,
    relation_ids_by_pair: dict[tuple[str, str], list[str]],
    relation_types_by_pair: dict[tuple[str, str], list[str]],
    positive_adjacency: dict[str, set[str]],
    contradiction_pairs: set[tuple[str, str]],
) -> dict[str, dict[str, Any]]:
    claim_id_set = set(claim_ids)
    basis: dict[str, dict[str, Any]] = {
        anchor_claim_id: {
            "basis_type": "anchor_claim",
            "stance": "support",
            "relation_ids": [],
            "relation_types": [],
            "path": [],
        }
    }
    queue: deque[tuple[str, int]] = deque([(anchor_claim_id, 0)])
    while queue:
        current, contradiction_depth = queue.popleft()
        current_basis = basis[current]
        for neighbor in sorted(positive_adjacency.get(current, set())):
            if neighbor not in claim_id_set or neighbor in basis:
                continue
            pair = tuple(sorted((current, neighbor)))
            relation_ids = relation_ids_by_pair.get(pair, [])
            relation_types = relation_types_by_pair.get(pair, [])
            stance = "refine" if "REFINE" in relation_types else current_basis["stance"]
            basis[neighbor] = {
                "basis_type": "positive_relation_path",
                "stance": stance,
                "relation_ids": current_basis["relation_ids"] + relation_ids,
                "relation_types": current_basis["relation_types"] + relation_types,
                "path": current_basis["path"]
                + [
                    {
                        "from": current,
                        "to": neighbor,
                        "relation_ids": relation_ids,
                        "relation_types": relation_types,
                    }
                ],
            }
            queue.append((neighbor, contradiction_depth))
        for left_id, right_id in sorted(contradiction_pairs):
            if current not in {left_id, right_id}:
                continue
            neighbor = right_id if current == left_id else left_id
            if neighbor not in claim_id_set or neighbor in basis:
                continue
            pair = tuple(sorted((current, neighbor)))
            relation_ids = relation_ids_by_pair.get(pair, [])
            relation_types = relation_types_by_pair.get(pair, [])
            basis[neighbor] = {
                "basis_type": "contradiction_relation_path",
                "stance": "contradict" if contradiction_depth % 2 == 0 else "support",
                "relation_ids": current_basis["relation_ids"] + relation_ids,
                "relation_types": current_basis["relation_types"] + relation_types,
                "path": current_basis["path"]
                + [
                    {
                        "from": current,
                        "to": neighbor,
                        "relation_ids": relation_ids,
                        "relation_types": relation_types,
                    }
                ],
            }
            queue.append((neighbor, contradiction_depth + 1))
    for claim_id in claim_ids:
        basis.setdefault(
            claim_id,
            {
                "basis_type": "unresolved_cluster_member",
                "stance": "unknown",
                "relation_ids": [],
                "relation_types": [],
                "path": [],
            },
        )
    return basis


def _build_side_basis(
    *,
    claim_basis: dict[str, dict[str, Any]],
    side_map: dict[str, str],
    claim_by_id: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    side_basis = {
        "side_a": {"claim_ids": [], "relation_ids": []},
        "side_b": {"claim_ids": [], "relation_ids": []},
        "unknown": {"claim_ids": [], "relation_ids": []},
    }
    for claim_id, basis in claim_basis.items():
        claim_direction = str(
            (claim_by_id.get(claim_id) or {}).get("direction") or ""
        ).lower()
        if claim_direction == "contradictory" or basis["stance"] == "contradict":
            side_key = "side_b"
        elif claim_direction == "supportive":
            side_key = "side_a"
        else:
            side_key = str(side_map.get(claim_id) or "unknown")
        if side_key not in {"side_a", "side_b"}:
            side_key = "unknown"
        side_basis[side_key]["claim_ids"].append(claim_id)
        side_basis[side_key]["relation_ids"].extend(basis["relation_ids"])
    for payload in side_basis.values():
        payload["claim_ids"] = sorted(set(payload["claim_ids"]))
        payload["relation_ids"] = sorted(set(payload["relation_ids"]))
    return side_basis


def _controversy_side_blocker(
    *,
    run_id: str,
    cluster_id: str,
    cluster_claims: list[dict[str, Any]],
    side_basis: dict[str, dict[str, Any]],
    claim_basis: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    side_a_claim_ids = list((side_basis.get("side_a") or {}).get("claim_ids") or [])
    side_b_claim_ids = list((side_basis.get("side_b") or {}).get("claim_ids") or [])
    if side_a_claim_ids and side_b_claim_ids:
        return None
    return {
        "blocker_id": str(uuid4()),
        "run_id": run_id,
        "cluster_id": cluster_id,
        "blocker_status": "cluster_build_blocked",
        "failure_reason": "invalid_controversy_side_basis",
        "side_a_claim_ids": sorted(side_a_claim_ids),
        "side_b_claim_ids": sorted(side_b_claim_ids),
        "member_claim_ids": sorted(
            str(claim.get("final_claim_id") or "") for claim in cluster_claims
        ),
        "claim_basis": claim_basis,
    }


def _is_auditable_contradiction(relation: dict[str, Any]) -> bool:
    explanation = " ".join(str(relation.get("explanation") or "").lower().split())
    if not explanation:
        return True
    return not any(
        marker in explanation
        for marker in (
            "not directionally incompatible",
            "directionally compatible",
            "better captured as refine",
            "better captured as agree",
        )
    )
