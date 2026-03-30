from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse, urlunparse


DATABASE_URL_ENV_KEYS = (
    "PAPER_CLAIM_GRAPH_DATABASE_URL",
    "DATABASE_URL",
)
DEFAULT_CONNECT_TIMEOUT_SEC = 5
DEFAULT_STATEMENT_TIMEOUT_MS = 30000
DEFAULT_DB_APP_NAME = "paper-claim-graph"
REPO_CREDENTIALS_RELATIVE_PATH = Path("credentials") / "credentials.json"


@dataclass(frozen=True)
class DatabaseRuntimeConfig:
    source: str
    url: str
    scheme: str
    host: str
    port: int | None
    database: str
    user: str
    password_present: bool
    connect_timeout_sec: int
    statement_timeout_ms: int
    app_name: str
    sslmode: str | None
    configured: bool


def _get_first_env(keys: tuple[str, ...]) -> tuple[str, str]:
    for key in keys:
        value = str(os.environ.get(key) or "").strip()
        if value:
            return key, value
    return "none", ""


def _repo_credentials_database_url() -> str:
    credentials_path = (
        Path(__file__).resolve().parent.parent.parent / REPO_CREDENTIALS_RELATIVE_PATH
    ).resolve()
    if not credentials_path.exists():
        return ""
    payload = json.loads(credentials_path.read_text(encoding="utf-8"))
    database_payload = payload.get("DATABASE")
    if not isinstance(database_payload, dict):
        return ""
    return str(database_payload.get("access_key") or "").strip()


def _to_int(raw: str | None, default: int) -> int:
    try:
        return int(str(raw or "").strip())
    except ValueError:
        return default


def redact_database_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.scheme:
        return ""
    user_part = parsed.username or "<user>"
    password_part = ":<password>" if parsed.password else ""
    host_part = parsed.hostname or "<host>"
    port_part = f":{parsed.port}" if parsed.port else ""
    netloc = f"{user_part}{password_part}@{host_part}{port_part}"
    return urlunparse(
        (
            parsed.scheme,
            netloc,
            parsed.path,
            parsed.params,
            parsed.query,
            parsed.fragment,
        )
    )


def load_database_runtime_config(*, strict: bool = False) -> DatabaseRuntimeConfig:
    source, url = _get_first_env(DATABASE_URL_ENV_KEYS)
    if not url:
        url = _repo_credentials_database_url()
        if url:
            source = "repo_credentials"
    if not url:
        if strict:
            raise ValueError("DATABASE_URL 未配置")
        return DatabaseRuntimeConfig(
            source=source,
            url="",
            scheme="",
            host="",
            port=None,
            database="",
            user="",
            password_present=False,
            connect_timeout_sec=DEFAULT_CONNECT_TIMEOUT_SEC,
            statement_timeout_ms=DEFAULT_STATEMENT_TIMEOUT_MS,
            app_name=str(
                os.environ.get("PAPER_CLAIM_GRAPH_DB_APP_NAME") or DEFAULT_DB_APP_NAME
            ),
            sslmode=None,
            configured=False,
        )

    parsed = urlparse(url)
    if not parsed.scheme.startswith("postgres"):
        raise ValueError("DATABASE_URL 必须使用 postgres/postgresql scheme")

    query = parse_qs(parsed.query)
    connect_timeout_sec = _to_int(
        os.environ.get("PAPER_CLAIM_GRAPH_DB_CONNECT_TIMEOUT_SEC")
        or (query.get("connect_timeout") or [None])[0],
        DEFAULT_CONNECT_TIMEOUT_SEC,
    )
    statement_timeout_ms = _to_int(
        os.environ.get("PAPER_CLAIM_GRAPH_DB_STATEMENT_TIMEOUT_MS"),
        DEFAULT_STATEMENT_TIMEOUT_MS,
    )
    sslmode = (
        str(
            os.environ.get("PAPER_CLAIM_GRAPH_DB_SSLMODE")
            or (query.get("sslmode") or [None])[0]
            or ""
        ).strip()
        or None
    )
    return DatabaseRuntimeConfig(
        source=source,
        url=url,
        scheme=parsed.scheme,
        host=parsed.hostname or "",
        port=parsed.port,
        database=(parsed.path or "").lstrip("/"),
        user=parsed.username or "",
        password_present=bool(parsed.password),
        connect_timeout_sec=connect_timeout_sec,
        statement_timeout_ms=statement_timeout_ms,
        app_name=str(
            os.environ.get("PAPER_CLAIM_GRAPH_DB_APP_NAME") or DEFAULT_DB_APP_NAME
        ),
        sslmode=sslmode,
        configured=True,
    )


def summarize_database_runtime_config(
    config: DatabaseRuntimeConfig | None = None,
) -> dict[str, Any]:
    config = config or load_database_runtime_config(strict=False)
    return {
        "configured": config.configured,
        "source": config.source,
        "url_redacted": redact_database_url(config.url),
        "scheme": config.scheme,
        "host": config.host,
        "port": config.port,
        "database": config.database,
        "user_present": bool(config.user),
        "password_present": config.password_present,
        "connect_timeout_sec": config.connect_timeout_sec,
        "statement_timeout_ms": config.statement_timeout_ms,
        "app_name": config.app_name,
        "sslmode": config.sslmode,
    }


def connect_database(config: DatabaseRuntimeConfig | None = None):
    config = config or load_database_runtime_config(strict=True)
    if not config.configured:
        raise ValueError("DATABASE_URL 未配置")
    try:
        import psycopg  # type: ignore
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "未安装 psycopg；G1 仅提供连接安全层与迁移入口，不自动声明 live DB ready。"
        ) from exc
    return psycopg.connect(
        config.url,
        connect_timeout=config.connect_timeout_sec,
        application_name=config.app_name,
        options=f"-c statement_timeout={config.statement_timeout_ms}",
    )
