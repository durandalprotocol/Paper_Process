from __future__ import annotations

from enum import StrEnum


class SourceBasis(StrEnum):
    FULL_TEXT = "full_text"
    ABSTRACT_ONLY = "abstract_only"


class SelectionStatus(StrEnum):
    INCLUDED = "included"
    SKIPPED = "skipped"


class ContentFetchStatus(StrEnum):
    FULL_TEXT_READY = "full_text_ready"
    ABSTRACT_ONLY_READY = "abstract_only_ready"
    MISSING = "missing"


class ParseStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    REUSED = "reused"
    DEGRADED = "degraded"
    NOT_APPLICABLE = "not_applicable"
    MISSING_PDF = "missing_pdf"
    FAILED = "failed"
    SKIPPED_MISSING_TOKEN = "skipped_missing_token"
