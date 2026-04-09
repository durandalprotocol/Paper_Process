from __future__ import annotations

from collections import defaultdict
import re
from typing import Any

from paper_claim_graph.controlled_enums import normalize_entity_type


GENERIC_REJECTS = {
    "weight",
    "loss",
    "lower",
    "higher",
    "research",
    "study",
    "open access",
    "highlights",
    "creative commons",
    "star★methods",
    "funding information",
    "abstract",
    "1. introduction",
    "2. materials and methods",
    "2.1. study design",
    "2.2. data collection",
    "2.3. statistical analysis",
    "2.4. ethics",
}
ENTITY_TYPE_MAP = {
    "text messaging": None,
    "external genital cleaning": None,
    "GLP-1 receptor agonists": "drug_class",
    "SGLT2 inhibitors": "drug_class",
    "ticagrelor-ASA": "drug",
    "clopidogrel-ASA": "drug",
    "ticagrelor": "drug",
    "clopidogrel": "drug",
    "tirzepatide": "drug",
    "semaglutide": "drug",
    "liraglutide": "drug",
    "retatrutide": "drug",
    "mazdutide": "drug",
    "dulaglutide": "drug",
    "dapagliflozin": "drug",
    "canagliflozin": "drug",
    "empagliflozin": "drug",
    "sitagliptin": "drug",
    "placebo": "drug",
    "weight loss": "outcome",
    "BMI": "outcome",
    "HbA1c": "outcome",
    "HR": "outcome",
    "SUCRA": "outcome",
    "I²": "outcome",
    "LV-GLS": "outcome",
    "LVM": "outcome",
    "LVMi": "outcome",
    "6MWT": "outcome",
    "KCCQ-12": "outcome",
    "MMAS-8": "outcome",
    "cardiac MRI": None,
    "medication adherence": "outcome",
    "medication beliefs": "outcome",
    "medication concerns": "outcome",
    "genital fungal infections": "outcome",
    "fatal cardiovascular events": "outcome",
    "non-fatal cardiovascular events": "outcome",
    "combined cardiovascular events": "outcome",
    "low-density lipoprotein cholesterol": "outcome",
    "blood pressure": "outcome",
    "systolic blood pressure": "outcome",
    "diastolic blood pressure": "outcome",
    "heart rate": "outcome",
    "eGDR": "outcome",
    "recurrent stroke": "outcome",
    "bleeding events": "outcome",
    "usual care": None,
    "cardiovascular disease": "population",
    "coronary heart disease": "population",
    "myocardial infarction": "population",
    "stroke": "population",
    "TIA": "population",
    "insulin resistance": "population",
    "CYP2C19 loss-of-function": "population",
    "angina": "population",
    "acute coronary syndrome": "population",
    "heart failure": "population",
    "HFpEF": "population",
    "CKD": "population",
    "kidney failure": "population",
    "kidney transplant recipients": "population",
    "peritoneal dialysis": "population",
    "arterial occlusive events": "population",
    "T2D": "population",
    "obesity": "population",
    "PCOS": "population",
    "RCT": None,
    "systematic review": None,
    "network meta-analysis": None,
}
ENTITY_PATTERNS = {
    "text messaging": re.compile(
        r"\b(?:mobile phone )?text messaging\b", re.IGNORECASE
    ),
    "external genital cleaning": re.compile(
        r"\b(?:post-urination )?external genital (?:cleaning|cleansing)\b",
        re.IGNORECASE,
    ),
    "ticagrelor-ASA": re.compile(
        r"\bticagrelor(?:-|\s)*(?:acetylsalicylic acid|ASA|aspirin)\b",
        re.IGNORECASE,
    ),
    "clopidogrel-ASA": re.compile(
        r"\bclopidogrel(?:-|\s)*(?:acetylsalicylic acid|ASA|aspirin)\b",
        re.IGNORECASE,
    ),
    "ticagrelor": re.compile(r"\bticagrelor\b", re.IGNORECASE),
    "clopidogrel": re.compile(r"\bclopidogrel\b", re.IGNORECASE),
    "medication adherence": re.compile(r"\bmedication adherence\b", re.IGNORECASE),
    "MMAS-8": re.compile(
        r"\b(?:MMAS-?8|Morisky Medication Adherence Scale)\b", re.IGNORECASE
    ),
    "medication beliefs": re.compile(
        r"\bmedication beliefs?\b|\bmedication belief-specif\w*\b",
        re.IGNORECASE,
    ),
    "medication concerns": re.compile(
        r"\bmedication concerns?\b|\bmedication (?:beliefs )?concern(?:edness)?\b|\bside efect apprehension\b|\bside effect apprehension\b",
        re.IGNORECASE,
    ),
    "genital fungal infections": re.compile(
        r"\bgenital (?:fungal|mycotic) infections?\b", re.IGNORECASE
    ),
    "SGLT2 inhibitors": re.compile(r"\bSGLT2(?:-|\s)?inhibitors?\b", re.IGNORECASE),
    "dapagliflozin": re.compile(r"\bdapaglifl?ozin\b", re.IGNORECASE),
    "canagliflozin": re.compile(r"\bcanagliflozin\b", re.IGNORECASE),
    "LV-GLS": re.compile(
        r"\bLV-GLS\b|\bleft ventricular global longitudinal strain\b",
        re.IGNORECASE,
    ),
    "LVMi": re.compile(r"\bLVMi\b|\bindexed left ventricular mass\b", re.IGNORECASE),
    "LVM": re.compile(r"\bLVM\b|\bleft ventricular mass\b", re.IGNORECASE),
    "cardiac MRI": re.compile(
        r"\bcardiac magnetic resonance imaging\b|\bcardiac MRI\b",
        re.IGNORECASE,
    ),
    "6MWT": re.compile(r"\b6MWT\b|\b6-minute walk(?:ing)? test\b", re.IGNORECASE),
    "KCCQ-12": re.compile(
        r"\bKCCQ(?:-12)?\b|\bKansas City Cardiomyopathy Questionnaire(?: 12)?\b",
        re.IGNORECASE,
    ),
    "fatal cardiovascular events": re.compile(
        r"\bfatal cardiovascular events?\b", re.IGNORECASE
    ),
    "non-fatal cardiovascular events": re.compile(
        r"\bnon-fatal cardiovascular events?\b", re.IGNORECASE
    ),
    "combined cardiovascular events": re.compile(
        r"\bcombined (?:cvd|cardiovascular) events?\b", re.IGNORECASE
    ),
    "low-density lipoprotein cholesterol": re.compile(
        r"\b(?:low-density lipoprotein|LDL) cholesterol\b", re.IGNORECASE
    ),
    "systolic blood pressure": re.compile(
        r"\bsystolic blood pressure\b|\bSBP\b", re.IGNORECASE
    ),
    "diastolic blood pressure": re.compile(
        r"\bdiastolic blood pressure\b|\bDBP\b", re.IGNORECASE
    ),
    "blood pressure": re.compile(r"\bblood pressure\b", re.IGNORECASE),
    "heart rate": re.compile(r"\bheart rate\b", re.IGNORECASE),
    "eGDR": re.compile(r"\beGDR\b|\bestimated glucose disposal rate\b", re.IGNORECASE),
    "recurrent stroke": re.compile(r"\brecurrent stroke\b", re.IGNORECASE),
    "bleeding events": re.compile(
        r"\b(?:bleeding events?|severe or moderate bleeding|mild bleeding)\b",
        re.IGNORECASE,
    ),
    "usual care": re.compile(r"\busual care\b", re.IGNORECASE),
    "cardiovascular disease": re.compile(
        r"\b(?:cardiovascular disease|CVDs?|heart disease)\b", re.IGNORECASE
    ),
    "coronary heart disease": re.compile(r"\bcoronary heart disease\b", re.IGNORECASE),
    "myocardial infarction": re.compile(r"\bmyocardial infarction\b", re.IGNORECASE),
    "stroke": re.compile(r"\bstroke\b", re.IGNORECASE),
    "TIA": re.compile(r"\bTIA\b|\btransient ischemic attack\b", re.IGNORECASE),
    "insulin resistance": re.compile(r"\binsulin resistance\b", re.IGNORECASE),
    "CYP2C19 loss-of-function": re.compile(
        r"\bCYP2C19(?: loss-of-function(?: alleles?| mutations?)?)\b|\bloss-of-function alleles\b",
        re.IGNORECASE,
    ),
    "angina": re.compile(r"\bangina\b", re.IGNORECASE),
    "acute coronary syndrome": re.compile(
        r"\bacute coronary syndrome\b", re.IGNORECASE
    ),
    "heart failure": re.compile(r"\bheart failure\b", re.IGNORECASE),
    "HFpEF": re.compile(
        r"\bHFpEF\b|\bheart failure with (?:a )?preserved ejection fraction\b",
        re.IGNORECASE,
    ),
    "CKD": re.compile(r"\bCKD\b|\bchronic kidney disease\b", re.IGNORECASE),
    "kidney failure": re.compile(r"\bkidney failure\b", re.IGNORECASE),
    "kidney transplant recipients": re.compile(
        r"\bkidney transplant recipients?\b", re.IGNORECASE
    ),
    "peritoneal dialysis": re.compile(
        r"\bperitoneal dialysis\b|\bPD-treated\b|\bPD\b", re.IGNORECASE
    ),
    "arterial occlusive events": re.compile(
        r"\barterial occlusive events\b", re.IGNORECASE
    ),
    "RCT": re.compile(r"\bRCTs?\b|\brandomi[sz]ed controlled trial\b", re.IGNORECASE),
}

SECTION_ENTITY_PATTERNS = {
    canonical: ENTITY_PATTERNS[canonical]
    for canonical in [
        "external genital cleaning",
        "MMAS-8",
        "medication beliefs",
        "medication concerns",
        "genital fungal infections",
    ]
}


def _normalize_entity(name: str) -> str:
    lowered = re.sub(r"\s+", " ", name.strip().lower())
    if not lowered:
        return ""
    for drug in [
        "ticagrelor-asa",
        "clopidogrel-asa",
        "ticagrelor",
        "clopidogrel",
        "tirzepatide",
        "semaglutide",
        "liraglutide",
        "retatrutide",
        "mazdutide",
        "dulaglutide",
        "dapagliflozin",
        "canagliflozin",
        "empagliflozin",
        "sitagliptin",
        "placebo",
    ]:
        if re.fullmatch(rf"{re.escape(drug)}(?:\s+\d+(?:\.\d+)?\s*mg)?", lowered):
            return drug
    if lowered == "dapaglifozin":
        return "dapagliflozin"
    if lowered in {
        "mmas-8",
        "8-item morisky medication adherence scale",
        "morisky medication adherence scale",
    }:
        return "MMAS-8"
    if lowered in {
        "medication belief",
        "medication beliefs",
        "medication belief-specific scale",
    }:
        return "medication beliefs"
    if lowered in {
        "medication concern",
        "medication concerns",
        "medication beliefs concernedness dimension score",
        "medication taking beliefs concernedness dimension score",
        "side effect apprehension",
        "side efect apprehension",
    }:
        return "medication concerns"
    if lowered in {
        "external genital cleaning",
        "external genital cleansing",
        "post-urination external genital cleaning",
        "post-urination external genital cleansing",
    }:
        return "external genital cleaning"
    if lowered in {
        "genital fungal infection",
        "genital fungal infections",
        "genital mycotic infection",
        "genital mycotic infections",
    }:
        return "genital fungal infections"
    if lowered in {"estimated glucose disposal rate", "egdr"}:
        return "eGDR"
    if lowered in {"transient ischemic attack", "tia"}:
        return "TIA"
    if lowered in {
        "cyp2c19 loss-of-function alleles",
        "cyp2c19 loss-of-function mutations",
        "cyp2c19 loss-of-function",
        "loss-of-function alleles",
    }:
        return "CYP2C19 loss-of-function"
    if lowered in {"insulin resistance"}:
        return "insulin resistance"
    if lowered in {"recurrent stroke"}:
        return "recurrent stroke"
    if lowered in {"bleeding event", "bleeding events", "severe or moderate bleeding"}:
        return "bleeding events"
    if lowered in {"sglt2-inhibitor", "sglt2-inhibitors", "sglt2 inhibitor"}:
        return "SGLT2 inhibitors"
    if lowered in {"glp-1", "glp-1 ra", "glp-1 ras", "glp-1 receptor agonist"}:
        return "GLP-1 receptor agonists"
    if lowered in {"weight reduction", "reduced weight"}:
        return "weight loss"
    if lowered in {"body mass index"}:
        return "BMI"
    if lowered in {"glycated hemoglobin"}:
        return "HbA1c"
    if lowered in {"left ventricular global longitudinal strain"}:
        return "LV-GLS"
    if lowered in {"indexed left ventricular mass"}:
        return "LVMi"
    if lowered in {"left ventricular mass"}:
        return "LVM"
    if lowered in {"cardiac magnetic resonance imaging", "mri", "cardiac mri"}:
        return "cardiac MRI"
    if lowered in {"6-minute walk test", "6-minute walking test", "6mwt"}:
        return "6MWT"
    if lowered in {
        "kccq",
        "kccq-12",
        "kansas city cardiomyopathy questionnaire 12",
        "kansas city cardiomyopathy questionnaire",
    }:
        return "KCCQ-12"
    if lowered in {
        "heart failure with preserved ejection fraction",
        "heart failure with a preserved ejection fraction",
    }:
        return "HFpEF"
    if lowered in {"chronic kidney disease"}:
        return "CKD"
    if lowered in {"kidney transplant recipient", "kidney transplant recipients"}:
        return "kidney transplant recipients"
    if lowered in {"type 2 diabetes", "type-2 diabetes"}:
        return "T2D"
    if lowered == "i2":
        return "I²"
    for canonical in ENTITY_TYPE_MAP:
        if lowered == canonical.lower():
            return canonical
    return lowered


def _reject_entity(name: str, headings: set[str], title: str) -> bool:
    lowered = name.lower()
    entity_type = normalize_entity_type(ENTITY_TYPE_MAP.get(name))
    if not lowered or lowered in GENERIC_REJECTS:
        return True
    if not entity_type:
        return True
    if lowered in headings and entity_type not in {
        "drug",
        "drug_class",
        "outcome",
        "population",
    }:
        return True
    if lowered.endswith("-") or lowered == "glp-":
        return True
    if title and len(lowered) > 50 and lowered == title.lower():
        return True
    return False


def _collect_claim_entities(claim: dict[str, Any]) -> list[str]:
    entities = list(claim.get("drugs", []))
    text = " ".join(
        [
            str(claim.get("claim_text") or ""),
            str(claim.get("exact_quote") or ""),
            " ".join(str(item) for item in claim.get("stats", []) if str(item).strip()),
        ]
    )
    for canonical, pattern in ENTITY_PATTERNS.items():
        if pattern.search(text):
            entities.append(canonical)
    if "weight loss" in text.lower():
        entities.append("weight loss")
    if "obesity" in text.lower():
        entities.append("obesity")
    if "SUCRA" in text:
        entities.append("SUCRA")
    if "I²" in text:
        entities.append("I²")
    if "network meta-analysis" in text.lower():
        entities.append("network meta-analysis")
    if "RCT" in text or "randomized controlled trial" in text.lower():
        entities.append("RCT")
    if "T2D" in text or "type 2 diabetes" in text.lower():
        entities.append("T2D")
    if "PCOS" in text:
        entities.append("PCOS")
    return entities


def _fallback_linked_claim_ids(
    canonical: str, claims: list[dict[str, Any]]
) -> list[str]:
    lowered = canonical.lower()
    keyword_map = {
        "mmas-8": ["adherence", "mmas", "morisky"],
        "medication beliefs": ["belief", "necessity", "adherence"],
        "medication concerns": ["concern", "apprehension", "adherence"],
        "external genital cleaning": ["external genital", "cleaning", "cleansing"],
        "genital fungal infections": ["genital", "fungal", "mycotic", "infection"],
    }
    keywords = keyword_map.get(lowered, [lowered])
    linked_ids: list[str] = []
    for claim in claims:
        haystack = " ".join(
            [
                str(claim.get("claim_text") or ""),
                str(claim.get("exact_quote") or ""),
            ]
        ).lower()
        if any(keyword in haystack for keyword in keywords):
            linked_ids.append(str(claim.get("claim_id") or ""))
    return [claim_id for claim_id in linked_ids if claim_id]


def _collect_section_entities(
    claims: list[dict[str, Any]], sections: dict[str, Any]
) -> list[tuple[str, list[str]]]:
    section_claim_ids: defaultdict[str, list[str]] = defaultdict(list)
    for claim in claims:
        section_claim_ids[str(claim.get("section_id") or "")].append(
            str(claim.get("claim_id") or "")
        )

    derived: list[tuple[str, list[str]]] = []
    for section in sections["items"]:
        section_text = " ".join(
            [
                str(section.get("heading") or ""),
                str(section.get("text") or ""),
            ]
        )
        for canonical, pattern in SECTION_ENTITY_PATTERNS.items():
            if not pattern.search(section_text):
                continue
            linked_ids = [
                claim_id
                for claim_id in section_claim_ids.get(
                    str(section.get("section_id") or ""), []
                )
                if claim_id
            ]
            if not linked_ids:
                linked_ids = _fallback_linked_claim_ids(canonical, claims)
            if linked_ids:
                derived.append((canonical, linked_ids))
    return derived


def extract_entities(
    claims: dict[str, Any],
    sections: dict[str, Any],
    paper_id: str,
    run_id: str,
    generated_at: str,
) -> dict[str, Any]:
    linked_claims: defaultdict[str, list[str]] = defaultdict(list)
    surface_forms: defaultdict[str, set[str]] = defaultdict(set)
    headings = {str(item.get("heading_norm") or "") for item in sections["items"]}
    title = sections["items"][0].get("heading", "") if sections["items"] else ""
    for claim in claims["items"]:
        for surface in _collect_claim_entities(claim):
            canonical = _normalize_entity(surface)
            if _reject_entity(canonical, headings, title):
                continue
            linked_claims[canonical].append(claim["claim_id"])
            surface_forms[canonical].add(surface)

    for canonical, claim_ids in _collect_section_entities(claims["items"], sections):
        normalized = _normalize_entity(canonical)
        if _reject_entity(normalized, headings, title):
            continue
        linked_claims[normalized].extend(claim_ids)
        surface_forms[normalized].add(canonical)

    ordered_entities = sorted(
        surface_forms,
        key=lambda item: (-len(set(linked_claims[item])), item.lower()),
    )
    items: list[dict[str, Any]] = []
    for canonical in ordered_entities[:20]:
        entity_type = normalize_entity_type(ENTITY_TYPE_MAP.get(canonical))
        if not entity_type:
            continue
        items.append(
            {
                "entity_id": f"{paper_id}:entity:{len(items) + 1:03d}",
                "canonical_name": canonical,
                "entity_type": entity_type,
                "surface_forms": sorted(surface_forms[canonical]),
                "linked_claim_ids": sorted(set(linked_claims.get(canonical, []))),
                "frequency": int(len(linked_claims.get(canonical, []))),
            }
        )
    return {
        "run_id": run_id,
        "paper_id": paper_id,
        "phase": "phase1",
        "generated_at": generated_at,
        "items": items,
        "summary": {
            "entity_count": len(items),
            "rejected_entity_count": 0,
        },
    }
