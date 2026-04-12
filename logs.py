"""Lightweight logging helpers for execute-time runs."""

from __future__ import annotations

import functools
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any


_flow_logger: logging.Logger | None = None
_data_logger: logging.Logger | None = None
_log_id: str | None = None
_log_dir: Path | None = None
_base_context: dict[str, Any] = {}
_trace_index: list[dict[str, Any]] = []


def _now() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _merge_context(
    context: dict[str, Any] | None = None, **kwargs: Any
) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    merged.update(_base_context)
    if context:
        merged.update(context)
    for key, value in kwargs.items():
        if value is not None:
            merged[key] = value
    return merged


def _format_context(context: dict[str, Any] | None = None) -> str:
    if not context:
        return ""
    parts = [f"{key}={value}" for key, value in sorted(context.items())]
    return f" [{' '.join(parts)}]"


def _load_existing_index(index_path: Path) -> list[dict[str, Any]]:
    if not index_path.exists():
        return []
    try:
        payload = json.loads(index_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return payload if isinstance(payload, list) else []


def _normalize_for_index(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {str(key): _normalize_for_index(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_normalize_for_index(item) for item in value]
    return str(value)


def _append_index(
    event_type: str,
    label: str,
    context: dict[str, Any],
    payload: Any | None = None,
    message: str | None = None,
):
    entry = {
        "timestamp": _now(),
        "event_type": event_type,
        "label": label,
        **_normalize_for_index(context),
    }
    if payload is not None:
        entry["payload_summary"] = summarize(payload)
    if message:
        entry["message"] = message
    _trace_index.append(entry)


def setup_loggers(
    run_dir: str | None = None,
    log_id: str | None = None,
    context: dict[str, Any] | None = None,
):
    global _flow_logger, _data_logger, _log_id, _log_dir, _trace_index, _base_context

    next_log_id = log_id or datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    base_dir = Path(run_dir) / "logs" if run_dir else Path("logs") / next_log_id
    next_log_dir = base_dir / next_log_id if run_dir else base_dir
    index_path = next_log_dir / "index.json"

    if _flow_logger and next_log_id == _log_id and _log_dir == next_log_dir:
        _base_context = dict(context or {})
        ready_context = _merge_context(
            {"log_id": _log_id, "log_dir": _log_dir.as_posix() if _log_dir else ""}
        )
        _flow_logger.info(f"=== logging ready ==={_format_context(ready_context)}")
        _append_index("lifecycle", "logging_ready", ready_context)
        return _flow_logger, _data_logger

    _log_id = next_log_id
    if run_dir:
        _log_dir = base_dir / _log_id
    else:
        _log_dir = base_dir
    _log_dir.mkdir(parents=True, exist_ok=True)
    _base_context = dict(context or {})

    flow_path = _log_dir / "flow.log"
    data_path = _log_dir / "data.log"

    _flow_logger = logging.getLogger(f"architect_addition.flow.{_log_id}")
    _flow_logger.setLevel(logging.INFO)
    _flow_logger.handlers.clear()
    _flow_logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"
    )
    file_handler = logging.FileHandler(flow_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    _flow_logger.addHandler(file_handler)
    _flow_logger.addHandler(stream_handler)

    _data_logger = logging.getLogger(f"architect_addition.data.{_log_id}")
    _data_logger.setLevel(logging.INFO)
    _data_logger.handlers.clear()
    _data_logger.propagate = False
    data_handler = logging.FileHandler(data_path, encoding="utf-8")
    data_handler.setFormatter(formatter)
    _data_logger.addHandler(data_handler)

    _trace_index = _load_existing_index(index_path)
    ready_context = _merge_context({"log_id": _log_id, "log_dir": _log_dir.as_posix()})
    _flow_logger.info(f"=== logging ready ==={_format_context(ready_context)}")
    _append_index("lifecycle", "logging_ready", ready_context)
    return _flow_logger, _data_logger


def get_log_id() -> str | None:
    return _log_id


def get_log_dir() -> Path | None:
    return _log_dir


def get_flow_logger() -> logging.Logger:
    global _flow_logger
    if _flow_logger is None:
        setup_loggers()
    assert _flow_logger is not None
    return _flow_logger


def get_data_logger() -> logging.Logger:
    global _data_logger
    if _data_logger is None:
        setup_loggers()
    assert _data_logger is not None
    return _data_logger


def summarize(obj: Any, max_str: int = 160, max_items: int = 5, depth: int = 0) -> str:
    if depth > 2:
        return "<depth-limit>"
    if obj is None or isinstance(obj, (bool, int, float)):
        return str(obj)
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, str):
        lower = obj.lower()
        if any(
            token in lower
            for token in ["api_key", "apikey", "secret", "token", "password", "sk-"]
        ):
            return "***REDACTED***"
        if len(obj) <= max_str:
            return repr(obj)
        return repr(obj[:max_str]) + f"...({len(obj)} chars)"
    if isinstance(obj, dict):
        items = list(obj.items())[:max_items]
        parts = []
        for key, value in items:
            if any(
                token in str(key).lower()
                for token in ["api_key", "apikey", "secret", "token", "password"]
            ):
                parts.append(f"{key}=***REDACTED***")
            else:
                parts.append(
                    f"{key}={summarize(value, max_str=max_str // 2, max_items=3, depth=depth + 1)}"
                )
        suffix = "..." if len(obj) > max_items else ""
        return "{" + ", ".join(parts) + suffix + "}"
    if isinstance(obj, (list, tuple, set)):
        seq = list(obj)[:max_items]
        parts = [
            summarize(item, max_str=max_str // 2, max_items=3, depth=depth + 1)
            for item in seq
        ]
        suffix = "..." if len(obj) > max_items else ""
        return f"[{', '.join(parts)}{suffix}]"
    return repr(obj)


def log_step(step_name: str, context: dict[str, Any] | None = None, **kwargs: Any):
    merged = _merge_context(context, **kwargs)
    get_flow_logger().info(f"== {step_name} =={_format_context(merged)}")
    _append_index("step", step_name, merged)


def log_data(
    label: str, data: Any, context: dict[str, Any] | None = None, **kwargs: Any
):
    merged = _merge_context(context, **kwargs)
    message = f"{label}: {summarize(data)}{_format_context(merged)}"
    get_flow_logger().info(message)
    get_data_logger().info(message)
    _append_index("data", label, merged, payload=data)


def log_warning(message: str, context: dict[str, Any] | None = None, **kwargs: Any):
    merged = _merge_context(context, **kwargs)
    get_flow_logger().warning(f"{message}{_format_context(merged)}")
    _append_index("warning", message, merged)


def trace(func):
    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any):
        started_at = _now()
        log_step(f"trace:{func.__name__}", started_at=started_at)
        try:
            result = func(*args, **kwargs)
            _trace_index.append(
                {"function": func.__name__, "started_at": started_at, "status": "ok"}
            )
            log_data(f"trace:{func.__name__}:result", result)
            return result
        except Exception as exc:  # pragma: no cover - passthrough logging
            _trace_index.append(
                {
                    "function": func.__name__,
                    "started_at": started_at,
                    "status": "error",
                    "error": str(exc),
                }
            )
            log_warning(f"trace failed: {func.__name__}", error=str(exc))
            raise

    return wrapper


def finalize_logs():
    if _log_dir is None:
        return
    index_path = _log_dir / "index.json"
    finalized_context = _merge_context({"index_path": index_path.as_posix()})
    _append_index("lifecycle", "logging_finalized", finalized_context)
    index_path.write_text(
        json.dumps(_trace_index, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    get_flow_logger().info(f"logging finalized{_format_context(finalized_context)}")
