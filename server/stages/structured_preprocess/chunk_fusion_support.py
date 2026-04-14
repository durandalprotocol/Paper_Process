from __future__ import annotations

import re

from server.domain.models.structured_preprocess import (
    CleanImagesImageUnderstandingRecord,
    CleanTablesTableStructuringRecord,
)
from server.stages.structured_preprocess.text_normalization import (
    normalize_text_surface,
)


def build_provenance_refs(units: list[object]) -> list[dict[str, object]]:
    refs: list[dict[str, object]] = []
    seen: set[str] = set()
    for unit in units:
        signature = f"text:{unit.block_id}"
        if signature not in seen:
            seen.add(signature)
            refs.append({"source_type": "canonical_text_node", "ref_id": unit.block_id})
        for table_id in unit.table_refs:
            signature = f"table:{table_id}"
            if signature not in seen:
                seen.add(signature)
                refs.append(
                    {"source_type": "canonical_table_bundle", "ref_id": table_id}
                )
        for image_id in unit.image_refs:
            signature = f"image:{image_id}"
            if signature not in seen:
                seen.add(signature)
                refs.append(
                    {"source_type": "canonical_image_bundle", "ref_id": image_id}
                )
    return refs


def merge_provenance_refs(
    left: list[dict[str, object]], right: list[dict[str, object]]
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    seen: set[str] = set()
    for item in [*left, *right]:
        signature = f"{item.get('source_type')}::{item.get('ref_id')}"
        if signature in seen:
            continue
        seen.add(signature)
        rows.append(dict(item))
    return rows


def stable_table_support_note(item: CleanTablesTableStructuringRecord) -> str:
    caption = normalize_text_surface(item.caption or "")
    if caption:
        return _compact_support_note(caption)
    structured = item.structured_data or {}
    headers = structured.get("headers") or []
    rows = structured.get("rows") or []
    fallback = _compact_support_note(
        "\n".join(
            part
            for part in [
                "Headers: " + " | ".join(str(cell) for cell in headers[:6])
                if headers
                else "",
                "Row: " + " | ".join(str(cell) for cell in rows[0][:6])
                if rows and isinstance(rows[0], list)
                else "",
            ]
            if part
        )
    )
    return fallback or _compact_support_note(item.text_rendering)


def stable_image_support_note(item: CleanImagesImageUnderstandingRecord) -> str:
    structured = item.structured_data or {}
    caption = normalize_text_surface(structured.get("caption") or "")
    if caption:
        return _compact_support_note(caption)
    footnote = normalize_text_surface(structured.get("footnote") or "")
    if footnote:
        return _compact_support_note(footnote)
    figure_type = normalize_text_surface(item.figure_type or "general")
    return _compact_support_note(f"Figure type: {figure_type}")


def merge_ref_ids(*groups: list[str], valid_refs: set[str]) -> list[str]:
    merged: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for ref_id in group:
            if ref_id in valid_refs and ref_id not in seen:
                seen.add(ref_id)
                merged.append(ref_id)
    return merged


def build_label_lookup(
    text_by_ref: dict[str, str], *, token: str
) -> dict[str, list[str]]:
    lookup: dict[str, list[str]] = {}
    for ref_id, text in text_by_ref.items():
        for label in _extract_reference_numbers(text, token=token):
            lookup.setdefault(label, []).append(ref_id)
    return lookup


def resolve_slot_refs(
    *,
    text: str,
    slots: list[dict[str, object]],
    token: str,
    label_lookup: dict[str, list[str]],
) -> list[str]:
    resolved: list[str] = []
    seen: set[str] = set()
    labels = _extract_reference_numbers(text, token=token)
    for slot in slots:
        ref_id = str(slot.get("ref_id") or "").strip()
        if ref_id and ref_id not in seen:
            seen.add(ref_id)
            resolved.append(ref_id)
    for label in labels:
        for ref_id in label_lookup.get(label, []):
            if ref_id not in seen:
                seen.add(ref_id)
                resolved.append(ref_id)
    return resolved


def looks_like_visual_caption(text: str | None, *, token: str) -> bool:
    normalized = normalize_text_surface(text)
    if not normalized:
        return False
    return bool(re.match(rf"^{re.escape(token)}\s+\d+\b", normalized, re.IGNORECASE))


def _compact_support_note(text: str | None) -> str:
    normalized = normalize_text_surface(text)
    if not normalized:
        return ""
    sentence = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", normalized, maxsplit=1)[0].strip()
    if sentence and len(sentence) <= 180:
        return sentence
    return normalized[:177].rstrip() + "..."


def _extract_reference_numbers(text: str | None, *, token: str) -> list[str]:
    normalized = normalize_text_surface(text)
    if not normalized:
        return []
    pattern = re.compile(rf"\b{re.escape(token)}\s+(\d+)\b", re.IGNORECASE)
    return list(dict.fromkeys(match.group(1) for match in pattern.finditer(normalized)))
