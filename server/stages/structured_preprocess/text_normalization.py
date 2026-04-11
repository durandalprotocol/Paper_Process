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
SURFACE_SUBSTITUTIONS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bplantbased\b", re.IGNORECASE), "plant-based"),
    (re.compile(r"\bopenlabel\b", re.IGNORECASE), "open-label"),
    (re.compile(r"\bblindedendpoint\b", re.IGNORECASE), "blinded-endpoint"),
    (re.compile(r"\bhearthealthy\b", re.IGNORECASE), "heart-healthy"),
    (re.compile(r"\bselfadministered\b", re.IGNORECASE), "self-administered"),
    (re.compile(r"\bglucagonlike\b", re.IGNORECASE), "glucagon-like"),
    (re.compile(r"\bbarriersand\b", re.IGNORECASE), "barriers and"),
    (re.compile(r"\bGLP-\s+1\b", re.IGNORECASE), "GLP-1"),
    (re.compile(r"\bSGLT-\s+2\b", re.IGNORECASE), "SGLT-2"),
    (re.compile(r"\bHbA-\s+1c\b", re.IGNORECASE), "HbA1c"),
    (re.compile(r"GLP-1\s*-\s*based", re.IGNORECASE), "GLP-1-based"),
)


def normalize_text_surface(text: str | None) -> str:
    value = str(text or "")
    if not value:
        return ""
    value = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", " ", value)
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
    value = re.sub(
        r"\b((?:\d\s+){1,3}\d)(?=\s*%)",
        lambda m: _compact_digits(m.group(1)),
        value,
    )
    value = re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", value)
    value = re.sub(r"(?<=\d)\s*%", "%", value)
    value = _repair_ocr_spacing(value)
    for pattern, replacement in SURFACE_SUBSTITUTIONS:
        value = pattern.sub(replacement, value)
    value = re.sub(
        r"\b((?:FIGURE|TABLE)\s+\d+)(?=[A-Za-z])",
        r"\1 ",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(r"(?<=\b[A-Za-z])\s+-\s+(?=[A-Za-z]\b)", "-", value)
    value = re.sub(
        r"(?<=[A-Za-z])(?=\d{1,3}(?:[A-Za-z]{2,}|adults?|patients?|participants?|subjects?|weeks?|days?|months?|years?|modules?|dimensions)\b)",
        " ",
        value,
    )
    value = re.sub(r"(?<=\d)(?=(?:[A-Z]{2,}|[a-z]{3,})(?:\b|[A-Z]))", " ", value)
    value = re.sub(r"(?<=\d)(?=(?:of|vs)\b)", " ", value, flags=re.IGNORECASE)
    value = re.sub(
        r"(?<=[a-z])(?=\d{1,3}(?:and|or)\b)", " ", value, flags=re.IGNORECASE
    )
    value = re.sub(r"(?<=\d)(?=(?:and|or)\b)", " ", value, flags=re.IGNORECASE)
    value = re.sub(r"(?<=[A-Za-z])(?=\d+(?:,\d+)+(?:and)?\b)", " ", value)
    value = re.sub(r"(?<=[A-Za-z])(?=\d{1,3}\b)", " ", value)
    value = re.sub(r"\b([A-Z]{2,})(\d{2,})\b", r"\1 \2", value)
    value = re.sub(r"(?<=\d)(?=\d{1,3}\s+among\b)", " ", value, flags=re.IGNORECASE)
    value = re.sub(
        r"(?<=%)\s+(?:\d\s*){1,3}(?=\s+among\b)",
        "",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(r"(?<=\b[A-Za-z])\s+\|\s*(?=[A-Za-z])", " ", value)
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


def _repair_ocr_spacing(value: str) -> str:
    value = re.sub(r"\b([A-Z])\s+(\d)\s+([A-Z])\b", r"\1\2\3", value)
    value = re.sub(r"\b([A-Z])\s+(\d)([A-Z])\b", r"\1\2\3", value)
    value = re.sub(
        r"\b([A-Z]{1,3})\s+(\d+[A-Z][A-Za-z0-9]*)\b",
        r"\1\2",
        value,
    )
    value = re.sub(
        r"\b(\d+(?:\.\d+)?)\s*([kmunµmcd]?)\s+(g|kg|mg|ug|µg|ng|l|ml|dl|mm|cm|mL|mmHg)\b",
        lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(
        r"(?<=\d)(?=(?:diabetes|adults?|weeks?|days?|months?|years?|patients?|participants?|subjects?|groups?|arms?|children|women|men|and)\b)",
        " ",
        value,
        flags=re.IGNORECASE,
    )
    return value
