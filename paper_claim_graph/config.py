from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
from pathlib import Path
from typing import Any


ALLOWED_GROUPS = ["L1", "L2", "OCR", "EMBEDDING"]
RUNTIME_FIELDS = ["provider", "model", "base_url", "api_key"]
GEMINI_NATIVE_PROVIDERS = {"bltcy", "google", "gemini", "google-ai-studio"}
OPENAI_RESPONSES_PROVIDER_HINTS = {"foxcode", "newcli", "codex", "opus5"}
OPENAI_COMPATIBLE_PROVIDER_HINTS = {"foxcode", "newcli", "codex", "opus5"}
REPO_CREDENTIALS_RELATIVE_PATH = Path("credentials") / "credentials.json"
OPENROUTER_API_BASE_URL = "https://openrouter.ai/api/v1"


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def _is_repo_path(path: Path) -> bool:
    return path.is_relative_to(_repo_root())


def _repo_credentials_path() -> Path:
    return (_repo_root() / REPO_CREDENTIALS_RELATIVE_PATH).resolve()


def _is_repo_credentials_path(path: Path) -> bool:
    return path.resolve() == _repo_credentials_path()


def _normalize_private_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("私有配置文件顶层必须为 JSON object")
    normalized: dict[str, Any] = {}
    for group_name, group_payload in payload.items():
        canonical_group = str(group_name).upper()
        if canonical_group not in ALLOWED_GROUPS or not isinstance(group_payload, dict):
            continue
        normalized[canonical_group] = {
            str(field).lower(): str(value).strip()
            for field, value in group_payload.items()
            if str(field).lower() in RUNTIME_FIELDS and value is not None
        }
    return normalized


def load_private_config_from_path(
    config_path: str | Path, *, allow_repo_credentials_path: bool = False
) -> dict[str, Any]:
    path = Path(config_path).expanduser().resolve()
    if _is_repo_path(path) and not (
        allow_repo_credentials_path and _is_repo_credentials_path(path)
    ):
        raise ValueError("私有配置文件不得位于仓库目录内")
    if not path.exists():
        raise FileNotFoundError(f"私有配置文件不存在: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return _normalize_private_payload(payload)


def bridge_private_config(
    source_path: str | Path, target_path: str | Path | None = None
) -> Path:
    source = Path(source_path).expanduser().resolve()
    if not source.exists():
        raise FileNotFoundError(f"桥接源文件不存在: {source}")
    payload = _normalize_private_payload(json.loads(source.read_text(encoding="utf-8")))
    if not payload:
        raise ValueError("桥接源文件不包含任何可识别的 provider group")

    if target_path is None:
        bridge_root = Path.home() / ".paper-claim-graph" / "bridged-private-configs"
        fingerprint = hashlib.sha256(str(source).encode("utf-8")).hexdigest()[:12]
        target = bridge_root / f"{source.stem}-{fingerprint}.json"
    else:
        target = Path(target_path).expanduser().resolve()

    if _is_repo_path(target):
        raise ValueError("桥接目标文件不得位于仓库目录内")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return target


def _load_private_config() -> dict[str, Any]:
    config_path = os.environ.get("PAPER_CLAIM_GRAPH_PRIVATE_CONFIG")
    if not config_path:
        return {}
    return load_private_config_from_path(config_path, allow_repo_credentials_path=True)


def _load_repo_credentials_config() -> dict[str, Any]:
    credentials_path = _repo_credentials_path()
    if not credentials_path.exists():
        return {}
    payload = json.loads(credentials_path.read_text(encoding="utf-8"))
    return _normalize_private_payload(payload)


def _read_group(
    prefix: str,
    repo_config: dict[str, Any],
    private_config: dict[str, Any],
) -> dict[str, Any]:
    env_payload: dict[str, str] = {}
    for key in ["PROVIDER", "MODEL", "BASE_URL", "API_KEY"]:
        env_key = f"{prefix}_{key}"
        value = os.environ.get(env_key)
        if value:
            env_payload[key.lower()] = value

    repo_payload = repo_config.get(prefix, {}) if isinstance(repo_config, dict) else {}
    private_payload = (
        private_config.get(prefix, {}) if isinstance(private_config, dict) else {}
    )

    runtime_payload: dict[str, str] = {}
    field_sources: dict[str, str] = {}
    for field in RUNTIME_FIELDS:
        if env_payload.get(field):
            runtime_payload[field] = str(env_payload.get(field) or "").strip()
            field_sources[field] = "env"
            continue
        if repo_payload.get(field):
            runtime_payload[field] = str(repo_payload.get(field) or "").strip()
            field_sources[field] = "repo_credentials"
            continue
        if private_payload.get(field):
            runtime_payload[field] = str(private_payload.get(field) or "").strip()
            field_sources[field] = "private_config"
            continue
        runtime_payload[field] = ""
        field_sources[field] = "none"

    config_source_parts = [
        source
        for source in ["env", "repo_credentials", "private_config"]
        if source in set(field_sources.values())
    ]
    return {
        "name": prefix,
        "configured": any(runtime_payload.get(field) for field in RUNTIME_FIELDS),
        "live_ready": all(
            runtime_payload.get(field) for field in ["model", "base_url", "api_key"]
        ),
        "provider": runtime_payload.get("provider") or "",
        "model": runtime_payload.get("model") or "",
        "base_url_present": bool(runtime_payload.get("base_url")),
        "api_key_present": bool(runtime_payload.get("api_key")),
        "config_source": "+".join(config_source_parts)
        if config_source_parts
        else "none",
        "field_sources": field_sources,
        "runtime": runtime_payload,
    }


def _looks_openai_compatible_surface(host: str, path: str) -> bool:
    if host.endswith("openrouter.ai"):
        return True
    return (
        path.endswith("/chat/completions")
        or path.endswith("/responses")
        or path.endswith("/v1")
        or path.endswith("/api/v1")
    )


def _looks_gemini_native_surface(host: str, path: str) -> bool:
    return host.endswith("generativelanguage.googleapis.com") or path.startswith(
        "/gemini"
    )


def _prefers_openai_responses(provider: str, model: str, host: str, path: str) -> bool:
    provider_lower = provider.strip().lower()
    model_lower = model.strip().lower()
    if path.endswith("/responses"):
        return True
    if host.endswith("code.newcli.com") and "/codex" in path:
        return (
            model_lower.startswith("gpt-5")
            or provider_lower in OPENAI_RESPONSES_PROVIDER_HINTS
        )
    return False


def describe_provider_sdk(group_payload: dict[str, Any]) -> dict[str, str]:
    if not group_payload.get("live_ready"):
        return {
            "sdk_family": "none",
            "sdk_reason": "Provider group is not live-ready.",
            "request_mode": "none",
            "request_path": "",
            "transport_surface": "none/none",
        }

    runtime = group_payload.get("runtime", {})
    provider = str(group_payload.get("provider") or runtime.get("provider") or "")
    model = str(group_payload.get("model") or runtime.get("model") or "")
    base_url = str(runtime.get("base_url") or "").strip()
    parsed = urllib.parse.urlparse(base_url)
    host = parsed.netloc.lower()
    path = parsed.path.rstrip("/").lower()
    provider_lower = provider.strip().lower()
    group_name = str(group_payload.get("name") or "").upper()
    model_lower = model.strip().lower()
    model_is_gemini = model_lower.startswith("gemini") or "/gemini" in model_lower

    if host.endswith("openrouter.ai") or provider_lower == "openrouter":
        request_mode = "embeddings" if group_name == "EMBEDDING" else "chat.completions"
        request_path = (
            "/embeddings" if request_mode == "embeddings" else "/chat/completions"
        )
        return {
            "sdk_family": "openai-compatible",
            "sdk_reason": "OpenRouter stays on the OpenAI-compatible SDK even when the model name is Gemini-branded.",
            "request_mode": request_mode,
            "request_path": request_path,
            "transport_surface": f"openai-compatible/{request_mode}",
        }

    if provider_lower in OPENAI_COMPATIBLE_PROVIDER_HINTS and group_name in {
        "L1",
        "L2",
        "EMBEDDING",
    }:
        request_mode = "embeddings" if group_name == "EMBEDDING" else "responses"
        request_path = (
            "/responses"
            if request_mode == "responses"
            else "/embeddings"
            if request_mode == "embeddings"
            else "/chat/completions"
        )
        return {
            "sdk_family": "openai-compatible",
            "sdk_reason": "Provider family is pinned to the OpenAI-compatible SDK for L1/L2/embedding runtime unification.",
            "request_mode": request_mode,
            "request_path": request_path,
            "transport_surface": f"openai-compatible/{request_mode}",
        }

    if (
        (
            provider_lower in GEMINI_NATIVE_PROVIDERS
            or _looks_gemini_native_surface(host, path)
        )
        and model_is_gemini
        and not _looks_openai_compatible_surface(host, path)
    ):
        return {
            "sdk_family": "gemini-native",
            "sdk_reason": "Provider/base_url matches a Gemini-native route, so the configured base_url is used with the Gemini SDK as-is.",
            "request_mode": "generate_content",
            "request_path": "/models/*:generateContent",
            "transport_surface": "gemini-native/generate_content",
        }

    if _looks_openai_compatible_surface(host, path) or provider_lower in {
        "openai",
        "azure-openai",
    }:
        request_mode = (
            "responses"
            if _prefers_openai_responses(provider_lower, model_lower, host, path)
            else "chat.completions"
        )
        request_path = (
            "/responses" if request_mode == "responses" else "/chat/completions"
        )
        sdk_reason = "Provider/base_url matches an OpenAI-compatible API surface."
        if request_mode == "responses":
            sdk_reason = "Provider/base_url matches an OpenAI-compatible API surface, and this model is pinned to the OpenAI Responses API."
        return {
            "sdk_family": "openai-compatible",
            "sdk_reason": sdk_reason,
            "request_mode": request_mode,
            "request_path": request_path,
            "transport_surface": f"openai-compatible/{request_mode}",
        }

    request_mode = (
        "responses"
        if _prefers_openai_responses(provider_lower, model_lower, host, path)
        else "chat.completions"
    )
    request_path = "/responses" if request_mode == "responses" else "/chat/completions"
    return {
        "sdk_family": "openai-compatible",
        "sdk_reason": "Defaulting to the OpenAI-compatible SDK unless provider and base_url indicate a Gemini-native route.",
        "request_mode": request_mode,
        "request_path": request_path,
        "transport_surface": f"openai-compatible/{request_mode}",
    }


def _bridge_same_vendor_l1_runtime(groups: dict[str, Any]) -> dict[str, Any]:
    l1 = groups.get("L1")
    l2 = groups.get("L2")
    if not isinstance(l1, dict) or not isinstance(l2, dict):
        return groups
    if not l1.get("live_ready") or not l2.get("live_ready"):
        return groups
    l1_provider = str(l1.get("provider") or "").strip().lower()
    l2_provider = str(l2.get("provider") or "").strip().lower()
    if not l1_provider or l1_provider != l2_provider:
        return groups
    l1_runtime = dict(l1.get("runtime") or {})
    l2_runtime = dict(l2.get("runtime") or {})
    l1_parsed = urllib.parse.urlparse(str(l1_runtime.get("base_url") or "").strip())
    l2_parsed = urllib.parse.urlparse(str(l2_runtime.get("base_url") or "").strip())
    if not l1_parsed.netloc or l1_parsed.netloc.lower() != l2_parsed.netloc.lower():
        return groups
    if not l1_parsed.path.rstrip("/").lower().startswith("/gemini"):
        return groups
    if not l2_parsed.path.rstrip("/").lower().endswith("/v1"):
        return groups
    bridged_l1 = {**l1}
    bridged_l1_runtime = {
        **l1_runtime,
        "base_url": str(l2_runtime.get("base_url") or ""),
    }
    bridged_l1["runtime"] = bridged_l1_runtime
    bridged_l1["base_url_present"] = bool(bridged_l1_runtime.get("base_url"))
    bridged_l1["config_source"] = (
        f"{l1.get('config_source', 'none')}+l2_base_url_bridge"
    )
    field_sources = dict(bridged_l1.get("field_sources") or {})
    field_sources["base_url"] = "l2_runtime_bridge"
    bridged_l1["field_sources"] = field_sources
    return {**groups, "L1": bridged_l1}


def _apply_provider_runtime_binding_fixes(groups: dict[str, Any]) -> dict[str, Any]:
    embedding = groups.get("EMBEDDING")
    if not isinstance(embedding, dict):
        return groups

    normalized_embedding = {**embedding}
    runtime = dict(normalized_embedding.get("runtime") or {})
    field_sources = dict(normalized_embedding.get("field_sources") or {})
    binding_adjustments = list(normalized_embedding.get("binding_adjustments") or [])

    provider = str(
        runtime.get("provider") or normalized_embedding.get("provider") or ""
    )
    base_url = str(runtime.get("base_url") or "").strip()
    api_key = str(runtime.get("api_key") or "").strip()
    parsed = urllib.parse.urlparse(base_url)
    host = parsed.netloc.lower()

    if (
        provider.strip().lower() == "openrouter"
        and api_key.startswith("sk-or-")
        and host != "openrouter.ai"
    ):
        runtime["base_url"] = OPENROUTER_API_BASE_URL
        normalized_embedding["runtime"] = runtime
        normalized_embedding["base_url_present"] = True
        binding_adjustments.append(
            "normalized EMBEDDING base_url to https://openrouter.ai/api/v1 for openrouter provider + sk-or-* key"
        )
        normalized_embedding["binding_adjustments"] = binding_adjustments
        field_sources["base_url"] = "provider_binding_fix"
        normalized_embedding["field_sources"] = field_sources
        normalized_embedding["config_source"] = (
            f"{normalized_embedding.get('config_source', 'none')}+provider_binding_fix"
        )

    return {**groups, "EMBEDDING": normalized_embedding}


def describe_runtime_binding(group_payload: dict[str, Any]) -> dict[str, Any]:
    runtime = group_payload.get("runtime", {})
    base_url = str(runtime.get("base_url") or "").strip()
    parsed = urllib.parse.urlparse(base_url)
    return {
        "provider": str(group_payload.get("provider") or runtime.get("provider") or ""),
        "model": str(group_payload.get("model") or runtime.get("model") or ""),
        "base_url": base_url,
        "base_url_host": parsed.netloc.lower(),
        "base_url_path": parsed.path.rstrip("/"),
        "config_source": group_payload.get("config_source", "none"),
        "field_sources": dict(group_payload.get("field_sources") or {}),
        "binding_adjustments": list(group_payload.get("binding_adjustments") or []),
        "api_key_present": bool(runtime.get("api_key")),
        "api_key_source": str(
            (group_payload.get("field_sources") or {}).get("api_key") or "none"
        ),
    }


def load_config() -> dict[str, Any]:
    repo_config = _load_repo_credentials_config()
    private_config = _load_private_config()
    groups = {
        group: _read_group(group, repo_config, private_config)
        for group in ALLOWED_GROUPS
    }
    groups = _bridge_same_vendor_l1_runtime(groups)
    groups = _apply_provider_runtime_binding_fixes(groups)
    return {
        "repo_credentials_path_present": _repo_credentials_path().exists(),
        "private_config_path_present": bool(
            os.environ.get("PAPER_CLAIM_GRAPH_PRIVATE_CONFIG")
        ),
        "groups": groups,
        "run_root": "runs",
        "input_root": "paper-assets",
    }


def manifest_provider_summary(config: dict[str, Any]) -> dict[str, Any]:
    groups = config["groups"]
    return {
        "repo_credentials_path_present": bool(
            config.get("repo_credentials_path_present")
        ),
        "private_config_path_present": bool(config.get("private_config_path_present")),
        "configured_groups": [
            name for name, payload in groups.items() if payload["configured"]
        ],
        "groups": {
            name: {
                "configured": payload["configured"],
                "live_ready": payload["live_ready"],
                "provider": payload["provider"],
                "model": payload["model"],
                "config_source": payload.get("config_source", "none"),
                "sdk_family": describe_provider_sdk(payload)["sdk_family"],
                "sdk_reason": describe_provider_sdk(payload)["sdk_reason"],
                "request_mode": describe_provider_sdk(payload)["request_mode"],
                "request_path": describe_provider_sdk(payload)["request_path"],
                "transport_surface": describe_provider_sdk(payload)[
                    "transport_surface"
                ],
                "model_role": name,
                "base_url_present": payload["base_url_present"],
                "api_key_present": payload["api_key_present"],
                "base_url_host": describe_runtime_binding(payload)["base_url_host"],
                "base_url_path": describe_runtime_binding(payload)["base_url_path"],
                "api_key_source": describe_runtime_binding(payload)["api_key_source"],
                "binding_adjustments": describe_runtime_binding(payload)[
                    "binding_adjustments"
                ],
            }
            for name, payload in groups.items()
        },
    }
