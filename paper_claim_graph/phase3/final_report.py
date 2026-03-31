from __future__ import annotations

from typing import Any


def _render_matrix(matrix: dict[str, Any], paper_order: list[str]) -> str:
    lines = ["cluster_id | representative | " + " | ".join(paper_order)]
    lines.append("--- | --- | " + " | ".join(["---"] * len(paper_order)))
    for row in matrix.get("rows", []):
        values = row.get("values", {})
        cells = []
        for paper_id in paper_order:
            cell = values.get(paper_id, {})
            stance = cell.get("stance") or "--"
            confidence = cell.get("confidence")
            cells.append(
                f"{stance} ({confidence})" if confidence is not None else str(stance)
            )
        lines.append(
            f"{row.get('cluster_id')} | {str(row.get('representative') or '').replace('|', '/')} | "
            + " | ".join(cells)
        )
    return "\n".join(lines)


def render_cluster_section_text(
    cluster: dict[str, Any], relation_lookup: dict[str, list[dict[str, Any]]]
) -> str:
    section_contract = cluster.get("section_contract") or {}
    supporting = section_contract.get("supporting_papers", []) or []
    opposing = section_contract.get("opposing_papers", []) or []
    unrelated = section_contract.get("unrelated_or_absent_papers", []) or []
    lines = [
        f"## Claim Cluster {cluster.get('cluster_id')}",
        f"Core claim: {cluster.get('representative')}",
        f"Type: {cluster.get('type')}",
        f"Direction: {cluster.get('direction')}",
        f"Global confidence: {cluster.get('global_confidence')}",
        "",
        "Supporting papers:",
    ]
    if supporting:
        for item in supporting:
            provenance = item.get("provenance") or {}
            lines.extend(
                [
                    f"- Paper: {item.get('paper_id')}",
                    f"  - Stance: {item.get('stance')}",
                    f"  - Claim: {item.get('claim_text')}",
                    f"  - Quote: {item.get('exact_quote')}",
                    f"  - Data points: {', '.join(item.get('datapoints', []) or ['none'])}",
                    f"  - Provenance: source_type={provenance.get('source_type')}; source_id={provenance.get('source_id')}; precise_location={provenance.get('precise_location')}",
                ]
            )
            evidences = item.get("evidences", []) or []
            if evidences:
                lines.append("  - Evidence:")
                for evidence in evidences:
                    evidence_provenance = evidence.get("provenance") or {}
                    lines.append(
                        f"    - Quote: {evidence.get('quote') or evidence.get('text')}"
                    )
                    lines.append(
                        "      Data points: "
                        + ", ".join(evidence.get("datapoints", []) or ["none"])
                    )
                    lines.append(
                        "      Provenance: "
                        f"source_type={evidence_provenance.get('source_type')}; "
                        f"source_id={evidence_provenance.get('source_id')}; "
                        f"precise_location={evidence_provenance.get('precise_location')}"
                    )
    else:
        lines.append("- No supporting paper claims were linked for this cluster.")
    lines.extend(["", "Opposing papers:"])
    if opposing:
        for item in opposing:
            provenance = item.get("provenance") or {}
            lines.extend(
                [
                    f"- Paper: {item.get('paper_id')}",
                    f"  - Stance: {item.get('stance')}",
                    f"  - Claim: {item.get('claim_text')}",
                    f"  - Quote: {item.get('exact_quote')}",
                    f"  - Data points: {', '.join(item.get('datapoints', []) or ['none'])}",
                    f"  - Provenance: source_type={provenance.get('source_type')}; source_id={provenance.get('source_id')}; precise_location={provenance.get('precise_location')}",
                ]
            )
            evidences = item.get("evidences", []) or []
            if evidences:
                lines.append("  - Evidence:")
                for evidence in evidences:
                    evidence_provenance = evidence.get("provenance") or {}
                    lines.append(
                        f"    - Quote: {evidence.get('quote') or evidence.get('text')}"
                    )
                    lines.append(
                        "      Data points: "
                        + ", ".join(evidence.get("datapoints", []) or ["none"])
                    )
                    lines.append(
                        "      Provenance: "
                        f"source_type={evidence_provenance.get('source_type')}; "
                        f"source_id={evidence_provenance.get('source_id')}; "
                        f"precise_location={evidence_provenance.get('precise_location')}"
                    )
            relation_diagnostics = item.get("relation_diagnostics", []) or []
            if relation_diagnostics:
                lines.append("  - Linked opposition relations:")
                for diagnostic in relation_diagnostics:
                    lines.append(
                        f"    - {diagnostic.get('relation')} :: {diagnostic.get('source_claim_id')} -> {diagnostic.get('target_claim_id')}"
                    )
                    if diagnostic.get("explanation"):
                        lines.append(
                            f"      Explanation: {diagnostic.get('explanation')}"
                        )
    else:
        lines.append("- No opposing paper claims were linked for this cluster.")
    lines.extend(["", "Papers without linked support/opposition:"])
    if unrelated:
        for item in unrelated:
            lines.append(
                f"- Paper: {item.get('paper_id')} :: {item.get('stance')} :: {item.get('reason')}"
            )
    else:
        lines.append("- Every paper in this run participates in the current cluster.")
    relations = relation_lookup.get(str(cluster.get("cluster_id")), [])
    lines.extend(["", "Cross-paper relation narrative:"])
    if relations:
        for relation in relations:
            lines.append(
                f"- {relation.get('relation')} :: {relation.get('source_claim_id')} -> {relation.get('target_claim_id')}"
            )
            if relation.get("explanation"):
                lines.append(f"  - Explanation: {relation.get('explanation')}")
            basis = relation.get("classification_basis") or {}
            seed = basis.get("seed") or {}
            shared_surface = seed.get("shared_surface") or {}
            lines.append(
                "  - Shared surface: "
                f"drugs={shared_surface.get('shared_drugs', [])}; "
                f"anchors={shared_surface.get('shared_anchors', [])}; "
                f"topics={shared_surface.get('shared_topics', [])}; "
                f"similarity={shared_surface.get('similarity')}"
            )
    else:
        lines.append(
            "- No authoritative AGREE/REFINE/CONTRADICT relation links this cluster to another paper; current surface remains paper-local."
        )
    return "\n".join(lines).strip()


def build_final_report_text(
    *,
    manifest: dict[str, Any],
    final_output: dict[str, Any],
    clusters: dict[str, Any],
    matrix: dict[str, Any],
    report: dict[str, Any],
    review_report: dict[str, Any],
) -> str:
    paper_order = [paper["paper_id"] for paper in manifest.get("papers", [])]
    relation_lookup: dict[str, list[dict[str, Any]]] = {}
    for relation in final_output.get("cross_paper_relations", []):
        cluster_id = next(
            (
                cluster.get("cluster_id")
                for cluster in clusters.get("clusters", [])
                if relation.get("source_claim_id") in (cluster.get("claim_ids") or [])
                or relation.get("target_claim_id") in (cluster.get("claim_ids") or [])
            ),
            None,
        )
        relation_lookup.setdefault(str(cluster_id or "unlinked"), []).append(relation)

    sections = [
        f"# Final Report\nRun ID: {final_output.get('run_id')}\nGenerated At: {final_output.get('generated_at')}",
        "## Summary",
        f"Papers: {final_output.get('summary', {}).get('paper_count', 0)}",
        f"Final claims: {final_output.get('summary', {}).get('claim_count', 0)}",
        f"Cross-paper relations: {final_output.get('summary', {}).get('relation_count', 0)}",
        "",
        "## Review Notes",
    ]
    for paper in review_report.get("papers", []):
        sections.append(
            f"- {paper.get('paper_id')}: claims={paper.get('claim_count')} evidences={paper.get('evidence_count')} review_notes={len(paper.get('review_notes', []))}"
        )
    sections.extend(
        ["", "## Comparison Matrix", _render_matrix(matrix, paper_order), ""]
    )
    sections.append("## Claim Sections")
    for cluster in clusters.get("clusters", []):
        sections.append(render_cluster_section_text(cluster, relation_lookup))
        sections.append("")
    sections.append("## Controversy Coverage")
    controversies = report.get("controversies", []) or []
    if controversies:
        for controversy in controversies:
            sections.append(f"- Topic: {controversy.get('topic')}")
            sections.append(f"  - Side A: {controversy.get('side_a')}")
            sections.append(f"  - Side B: {controversy.get('side_b')}")
            sections.append(f"  - Reasons: {controversy.get('possible_reasons')}")
    else:
        sections.append("- No controversy clusters were detected in this run.")
    sections.append("")
    sections.append("## Coverage Check")
    sections.append(
        f"All final claims rendered: {final_output.get('summary', {}).get('claim_count', 0)} / {len(final_output.get('claims', []))}"
    )
    return "\n".join(sections).strip() + "\n"
