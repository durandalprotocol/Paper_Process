from __future__ import annotations

import re


LATEX_TOKEN_MAP = {
    r"\\ge": ">=",
    r"\\le": "<=",
    r"\\gt": ">",
    r"\\lt": "<",
    r"\\sim": "~",
    r"\\approx": "~",
    r"\\pm": "+/-",
    r"\\%": "%",
    r"\\parallel": "parallel",
    r"\\circ": "",
    r"\\\$": "USD ",
}

INLINE_LATEX_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\\textcircled\s*\{([^{}]*)\}"), r" \1 "),
    (
        re.compile(
            r"\\(?:text|mathrm|mathsf|mathtt|mathbf|operatorname)\s*\{([^{}]*)\}"
        ),
        r" \1 ",
    ),
    (re.compile(r"\\kappa\s*\\varrho"), " kg "),
    (re.compile(r"[_^]\s*\{([^{}]*)\}"), r" \1 "),
    (re.compile(r"[{}]"), " "),
)

SPACED_CAPS_RE = re.compile(r"\b(?:[A-Za-z]\s+){2,}[A-Za-z]\b")


def normalize_text_surface(text: str | None) -> str:
    value = str(text or "")
    if not value:
        return ""
    value = value.replace("\\$", " USD ")
    value = _collapse_spaced_caps(value)
    for token, replacement in LATEX_TOKEN_MAP.items():
        value = re.sub(token, replacement, value)
    for pattern, replacement in INLINE_LATEX_PATTERNS:
        previous = None
        while previous != value:
            previous = value
            value = pattern.sub(replacement, value)
    value = re.sub(r"\\\s+(?=[A-Za-z])", " ", value)
    value = re.sub(r"\\[A-Za-z]+", " ", value)
    value = value.replace("$", " USD ")
    value = re.sub(
        r"\(\s*([np])\s*=\s*((?:\d\s+)+\d)\s*\)",
        lambda m: f"({m.group(1)}={_compact_digits(m.group(2))})",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(
        r"((?:>=|<=|>|<|~)\s*)((?:\d\s+)+\d)(?=\s*%?\b)",
        lambda m: m.group(1) + _compact_digits(m.group(2)),
        value,
    )
    value = re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", value)
    value = re.sub(r"(?<=\d)\s*%", "%", value)
    value = re.sub(r"(?<=\d)\s+(?=[A-Za-z%])", "", value)
    value = re.sub(r"(?<=\b[A-Za-z])\s+-\s+(?=[A-Za-z]\b)", "-", value)
    value = re.sub(r"\(\s+", "(", value)
    value = re.sub(r"\s+\)", ")", value)
    value = re.sub(r"\s+([,;:.%])", r"\1", value)
    value = re.sub(r"([(<>=])\s+", r"\1", value)
    value = re.sub(r"\s+([)>])", r"\1", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip(" |")


def normalize_heading_token(text: str | None) -> str:
    normalized = normalize_text_surface(text)
    if not normalized:
        return ""
    heading = normalized.split("\n", 1)[0].strip()
    heading = re.sub(r"^\d+(?:\.\d+)*\s*[|.)-]*\s*", "", heading)
    if ":" in heading:
        prefix, _, remainder = heading.partition(":")
        if len(prefix.split()) <= 6 and len(remainder.strip()) >= 8:
            heading = prefix
    heading = re.sub(r"\s+", " ", heading).strip(" -:|")
    return heading.upper()


def _collapse_spaced_caps(value: str) -> str:
    return SPACED_CAPS_RE.sub(lambda match: match.group(0).replace(" ", ""), value)


def _compact_digits(value: str) -> str:
    return re.sub(r"\s+", "", value)
