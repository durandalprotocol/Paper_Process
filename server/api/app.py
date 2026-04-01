from __future__ import annotations


def build_app_metadata() -> dict[str, object]:
    return {
        "application": "architect-addition-server",
        "status": "skeleton",
        "root_modules": [
            "api",
            "orchestrator",
            "stages",
            "domain",
            "infrastructure",
            "workers",
            "core",
        ],
    }
