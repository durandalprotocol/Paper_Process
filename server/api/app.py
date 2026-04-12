from __future__ import annotations


def build_app_metadata() -> dict[str, object]:
    return {
        "application": "architect-addition-server",
        "status": "server-formal-entry",
        "root_modules": [
            "api",
            "orchestrator",
            "stages",
            "domain",
            "infrastructure",
            "workers",
            "core",
        ],
        "formal_stage_chain": [
            "paper_intake",
            "plugin_preprocess",
            "paper_parse",
            "structured_preprocess",
            "final_claim_extract",
            "claim_relation_build",
            "report_assemble",
        ],
    }
