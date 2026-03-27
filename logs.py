"""
日志系统（索引 + 分片版）

功能:
- flow.log: 流程日志（步骤、耗时）
- index.txt: 函数索引（快速定位）
- data/: 按函数分片的数据日志

使用方式:
    from logs import setup_loggers, trace, log_step, log_data, log_warning, finalize_logs, get_flow_logger, get_log_id

    # 阶段1：初始化（自动生成 log_id）
    setup_loggers(run_dir='./runs/xxx')

    # 阶段2：复用阶段1的 log_id
    setup_loggers(run_dir='./runs/xxx', log_id='20260128_110952')

    # 函数装饰器
    @trace
    def my_function(x, y):
        ...

    # 手动标记
    log_step("阶段1: 加载数据")
    log_data("结果", {"count": 42})
    log_warning("数据覆盖率低")

    # 流程最后调用一次
    finalize_logs()
"""

import re
import time
import logging
import functools
from pathlib import Path
from datetime import datetime
from typing import Any
from collections import Counter


# ============ 全局状态 ============
_flow_logger = None
_data_logger = None
_log_id = None
_log_dir = None
_func_counter = 0
_func_index = []


# ============ 初始化 ============
def setup_loggers(run_dir: str = None, log_id: str = None):
    """
    初始化日志器

    目录结构:
        logs/{log_id}/
        ├── flow.log
        ├── index.txt          (finalize 时生成)
        └── data/
            ├── 01_func_a.log
            └── ...

    参数:
        run_dir: 运行目录（用于显示）
        log_id: 日志ID。不传则自动生成时间戳。
                传入相同 log_id 会复用已有日志器。

    返回:
        (flow_logger, data_logger)
    """
    global _flow_logger, _data_logger, _log_id, _log_dir, _func_counter, _func_index

    # 复用检查
    if log_id and log_id == _log_id and _flow_logger:
        _flow_logger.info("")
        _flow_logger.info(f"=== 日志复用 (log_id={log_id}) ===")
        if run_dir:
            _flow_logger.info(f"  run_dir: {run_dir}")
        return _flow_logger, _data_logger

    _log_id = log_id or datetime.now().strftime("%Y%m%d_%H%M%S")

    # 创建目录
    _log_dir = Path("./logs") / _log_id
    _log_dir.mkdir(parents=True, exist_ok=True)
    (_log_dir / "data").mkdir(exist_ok=True)

    flow_file = _log_dir / "flow.log"
    is_append = flow_file.exists()

    # 追加模式：恢复计数器
    if is_append:
        existing = list((_log_dir / "data").glob("*.log"))
        if existing:
            nums = []
            for f in existing:
                parts = f.stem.split("_")
                if parts[0].isdigit():
                    nums.append(int(parts[0]))
            _func_counter = max(nums) if nums else 0
        else:
            _func_counter = 0
    else:
        _func_counter = 0
        _func_index = []

    # ===== 流程日志 =====
    _flow_logger = logging.getLogger(f"flow_{_log_id}")
    _flow_logger.setLevel(logging.DEBUG)
    _flow_logger.handlers.clear()
    _flow_logger.propagate = False

    fh = logging.FileHandler(flow_file, encoding='utf-8', mode='a' if is_append else 'w')
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    _flow_logger.addHandler(fh)

    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    _flow_logger.addHandler(ch)

    # ===== 数据日志（兼容占位）=====
    _data_logger = logging.getLogger(f"data_{_log_id}")
    _data_logger.setLevel(logging.DEBUG)
    _data_logger.handlers.clear()
    _data_logger.propagate = False

    if is_append:
        _flow_logger.info("")
        _flow_logger.info(f"=== 日志追加 (log_id={_log_id}) ===")
    else:
        _flow_logger.info(f"=== 日志初始化 ===")
        _flow_logger.info(f"  目录: {_log_dir}")

    if run_dir:
        _flow_logger.info(f"  run_dir: {run_dir}")

    return _flow_logger, _data_logger


# ============ 获取器 ============
def get_log_id() -> str:
    """获取当前日志ID"""
    return _log_id


def get_log_dir() -> Path:
    """获取当前日志目录"""
    return _log_dir


def get_flow_logger():
    """获取流程日志器"""
    global _flow_logger
    if _flow_logger is None:
        setup_loggers()
    return _flow_logger


def get_data_logger():
    """获取数据日志器（兼容用）"""
    global _data_logger
    if _data_logger is None:
        setup_loggers()
    return _data_logger


# ============ 分片写入 ============
def _write_data_shard(func_name: str, lines: list, context: str = None) -> str:
    """写入函数分片日志"""
    global _func_counter, _log_dir

    if _log_dir is None:
        setup_loggers()

    _func_counter += 1

    if context:
        safe_ctx = re.sub(r'[^\w\-]', '_', str(context))[:30]
        filename = f"{_func_counter:02d}_{func_name}_{safe_ctx}.log"
    else:
        filename = f"{_func_counter:02d}_{func_name}.log"

    filepath = _log_dir / "data" / filename

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))

    return filename


def finalize_logs():
    """
    生成 index.txt
    在整个流程结束时调用一次（不要在中间阶段调用）
    """
    global _func_index, _log_dir, _flow_logger

    if not _log_dir or not _func_index:
        return

    index_file = _log_dir / "index.txt"

    lines = [
        "═══ 函数索引 ═══",
        "",
        f"{'序号':<6}{'函数名':<35}{'上下文':<15}{'状态':<6}{'耗时':<10}{'文件'}",
        "─" * 95,
    ]

    for item in _func_index:
        status = "✓" if item['success'] else "✗"
        if item.get('warning'):
            status = "⚠️"
        ctx = item.get('context') or ''
        lines.append(
            f"{item['num']:02d}    {item['func']:<35}{ctx:<15}{status:<6}{item['time']:<10}{item['file']}"
        )

    lines.append("─" * 95)
    lines.append(f"共 {len(_func_index)} 个函数")

    with open(index_file, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))

    _flow_logger.info("")
    _flow_logger.info("═══ 函数索引 ═══")
    for item in _func_index:
        status = "✓" if item['success'] else "✗"
        if item.get('warning'):
            status = "⚠️"
        ctx = f" [{item['context']}]" if item.get('context') else ""
        _flow_logger.info(f"  {item['num']:02d} {item['func']:<30}{ctx} {status} {item['time']}")
    _flow_logger.info(f"索引已保存: {index_file}")


# ============ 数据摘要 ============
def summarize(obj: Any, max_str: int = 120, max_list: int = 3,
              max_dict_keys: int = 5, depth: int = 0, max_depth: int = 3) -> str:
    """
    智能摘要任意对象
    - 自动截断长字符串
    - 自动采样大列表/字典
    - 自动脱敏 apikey、secret、token 等字段
    """
    if depth > max_depth:
        return f"<depth={depth}>"

    if obj is None:
        return "None"
    if isinstance(obj, bool):
        return str(obj)
    if isinstance(obj, (int, float)):
        return str(obj)

    if isinstance(obj, str):
        # 脱敏
        lower = obj.lower()
        if any(k in lower for k in ['sk-', 'api_key', 'apikey', 'secret', 'token', 'password']):
            if len(obj) > 10:
                return repr(obj[:10] + "***REDACTED***")
        if len(obj) <= max_str:
            return repr(obj)
        return repr(obj[:max_str]) + f"...({len(obj)} chars)"

    if isinstance(obj, Counter):
        total = sum(obj.values())
        unique = len(obj)
        top5 = obj.most_common(5)
        top_str = ", ".join([f"{k}:{v}" for k, v in top5])
        return f"Counter(unique={unique}, total={total}, top5=[{top_str}])"

    if isinstance(obj, dict):
        n = len(obj)
        if n == 0:
            return "{}"
        keys = list(obj.keys())[:max_dict_keys]
        parts = []
        for k in keys:
            k_lower = str(k).lower()
            if any(s in k_lower for s in ['apikey', 'api_key', 'secret', 'token', 'password']):
                parts.append(f"{k}: ***REDACTED***")
            else:
                v_summary = summarize(obj[k], max_str=60, max_list=2, max_dict_keys=3, depth=depth+1)
                parts.append(f"{k}: {v_summary}")
        result = ", ".join(parts)
        suffix = f", ...+{n - max_dict_keys} keys" if n > max_dict_keys else ""
        return f"dict({n} keys) {{{result}{suffix}}}"

    if isinstance(obj, (list, tuple)):
        n = len(obj)
        type_name = type(obj).__name__
        if n == 0:
            return f"{type_name}(0)"
        samples = [summarize(item, max_str=60, max_list=2, max_dict_keys=3, depth=depth+1)
                   for item in obj[:max_list]]
        sample_str = ", ".join(samples)
        suffix = f", ...+{n - max_list}" if n > max_list else ""
        return f"{type_name}({n}) [{sample_str}{suffix}]"

    if isinstance(obj, set):
        n = len(obj)
        samples = list(obj)[:max_list]
        sample_str = ", ".join([str(s) for s in samples])
        suffix = f", ...+{n - max_list}" if n > max_list else ""
        return f"set({n}) {{{sample_str}{suffix}}}"

    if isinstance(obj, Path):
        return f"Path({obj})"

    s = str(obj)
    if len(s) > max_str:
        return s[:max_str] + f"...({len(s)} chars)"
    return s


def summarize_args(args, kwargs, max_str=120):
    """摘要函数参数"""
    parts = []
    for i, arg in enumerate(args):
        parts.append(f"  arg[{i}]: {summarize(arg, max_str=max_str)}")
    for k, v in kwargs.items():
        parts.append(f"  {k}: {summarize(v, max_str=max_str)}")
    return "\n".join(parts)


def summarize_result(result, max_str=120):
    """摘要函数返回值"""
    if isinstance(result, tuple):
        parts = [f"  return[{i}]: {summarize(r, max_str=max_str)}" for i, r in enumerate(result)]
        return "\n".join(parts)
    return f"  return: {summarize(result, max_str=max_str)}"


# ============ 装饰器 ============
def trace(func):
    """
    数据流追踪装饰器

    功能:
    - 每次调用生成独立的分片日志文件
    - 自动记录输入参数和输出结果
    - 自动提取 kwargs 中的 key / types_filter 作为上下文
    - 自动记录到索引

    用法:
        @trace
        def my_function(x, y, key='zh'):
            ...
    """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        global _func_index

        flog = get_flow_logger()
        func_name = func.__name__

        # 提取上下文
        context = None
        if 'key' in kwargs:
            context = str(kwargs['key'])
        elif 'types_filter' in kwargs and kwargs['types_filter']:
            context = next(iter(kwargs['types_filter']))

        # 构建日志行
        lines = []
        ts = datetime.now().strftime("%H:%M:%S")

        lines.append(f"{'═' * 60}")
        lines.append(f"函数: {func_name}")
        if context:
            lines.append(f"上下文: {context}")
        lines.append(f"时间: {ts}")
        lines.append(f"{'═' * 60}")
        lines.append("")
        lines.append("【输入参数】")

        for line in summarize_args(args, kwargs).split("\n"):
            if line.strip():
                lines.append(line)
        lines.append("")

        flog.info(f"▶ {func_name} 开始")

        start = time.time()
        try:
            result = func(*args, **kwargs)
            elapsed = time.time() - start

            lines.append("【输出结果】")
            for line in summarize_result(result).split("\n"):
                if line.strip():
                    lines.append(line)
            lines.append("")
            lines.append(f"【耗时】{elapsed:.2f}s")
            lines.append(f"【状态】✓ 成功")

            filename = _write_data_shard(func_name, lines, context)

            _func_index.append({
                'num': _func_counter,
                'func': func_name,
                'context': context,
                'success': True,
                'time': f"{elapsed:.2f}s",
                'file': f"data/{filename}"
            })

            flog.info(f"  ✓ {func_name} ({elapsed:.2f}s)")

            return result

        except Exception as e:
            elapsed = time.time() - start

            lines.append("【错误】")
            lines.append(f"  {type(e).__name__}: {str(e)[:500]}")
            lines.append("")
            lines.append("【输入参数（异常现场）】")
            for line in summarize_args(args, kwargs).split("\n"):
                if line.strip():
                    lines.append(line)
            lines.append("")
            lines.append(f"【耗时】{elapsed:.2f}s")
            lines.append(f"【状态】✗ 失败")

            filename = _write_data_shard(func_name, lines, context)

            _func_index.append({
                'num': _func_counter,
                'func': func_name,
                'context': context,
                'success': False,
                'time': f"{elapsed:.2f}s",
                'file': f"data/{filename}"
            })

            flog.error(f"  ✗ {func_name} 失败 ({elapsed:.2f}s): {e}")

            raise

    return wrapper


# ============ 手动日志 ============
def log_step(step_name: str):
    """
    标记流程步骤

    用法:
        log_step("阶段1.1: 加载数据")
    """
    flog = get_flow_logger()
    flog.info("")
    flog.info("=" * 50)
    flog.info(f"  {step_name}")
    flog.info("=" * 50)


def log_data(label: str, data: Any):
    """
    记录数据到当前步骤

    用法:
        log_data("加载结果", {"count": 42, "posts": 6})
    """
    global _func_counter, _log_dir

    flog = get_flow_logger()
    summary = summarize(data, max_str=80)
    flog.info(f"  📎 {label}: {summary}")

    # 追加到最后一个分片文件
    if _log_dir and _func_counter > 0:
        data_dir = _log_dir / "data"
        files = sorted(data_dir.glob(f"{_func_counter:02d}_*.log"))
        if files:
            with open(files[0], 'a', encoding='utf-8') as f:
                f.write(f"\n📎 {label}: {summarize(data)}")


def log_warning(message: str):
    """
    记录警告（会在索引中标记 ⚠️）

    用法:
        log_warning("数据覆盖率低: 15%")
    """
    global _func_index

    flog = get_flow_logger()
    flog.warning(f"  ⚠️ {message}")

    # 标记最后一个函数有警告
    if _func_index:
        _func_index[-1]['warning'] = True
