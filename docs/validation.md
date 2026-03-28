# 校验策略

## 校验入口

- `validators.py`
- `schemas/*.schema.json`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`

## per-phase 校验

| 对象 | 校验入口 | 失败预期 |
|------|----------|----------|
| paper manifest | CLI + `paper-manifest.schema.json` | 输入 paper 清单不合法时终止 run |
| run manifest | `run_manifest.py` + `run-manifest.schema.json` | manifest 缺状态或来源时终止保存 |
| `phase0/sections.json` | `validators.validate_file` | 不允许进入 Phase1 |
| `phase0/chunks.json` | `validators.validate_file` | 不允许进入 Phase1 |
| `phase0/tables.json` | `validators.validate_file` | 不允许进入 Phase1 |
| `phase0/figures.json` | `validators.validate_file` | 不允许进入 Phase1 |
| `phase1/claims.json` | `validators.validate_file` | 不允许进入 Phase2 |
| `phase1/evidences.json` | `validators.validate_file` | 不允许进入 Phase2 |
| `phase1/entities.json` | `validators.validate_file` | 不允许进入 Phase2 |
| `phase2/*.json` | `validators.validate_file` | 不允许进入 Phase3 |
| `phase3/*.json` | `validators.validate_file` | 不允许进入 formal test 验收 |

## Phase2 / Phase3 hard gate 要点

### Phase2

1. `graph.json` 必须同时满足 paper / claim / evidence / drug 节点计数闭环。
2. `relations.json` 必须输出跨论文 `EQUIVALENT|SIMILAR` 关系及其 `relation` / `similarity` / `confidence`。
3. `confidence.json` 必须输出 claim 级最终置信度、传播收敛状态与 feedback checks。
4. `phase2` hard fail 后，`phase3` 绝对不得启动。

### Phase3

1. `clusters.json` representative 不得命中 metadata / 模板化拒绝词。
2. `matrix.json` 必须使用 `{stance, confidence}` 合同，不能回退成不透明频次数值列。
3. `controversy-report.json` 若降级，必须显式标记 `degraded` / `quality_flag`，不得静默降级。

## replay / execute / test 边界

1. execute 可以使用 replay 做高频回归。
2. execute 期间的 replay 结果不能写成 formal test 结论。
3. formal test 必须重新使用非 replay 真实数据。
4. 若 live provider / OCR 未配置，只能写明 degraded / safe-failure，不得伪造 live 结论。
5. 若 live provider / OCR 已配置，至少要直接用仓库内 `credentials/credentials.json`（或被环境变量覆盖后的 runtime 配置）做单篇 `phase0` 与单篇 `phase1`，并检查 manifest / logs 中出现脱敏 live route。
6. provider readiness 快检必须只输出脱敏 `provider` / `model` / `live_ready` / `sdk_family` 摘要，不输出 secret、完整私有 endpoint 或私有配置路径。
7. provider readiness 快检应同时输出 `request_mode` / `request_path` / `config_source`，以证明当前 live-ready 路由来自环境变量还是仓库内 credentials。
8. 一旦 `phase0` / `phase1` / `phase2` hard gate 失败，run manifest 必须记录 `invalid_run=true`、`blocked_after_phase`、`gate_failures[]`，且后续阶段命令必须阻断。
9. `phase1` 的 chunk 级 coverage 只统计 `priority>0` 正文 chunk；`Literature Selection` / `Publication Bias` / `Funnel Plot` / PRISMA 这类系统综述流程性章节应在 `phase0.sectioning` 阶段降为 `priority=0`，不再计入 live claim coverage。

## Phase0 签名漂移 / 反作弊审计

1. `P0-G05` 的通过语义仍保持原约束：`section` 类型 chunk 必须满足 `200 <= len(text) <= 2500`，且多 section 论文必须保有最小 chunk 数。
2. execute 期若历史 fail 与当前 pass 出现签名漂移，必须同时审计：
   - `section_chunk_count`
   - `priority_section_count`
   - `covered_priority_section_count`
   - `covered_priority_char_count`
   - `priority_char_coverage_ratio`
   - `short_chunk_count` / `long_chunk_count`
   - `uncovered_priority_headings`
3. 上述字段属于**诊断 / 反作弊证据**，用于证明 pass 不是靠 gate 放水、静默跳过 chunk 或减少 `priority>0` coverage 换来的。
4. `run-manifest` 现要求正式落盘 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats`；即便只跑 `phase0`，也必须写出真实 `phase0.duration_sec` 与当前 run 的串行 / 并发基线。
5. `phase0` 的 paper-level 并发必须由真实产物证明：`manifest.concurrency_stats.paper_max > 1`，且 `logs/*/index.json` 中至少存在多个 `phase0:paper_start` / `phase0:paper` 事件显示重叠活跃论文数。

### 最小审计命令（5-paper phase0）

```powershell
.venv\Scripts\python.exe - <<'PY'
import json
from pathlib import Path

run_id = '<latest-5paper-run-id>'
paper_id = '017e8499-ef4b-4594-a8b9-41f53cb4e00a'
base = Path('runs') / run_id
manifest = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
paper = next(item for item in manifest['papers'] if item['paper_id'] == paper_id)
metrics = paper['phases']['phase0']['gate']['metrics']
print(json.dumps({
    'run_id': run_id,
    'paper_id': paper_id,
    'gate_failures': paper['phases']['phase0']['gate']['failures'],
    'section_chunk_count': metrics['section_chunk_count'],
    'covered_priority_char_count': metrics['covered_priority_char_count'],
    'priority_char_coverage_ratio': metrics['priority_char_coverage_ratio'],
    'short_chunk_count': metrics['short_chunk_count'],
    'long_chunk_count': metrics['long_chunk_count'],
    'phase_stats': manifest['phase_stats'],
    'concurrency_stats': manifest['concurrency_stats'],
    'llm_stats': manifest['llm_stats'],
    'embedding_stats': manifest['embedding_stats'],
}, ensure_ascii=False, indent=2))
PY
```

若需要强制回退到串行基线，可使用：

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 1
```

## 真实命令回归基线

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG .venv\Scripts\python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

## live route 最小验证

1. 默认不设置 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG`，直接验证 runtime 是否从仓库内 `credentials/credentials.json` 读取 live 配置。
2. provider readiness 快检先确认每个 live tier 的 `sdk_family`、`request_mode`、`request_path`、`config_source` 是否符合当前 provider/base_url compatibility。
3. 若 `L3/gpt-5.4` 走 `/responses`，最小 live probe 必须验证：`input[]` 中包含 `developer/system` message、`text.format.type=json_object` 保留、SSE `data:` 事件可解析出 `response.completed.output_text`。
4. 单篇 `phase0` 后检查 `papers/<paper_id>/phase0/figures.json` 中 `route.mode`、`route.sdk_family`、`route.request_mode`、`route.successful_live_calls` 与 `summary.live_figure_count`。
5. 同一 run 的 `phase1` 后检查 `papers/<paper_id>/phase1/claims.json` 中 `route.mode`、`route.sdk_family`、`route.request_mode`、chunk 级 `route.successful_live_calls`，以及原始重试观测 `route.api_attempt_count` / `route.api_failed_count`（如存在）。
6. 检查 `manifest.json` 与 `logs/*` 出现 `provider_tier` / `sdk_family` / `degraded` / `artifact_path`，但没有 secret。

## invalid run 最小检查

1. `phase2` 运行前必须确认 `phase1` hard gates 已 PASS。
2. `phase3` 运行前必须确认 `phase2` hard gates 已 PASS。
3. `run-all` 若在任一 gate 处被阻断，必须非零退出，并把 manifest 写成：

```json
{
  "invalid_run": true,
  "blocked_after_phase": "phase1",
  "gate_failures": ["P1-G04", "P1-G09"]
}
```
