from __future__ import annotations

import re


LATEX_INLINE_RE = re.compile(r"\$([^$]+)\$")
LATEX_COMMAND_RE = re.compile(r"\\[A-Za-z]+")
BROKEN_TERM_PATTERNS = [
    (re.compile(r"\bGLP-\s+1\b", re.IGNORECASE), "GLP-1"),
    (re.compile(r"\bSGLT-\s+2\b", re.IGNORECASE), "SGLT-2"),
    (re.compile(r"\bHbA-\s+1c\b", re.IGNORECASE), "HbA1c"),
]


def _collapse_numeric_spacing(text: str) -> str:
    updated = text
    for _ in range(6):
        previous = updated
        updated = re.sub(r"(?<=\d)\s+(?=\d)", "", updated)
        updated = re.sub(r"(?<=\d)\s*([.%])", r"\1", updated)
        updated = re.sub(r"(?<=\d)\s*([,;:])\s*(?=\d)", r"\1", updated)
        updated = re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", updated)
        if updated == previous:
            break
    updated = re.sub(r"\bP\s*<\s*\.(\d+)", r"P<.\1", updated)
    updated = re.sub(r"\bP\s*=\s*\.(\d+)", r"P=.\1", updated)
    return updated


def _clean_latex_fragment(match: re.Match[str]) -> str:
    fragment = match.group(1)
    cleaned = fragment.replace("\\%", "%")
    cleaned = cleaned.replace("\\beta", "β")
    cleaned = cleaned.replace("\\bar", "")
    cleaned = re.sub(r"\^\s*\{\s*2\s*\}", "²", cleaned)
    cleaned = re.sub(r"\^\s*\{\s*3\s*\}", "³", cleaned)
    cleaned = re.sub(
        r"\\(?:mathsf|mathrm|textit|textbf|text|operatorname)\s*\{([^{}]*)\}",
        r"\1",
        cleaned,
    )
    cleaned = LATEX_COMMAND_RE.sub("", cleaned)
    cleaned = cleaned.replace("{", " ").replace("}", " ")
    cleaned = re.sub(r"\s+/\s+", "/", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return _collapse_numeric_spacing(cleaned)


def _normalize_inline_noise(text: str) -> str:
    updated = LATEX_INLINE_RE.sub(_clean_latex_fragment, text)
    updated = updated.replace("$", "")
    updated = updated.replace("\u2013", "-")
    updated = re.sub(r"\\(?:math[a-z]+|text[a-z]+|mathrm|mathsf)\b", "", updated)
    updated = updated.replace("\\%", "%")
    updated = updated.replace("\\beta", "β")
    updated = updated.replace("\\bar", "")
    updated = updated.replace("{", " ").replace("}", " ")
    updated = _collapse_numeric_spacing(updated)
    updated = re.sub(r"\bI\s*\^\s*\{\s*2\s*\}", "I²", updated)
    updated = re.sub(r"\bC\s*l\b", "CI", updated, flags=re.IGNORECASE)
    updated = re.sub(r"GLP-1\s*-\s*based", "GLP-1-based", updated, flags=re.IGNORECASE)
    for pattern, replacement in BROKEN_TERM_PATTERNS:
        updated = pattern.sub(replacement, updated)
    return updated


def normalize_markdown(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _normalize_inline_noise(normalized)
    lines = [line.rstrip() for line in normalized.split("\n")]
    collapsed: list[str] = []
    blank_run = 0
    for line in lines:
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            blank_run += 1
            if blank_run <= 2:
                collapsed.append("")
            continue
        blank_run = 0
        collapsed.append(line)
    return "\n".join(collapsed).strip() + "\n"
