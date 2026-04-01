from __future__ import annotations

import re


NUMERIC_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9])\d+(?:\.\d{1,3})?%?(?![A-Za-z0-9])")


def extract_datapoints(text: str) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    source = str(text or "")
    for match in NUMERIC_TOKEN_RE.finditer(source):
        token = match.group(0)
        context_start = max(0, match.start() - 16)
        context_end = min(len(source), match.end() + 16)
        context = source[context_start:context_end].lower()
        if _looks_like_non_datapoint(
            source, match.start(), match.end(), token, context
        ):
            continue
        if token not in seen:
            seen.add(token)
            values.append(token)
    return values


def _looks_like_non_datapoint(
    source: str, start: int, end: int, token: str, context: str
) -> bool:
    lower = token.lower()
    if any(
        marker in context
        for marker in ("doi", "http", "https", "www.", "pmid", "pmcid")
    ):
        return True
    if end < len(source) and source[end] == "/":
        return True
    if start > 0 and source[start - 1] == "/":
        return True
    if "." in lower:
        decimals = lower.split(".", 1)[1].rstrip("%")
        if len(decimals) > 3:
            return True
    return False
