"""
JSON Schema 数据契约校验器

功能:
- 加载 schemas/ 目录下的 JSON Schema 文件
- 校验 dict 数据是否符合契约
- 支持 $ref 引用其他 schema
- 与 logs.py 集成，校验失败自动 log_warning

使用方式:
    from validators import validate_output, validate_input

    # 输出前校验（失败 log_warning，继续执行）
    validate_output(data, "stage1_output")

    # 输入时校验（strict=True 失败 raise）
    validate_input(data, "stage1_output", strict=True)
"""

import json
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft7Validator, RefResolver, ValidationError
except ImportError:
    raise ImportError("请安装 jsonschema：python -m pip install -r requirements.txt")

from logs import log_warning, get_flow_logger


# ============ 配置 ============
SCHEMA_DIR = Path(__file__).parent / "schemas"


# ============ Schema 加载 ============
_schema_cache: dict[str, dict] = {}


def load_schema(name: str) -> dict:
    """
    加载 schema 文件

    参数:
        name: schema 名称（不含 .schema.json 后缀）

    返回:
        schema dict

    示例:
        schema = load_schema("stage1_output")
        # 加载 schemas/stage1_output.schema.json
    """
    if name in _schema_cache:
        return _schema_cache[name]

    # 尝试两种命名方式
    candidates = [
        SCHEMA_DIR / f"{name}.schema.json",
        SCHEMA_DIR / f"{name}.json",
    ]

    schema_path = None
    for path in candidates:
        if path.exists():
            schema_path = path
            break

    if not schema_path:
        raise FileNotFoundError(f"Schema 不存在: {candidates[0]}")

    with open(schema_path, "r", encoding="utf-8") as f:
        schema = json.load(f)

    _schema_cache[name] = schema
    return schema


def _create_resolver() -> RefResolver:
    """创建 $ref 解析器，支持跨文件引用"""
    # 加载所有 schema 作为 store
    store = {}
    if SCHEMA_DIR.exists():
        for schema_file in SCHEMA_DIR.glob("*.json"):
            with open(schema_file, "r", encoding="utf-8") as f:
                schema = json.load(f)
                schema_id = schema.get("$id", schema_file.name)
                store[schema_id] = schema

    # 使用 file:// URI 作为基础
    base_uri = f"file://{SCHEMA_DIR.absolute()}/"
    return RefResolver(base_uri, {}, store=store)


# ============ 校验函数 ============
def validate(data: dict, schema_name: str) -> list[str]:
    """
    校验数据是否符合 schema

    参数:
        data: 要校验的 dict
        schema_name: schema 名称

    返回:
        错误列表（空列表表示通过）

    示例:
        errors = validate(output_data, "stage1_output")
        if errors:
            for err in errors:
                print(err)
    """
    schema = load_schema(schema_name)
    resolver = _create_resolver()
    validator = Draft7Validator(schema, resolver=resolver)

    errors = []
    for error in validator.iter_errors(data):
        # 格式化错误路径
        path = " → ".join(str(p) for p in error.absolute_path) if error.absolute_path else "(root)"
        errors.append(f"[{path}] {error.message}")

    return errors


def validate_output(data: dict, schema_name: str) -> bool:
    """
    输出前校验（宽松模式）

    - 失败时调用 log_warning 记录，但继续执行
    - 适用于：阶段输出前校验

    参数:
        data: 输出数据
        schema_name: schema 名称

    返回:
        True=通过, False=有错误

    示例:
        if not validate_output(result, "stage1_output"):
            print("警告：输出数据不符合契约")
    """
    errors = validate(data, schema_name)

    if errors:
        log_warning(f"Schema 校验失败 [{schema_name}]: {len(errors)} 个错误")
        for err in errors[:5]:  # 最多显示5个
            log_warning(f"  • {err}")
        if len(errors) > 5:
            log_warning(f"  • ...还有 {len(errors) - 5} 个错误")
        return False

    return True


def validate_input(data: dict, schema_name: str, strict: bool = False) -> bool:
    """
    输入时校验

    参数:
        data: 输入数据
        schema_name: schema 名称
        strict: True=失败抛异常, False=失败仅警告

    返回:
        True=通过, False=有错误（仅 strict=False 时）

    异常:
        ValueError: strict=True 且校验失败时

    示例:
        # 宽松模式
        validate_input(data, "stage1_output")

        # 严格模式
        validate_input(data, "stage1_output", strict=True)  # 失败会 raise
    """
    errors = validate(data, schema_name)

    if errors:
        if strict:
            error_msg = f"Schema 校验失败 [{schema_name}]:\n" + "\n".join(f"  • {e}" for e in errors[:10])
            raise ValueError(error_msg)
        else:
            log_warning(f"Schema 校验失败 [{schema_name}]: {len(errors)} 个错误")
            for err in errors[:5]:
                log_warning(f"  • {err}")
            return False

    return True


# ============ 工具函数 ============
def list_schemas() -> list[str]:
    """列出所有可用的 schema"""
    if not SCHEMA_DIR.exists():
        return []

    schemas = []
    for f in SCHEMA_DIR.glob("*.json"):
        name = f.stem
        if name.endswith(".schema"):
            name = name[:-7]  # 移除 .schema 后缀
        schemas.append(name)

    return sorted(schemas)


def validate_file(json_path: str | Path, schema_name: str, strict: bool = False) -> bool:
    """
    校验 JSON 文件

    参数:
        json_path: JSON 文件路径
        schema_name: schema 名称
        strict: 严格模式

    返回:
        True=通过, False=失败

    示例:
        validate_file("runs/xxx/output.json", "stage1_output")
    """
    path = Path(json_path)
    if not path.exists():
        if strict:
            raise FileNotFoundError(f"文件不存在: {path}")
        log_warning(f"文件不存在: {path}")
        return False

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return validate_input(data, schema_name, strict=strict)


# ============ CLI 测试 ============
if __name__ == "__main__":
    import sys

    print("=== Schema 校验器 ===\n")

    # 列出可用 schema
    schemas = list_schemas()
    if schemas:
        print(f"可用 schemas: {', '.join(schemas)}\n")
    else:
        print(f"⚠️  schemas/ 目录不存在或为空\n")
        print(f"   请创建目录（PowerShell）: New-Item -ItemType Directory -Force -Path '{SCHEMA_DIR}'")
        sys.exit(1)

    # 测试示例
    print("使用示例:")
    print("  from validators import validate_output, validate_input")
    print('  validate_output(data, "stage1_output")')
    print('  validate_input(data, "stage1_output", strict=True)')
