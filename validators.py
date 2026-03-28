"""JSON Schema validation helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft7Validator, RefResolver

from logs import log_warning


SCHEMA_DIR = Path(__file__).parent / "schemas"
_schema_cache: dict[str, dict[str, Any]] = {}


def load_schema(name: str) -> dict[str, Any]:
    if name in _schema_cache:
        return _schema_cache[name]

    candidates = [SCHEMA_DIR / f"{name}.schema.json", SCHEMA_DIR / f"{name}.json"]
    schema_path = next(
        (candidate for candidate in candidates if candidate.exists()), None
    )
    if schema_path is None:
        raise FileNotFoundError(f"Schema 不存在: {candidates[0]}")

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    _schema_cache[name] = schema
    return schema


def _create_resolver() -> RefResolver:
    store: dict[str, Any] = {}
    for schema_file in SCHEMA_DIR.glob("*.json"):
        schema = json.loads(schema_file.read_text(encoding="utf-8"))
        store[schema.get("$id", schema_file.name)] = schema
    return RefResolver(f"file://{SCHEMA_DIR.resolve().as_posix()}/", {}, store=store)


def validate(data: Any, schema_name: str) -> list[str]:
    schema = load_schema(schema_name)
    validator = Draft7Validator(schema, resolver=_create_resolver())
    errors: list[str] = []
    for error in validator.iter_errors(data):
        path = (
            " → ".join(str(part) for part in error.absolute_path)
            if error.absolute_path
            else "(root)"
        )
        errors.append(f"[{path}] {error.message}")
    return errors


def validate_output(data: Any, schema_name: str) -> bool:
    errors = validate(data, schema_name)
    if errors:
        log_warning(
            f"Schema 校验失败 [{schema_name}]",
            error_count=len(errors),
            sample=errors[:3],
        )
        return False
    return True


def validate_input(data: Any, schema_name: str, strict: bool = False) -> bool:
    errors = validate(data, schema_name)
    if errors:
        if strict:
            raise ValueError(
                f"Schema 校验失败 [{schema_name}]:\n" + "\n".join(errors[:10])
            )
        log_warning(
            f"Schema 校验失败 [{schema_name}]",
            error_count=len(errors),
            sample=errors[:3],
        )
        return False
    return True


def list_schemas() -> list[str]:
    if not SCHEMA_DIR.exists():
        return []
    schemas: list[str] = []
    for schema_file in SCHEMA_DIR.glob("*.json"):
        name = schema_file.stem
        if name.endswith(".schema"):
            name = name[: -len(".schema")]
        schemas.append(name)
    return sorted(schemas)


def validate_file(
    json_path: str | Path, schema_name: str, strict: bool = False
) -> bool:
    path = Path(json_path)
    if not path.exists():
        if strict:
            raise FileNotFoundError(f"文件不存在: {path}")
        log_warning("文件不存在", path=str(path))
        return False
    data = json.loads(path.read_text(encoding="utf-8"))
    return validate_input(data, schema_name, strict=strict)


if __name__ == "__main__":
    print(",".join(list_schemas()))
