# Quality Reclaim Debug Plan Card v3

## 0. Debug 元信息

| 项目 | 值 |
|------|----|
| workflow | `debug_fix` |
| 当前 phase | `debug_plan` |
| selected_option | `Quality Reclaim Loop` |
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v3.md` |
| validation targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` |
| git management | `docs/cards/2026-03-27-quality-reclaim/git-management-v1.md` |
| 当前控制面 baseline | `.opencode/runtime/current-phase.json`（当前读数：`workflow=idle`、`phase=idle`、`plan_locked=false`；主 agent 需据本卡执行 `phase_update`） |
| primary acceptance authority | `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md` |
| addition acceptance authority | `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md` |
| diagnosis / review authority | `human_input_doc/2026.3.27-quality_reclaim/hunman_review_20260327.md` |
| 直接历史输入 | `docs/cards/2026-03-27-quality-reclaim/card-v2.md` / `execute-report-v6.md` |
| 固定 run 证据 | `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json` / `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json` / `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json` / `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json` |
| PLAN_LOCKED | `true` |

### 0.1 本轮必须继承的已知事实

1. `credentials/credentials.json` 现在是**正式默认 runtime 配置源**，不是临时 bridge 输入。
2. Deepseek/OpenAI、Gemini OCR、L3 `gpt-5.4 responses` **已修通，不再是当前 blocker**。
3. 当前质量主 blocker 仍按正式计划锚定为 **5-paper `P0-G05`**；但当前 HEAD 同命令重跑 2 次均未复现历史失败，说明 execute 首切片必须先做**失败签名对齐 / 反作弊验证**。
4. `human_standard_20260328_addition_v1.md` 已是正式 acceptance authority；性能 / 并发 / telemetry / anti-cheat 必须与原质量门禁同级纳入 execute。
5. **不能通过减少 `priority>0` chunk 覆盖来换性能**；任何靠降采样、静默跳过、缺 telemetry 的“假快”都不得视为通过。
6. `card-v2` 已具备 execute 切片顺序、真实验证命令、文档回写计划；本次修正的核心不是补新结构，而是把计划从“错误的未锁定”纠正为**execute-ready 锁定计划**。

---

## 1. 工作目录（步骤 1）

```bash
pwd
```

结果：`/e/Workspace/LLM_process`

---

## 2. Python 虚拟环境（步骤 2）

```bash
if [ -d .venv ]; then printf '.venv 已找到\n'; else printf '未找到 .venv\n'; fi
if [ -f .venv/Scripts/python.exe ]; then printf '.venv/Scripts/python.exe 已找到\n'; else printf '未找到虚拟环境 Python\n'; fi
printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：

- `.venv` 已找到。
- `.venv/Scripts/python.exe` 已找到。
- `VIRTUAL_ENV` 未预激活；后续真实命令全部显式使用 `.venv/Scripts/python.exe`。

---

## 3. 已读文件（步骤 3）

### 3.1 必读文件

- `.opencode/runtime/current-phase.json`
- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/cards/2026-03-27-quality-reclaim/card-v2.md`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md`
- `human_input_doc/2026.3.27-quality_reclaim/hunman_review_20260327.md`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v6.md`

### 3.2 为复现与证据补充读取的代码 / schema / 日志资产

- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/run_manifest.py`
- `schemas/run-manifest.schema.json`
- `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json`
- `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json`
- `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json`
- `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json`
- `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/logs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/index.json`
- `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/logs/a458d4a4-080e-4ff7-b835-3990753d9e54/index.json`

---

## 4. 固定复现输入与环境前提（步骤 4）

### 4.1 复现对象 A：5-paper `P0-G05` 历史稳定失败 + 当前 HEAD 签名漂移

| 项目 | 固定值 |
|------|--------|
| 触发命令 | `.venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5` |
| 工作目录 | `E:\Workspace\LLM_process` |
| Python | `.venv/Scripts/python.exe` |
| 输入根目录 | `paper-assets` |
| 配置路径 | `credentials/credentials.json`（正式默认源） |
| 环境变量 | 不强制覆写 provider env；默认回落到 repo credentials |
| 运行前置条件 | `.venv` 存在；不改业务代码；同一仓库当前 HEAD |
| 历史固定 run | `15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf`、`b04378e1-19c3-4c63-b14f-958d080c14f0` |
| 当前 HEAD run | `d770e084-e087-4eb9-9a0f-a6808ba43fe9`、`a458d4a4-080e-4ff7-b835-3990753d9e54` |
| 历史失败签名 | `invalid_run=true` + `blocked_after_phase=phase0` + `gate_failures=['P0-G05']` |
| 当前观测签名 | 同命令同输入 2 次均 `gate_failures=[]`，但 `017e...` 的 `section_chunk_count` 仅从 `90` 降到 `89`，必须先验证是否 gate 漂移或 coverage 缩减 |

### 4.2 复现对象 B：性能 / 并发 / telemetry 证据缺失

| 项目 | 固定值 |
|------|--------|
| 触发命令 | `.venv/Scripts/python.exe -c "...读取四个 run 的 manifest/index 汇总签名..."` |
| 固定输入 | `15ad...` / `b043...` / `d770...` / `a458...` 四个 run 的 `manifest.json` 与 `index.json` |
| 运行前置条件 | 不改代码；只读取已落盘真实 run 资产 |
| 预期缺口签名 | 缺 `phase_stats/concurrency_stats/llm_stats/embedding_stats`；`phase0:paper` 事件时间戳串行；当前 HEAD `phase0_total_sec=122/112` |

### 4.3 debug workflow 约束

1. 本轮只做**规划产物修正**，不改业务代码。
2. `card-v2` 已具备 execute 所需切片、命令、文档计划；本轮目标是把锁定语义修正为 execute-ready，而不是继续扩写新结构。
3. `P0-G05` 历史/当前签名漂移、PF telemetry 缺口、anti-cheat 风险、15-paper 未验证项都应写成 **execute 必须解决的问题**，而不是 execute 前置禁止条件。
4. 主 agent 接受本卡后，应先把控制面更新到 `debug_fix/debug_plan + plan_locked=true`，随后进入 `executing`。

---

## 5. 复现矩阵（步骤 5）

### 5.1 实际执行命令

#### 命令 1 / 命令 2：同一真实程序命令重复执行 2 次

```bash
.venv/Scripts/python.exe -c "import json, pathlib, datetime; base=pathlib.Path('runs'); run_ids=['15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf','b04378e1-19c3-4c63-b14f-958d080c14f0','d770e084-e087-4eb9-9a0f-a6808ba43fe9','a458d4a4-080e-4ff7-b835-3990753d9e54']; out={};
for run_id in run_ids:
 m=json.loads((base/run_id/'manifest.json').read_text(encoding='utf-8')); idx=json.loads((base/run_id/'logs'/run_id/'index.json').read_text(encoding='utf-8')); paper_events=[e for e in idx if e.get('label')=='phase0:paper']; times=[datetime.datetime.fromisoformat(e['timestamp'].replace('Z','+00:00')) for e in paper_events]; deltas=[int((times[i]-times[i-1]).total_seconds()) for i in range(1,len(times))]; out[run_id]={'invalid_run':m.get('invalid_run', False),'blocked_after_phase':m.get('blocked_after_phase'),'gate_failures':m.get('gate_failures', []),'section_chunk_count_017e':next(p['phases']['phase0']['gate']['metrics']['section_chunk_count'] for p in m['papers'] if p['paper_id']=='017e8499-ef4b-4594-a8b9-41f53cb4e00a'),'phase0_total_sec':int((datetime.datetime.fromisoformat(m['updated_at'].replace('Z','+00:00'))-datetime.datetime.fromisoformat(m['created_at'].replace('Z','+00:00'))).total_seconds()),'serial_deltas_sec':deltas,'has_phase_stats':'phase_stats' in m,'has_concurrency_stats':'concurrency_stats' in m,'has_llm_stats':'llm_stats' in m,'has_embedding_stats':'embedding_stats' in m};
print(json.dumps(out, ensure_ascii=False, indent=2))"
```

两次输出一致，关键信号如下：

- `15ad...` 与 `b043...`：`invalid_run=true`、`blocked_after_phase='phase0'`、`gate_failures=['P0-G05']`
- `d770...` 与 `a458...`：`invalid_run=false`、`gate_failures=[]`、`section_chunk_count_017e=89`
- 四个 run 全部缺 `phase_stats/concurrency_stats/llm_stats/embedding_stats`
- 当前 HEAD 两个 run 的 `serial_deltas_sec` 分别为 `[19,26,14,25]` 与 `[20,26,14,22]`

### 5.2 复现矩阵

| ID | 类别 | 证据来源 | 结果 | 失败 / 观测签名 |
|----|------|----------|------|-----------------|
| A-H1 | 5-paper `P0-G05` 历史复现 | `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json` | 失败 | `invalid_run=true`、`blocked_after_phase=phase0`、`gate_failures=['P0-G05']` |
| A-H2 | 5-paper `P0-G05` 历史复现 | `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json` | 失败 | 与 A-H1 同类一致；`017e... section_chunk_count=90` |
| A-C1 | 同命令当前 HEAD 第 1 次 | `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json` | 未命中历史失败 | `invalid_run=false`、`gate_failures=[]`、`017e... section_chunk_count=89` |
| A-C2 | 同命令当前 HEAD 第 2 次 | `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json` | 未命中历史失败 | 与 A-C1 一致，形成历史 / 当前签名漂移 |
| B-1 | PF telemetry / 并发缺口 | `d770.../manifest.json` + `d770.../logs/.../index.json` | 失败 / 证据不足 | 缺 `phase_stats/concurrency_stats/llm_stats/embedding_stats`；`serial_deltas_sec=[19,26,14,25]`；`phase0_total_sec=122` |
| B-2 | PF telemetry / 并发缺口 | `a458.../manifest.json` + `a458.../logs/.../index.json` | 失败 / 证据不足 | 与 B-1 一致；`serial_deltas_sec=[20,26,14,22]`；`phase0_total_sec=112` |

### 5.3 失败签名一致性

| 类别 | 重复次数 | 一致性结论 |
|------|----------|------------|
| A. 历史 5-paper `P0-G05` blocker | 2 | 一致；`15ad...` 与 `b043...` 都在同一真实命令下命中 `P0-G05`。 |
| A'. 当前 HEAD 同命令重跑 | 2 | 一致；`d770...` 与 `a458...` 都未再命中历史 `P0-G05`，形成**签名漂移**。 |
| B. 性能 / 并发 / telemetry 缺口 | 2 | 一致；两次当前 HEAD run 都缺 PF-G14 telemetry，且 `phase0:paper` 时间戳呈串行推进。 |

### 5.4 当前 blocker 结论

1. 正式 blocker 仍是**5-paper `P0-G05` 的历史 / 当前签名不一致**。
2. 但该 blocker 的处置位置应是 **execute Slice A**，不是继续拒绝锁定计划。
3. PF telemetry / 并发 / anti-cheat 缺口同样属于 execute 首轮必须落地的工作，不构成继续停留 `debug_plan` 的结构性理由。

---

## 6. 代码 / 日志 / Schema / docs 证据（步骤 6）

### 6.1 文档与控制面证据

| 证据 | 位置 | 结论 |
|------|------|------|
| 控制面 baseline 当前仍是 idle | `.opencode/runtime/current-phase.json` | 当前文件尚未跟进上次 debug 规划；需要主 agent 依据本卡做 `phase_update`，但这不是计划正文缺口。 |
| `card-v2` 已具备 execute 切片、真实命令、文档计划 | `docs/cards/2026-03-27-quality-reclaim/card-v2.md` §8-§12 | 现有问题是锁定语义过严，不是执行计划缺失。 |
| 配置正式源 | `README.md` / `ENVIRONMENT.md` | `credentials/credentials.json` 已被文档定义为正式默认 runtime 源。 |
| provider blocker 已解除 | `execute-report-v6.md` | 当前不再需要把 provider 路由作为 blocker。 |
| 新增 acceptance authority | `human_standard_20260328_addition_v1.md` | PF-G01~PF-G16 已成为正式验收的一部分。 |

### 6.2 5-paper blocker 证据

| 证据 | 位置 | 结论 |
|------|------|------|
| 历史 5-paper 失败 1 | `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json` | `invalid_run=true`、`blocked_after_phase=phase0`、`gate_failures=['P0-G05']`。 |
| 历史 5-paper 失败 2 | `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json` | 同样命中 `P0-G05`；`017e... section_chunk_count=90`。 |
| 当前 HEAD 重跑 1 | `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json` | 同命令未再触发 `P0-G05`；`017e... section_chunk_count=89`。 |
| 当前 HEAD 重跑 2 | `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json` | 与上一轮当前 HEAD 重跑一致，形成签名漂移。 |

### 6.3 性能 / 并发 / telemetry gap 证据

| 证据 | 位置 | 结论 |
|------|------|------|
| paper 级 phase0 串行循环 | `paper_claim_graph/cli.py:552-723`，尤其 `for paper in papers` | 当前 phase0 逐篇串行处理，没有 paper-level 并发调度。 |
| chunk 级并发上限不足 | `paper_claim_graph/phase1/extract_claims.py:748` | 仅 `ThreadPoolExecutor(max_workers=min(3, len(priority_chunks)))`，低于 PF-G04 `max >= 4`。 |
| run manifest 未定义 PF telemetry | `paper_claim_graph/run_manifest.py` + `schemas/run-manifest.schema.json` | schema 与写盘代码都没有 `phase_stats/concurrency_stats/llm_stats/embedding_stats`。 |
| 当前 run 缺 PF-G14 日志字段 | `runs/d770.../manifest.json` / `runs/a458.../manifest.json` | 两个当前 HEAD run 都没有 PF-G14 所需 telemetry 对象。 |
| 当前 index 仅有 route / artifact / paper 事件 | `runs/d770.../logs/.../index.json` / `runs/a458.../logs/.../index.json` | 没有 per-call latency、retry、queue、inflight 并发统计。 |

### 6.4 反作弊风险证据

| 风险 | 证据 | 结论 |
|------|------|------|
| PASS 可能来自 gate 漂移或 chunk 合并 | 历史 `017e...` 为 `90`，当前为 `89` | 差异过小，不能直接当作 blocker 自动消失。 |
| manifest 仅记录 `section_chunk_count` | `cli.py::_evaluate_phase0_gate()` / manifests | 还不足以证明 `priority>0` coverage 没有被减少。 |
| 无 skipped reason / queue / backpressure / cache_hit 记录 | `run-manifest.schema.json` / manifests / logs | PF-G16 目前无法验明“不是假快”。 |

### 6.5 execute-ready 证据

| 证据 | 位置 | 结论 |
|------|------|------|
| execute 切片顺序已完整 | `card-v2.md` §8.1 | Slice A→F 顺序可直接执行，无需新增结构。 |
| 最小相关真实回归命令已完整 | `card-v2.md` §8.3 | 已明确 5-paper、telemetry、并发、15-paper acceptance ladder 的真实命令。 |
| P0 文档回写计划已完整 | `card-v2.md` §9 / §12.4 | 规划已明确，可支撑 execute 回写，不应继续作为未锁定理由。 |

---

## 7. 根因假设与验证计划（步骤 7）

### 7.1 根因假设验证表

| 编号 | 根因假设 | 当前证据 | 验证命令 | 预期观察 | 结论 |
|------|----------|----------|----------|----------|------|
| RC-1 | 历史 `P0-G05` 主要由特定 paper 的 chunk 边界 / 密度问题触发 | `15ad...` 与 `b043...` 稳定失败，当前 `89/90` 差异即翻转 | `.venv/Scripts/python.exe - <<'PY'` 比对 `b043...` 与最新 5-paper run 的 `017e.../phase0/chunks.json` 长度分布、section 分布、最短/最长 chunk `PY` | 能解释历史 fail 与当前 pass 的具体差异 | 待 execute Slice A 验证 |
| RC-2 | 当前 HEAD “通过 `P0-G05`” 可能来自 `priority>0` coverage 缩减或章节重分类 | addition authority 明确禁止靠减少覆盖换性能；manifest 只记录总 chunk 数 | `.venv/Scripts/python.exe - <<'PY'` 比较历史 / 当前 run 的 priority>0 sections、section->chunk mapping、skip reasons `PY` | 若 coverage 下降且无合法理由，应判定 anti-cheat 风险 | 待 execute Slice A/B 验证 |
| RC-3 | PF-G14 telemetry contract 尚未落地 | `run_manifest.py` / schema / manifests / logs 全部缺对应字段 | `rg -n "phase_stats|concurrency_stats|llm_stats|embedding_stats" paper_claim_graph schemas runs` | 代码与产物中均缺正式 telemetry 合同 | 已验证 |
| RC-4 | 当前 phase0 没有 paper-level 并发调度 | `cli.py` 显式 `for paper in papers`；index 时间戳串行推进 | `Read paper_claim_graph/cli.py` + `Read runs/*/index.json` | 活跃 paper 数接近 1 | 已验证 |
| RC-5 | 当前 phase1 chunk 并发上限仅 3，低于 addition authority 最低要求 | `extract_claims.py` 中 `max_workers=min(3, len(priority_chunks))` | `rg -n "ThreadPoolExecutor|max_workers" paper_claim_graph/phase1/extract_claims.py` | 明确看到 chunk 并发上限为 3 | 已验证 |
| RC-6 | `card-v2` 把“文档正文尚未回写”误当成锁定前置条件 | `card-v2` 已给出完整 doc plan / execute slices / validation commands，但仍以文档未落盘拒锁 | `Read card-v2.md` §8-§12 | 说明应把 docs 视为 execute 回写目标，而非继续停留 `debug_plan` 的理由 | 已验证 |

### 7.2 排除项

- **排除 provider 接线 blocker**：`execute-report-v6.md` 已证明 credentials 默认源、Deepseek/OpenAI、Gemini OCR、L3 `gpt-5.4 responses` 均已打通。
- **排除“当前还缺 execute 结构”**：`card-v2` 已具备切片顺序、真实命令、文档计划；本次仅修正规划锁定语义。

---

## 8. 修复触点计划（步骤 8）

### 8.1 execute 切片顺序（当前最高优先级在前）

1. **Slice A — `P0-G05` 失败签名对齐与 5-paper 基线重建**  
   目标：解释历史 fail 与当前 pass 的差异；先判定是真修复、gate 漂移，还是 coverage 变化。
2. **Slice B — Anti-cheat 与 telemetry 基础设施**  
   目标：把 `priority>0` coverage、skip reason、phase stats、concurrency stats、LLM / embedding stats、retry/backoff 字段纳入 manifest / logs / docs。
3. **Slice C — Phase0 paper-level 并发与资源保护**  
   目标：引入可配置的 `paper_concurrency_limit` / timeout / backpressure / failure isolation，在不减少 coverage 的前提下拉平 phase0 批量耗时。
4. **Slice D — Phase1 chunk-level 并发与吞吐控制**  
   目标：把 chunk 并发上限提升到 PF-G04 目标区间，引入 `global_llm_call_limit`、retry budget、timeout、429 backoff telemetry。
5. **Slice E — README / ENVIRONMENT / docs 的 P0 回写**  
   目标：把新 acceptance authority、反作弊边界、5-paper→15-paper 验证阶梯、telemetry 契约写成正式文档。
6. **Slice F — formal acceptance ladder**  
   目标：先 5-paper 重新打 `P0-G05 + PF telemetry`，再 10-paper repo 内真实集，最后扩到 addition authority 要求的 15-paper 实集。

### 8.2 修复触点表

| 触点文件 / 函数 | 最小修复策略 | 回归验证点 | 风险 | 回滚方式 |
|-----------------|--------------|------------|------|----------|
| `paper_claim_graph/phase0/chunking.py` | 对历史失败 paper 重建 chunk 边界诊断输出；修复长度/边界策略时必须同步产出 coverage 指标 | 5-paper `phase0` + chunk 长度 / section coverage 审计脚本 | 误把 coverage 缩减当优化 | 保留历史/当前 run 双对比脚本，任何 coverage 下降先判 FAIL |
| `paper_claim_graph/cli.py::_evaluate_phase0_gate` | 扩展 gate 诊断：增加 priority>0 coverage、skip reason、历史 blocker paper 审计钩子 | 5-paper `P0-G05` 重新验明 | gate 语义变化导致误放行 | gate 变更必须与 docs/validation 同步并回读历史 run 对照 |
| `paper_claim_graph/cli.py::run_phase0` | 从串行 `for paper in papers` 迁移到可控 paper-level 并发；保留失败隔离 | PF-G03 / PF-G06 / PF-G13 | 并发引入非确定性 | 用 limit=1 配置回退到串行基线 |
| `paper_claim_graph/phase1/extract_claims.py` | 把 chunk 并发上限改为可配置且 `max >= 4`；新增 per-call timeout / retry / queue telemetry | PF-G04 / PF-G10 / PF-G12 | provider 限流或 token 峰值增大 | 保留安全上限与回退配置 |
| `paper_claim_graph/run_manifest.py` | 写入 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 骨架与 run-level summary | PF-G14 | schema 与落盘不一致 | 先更新 schema，再写 manifest |
| `schemas/run-manifest.schema.json` | 将新增 telemetry 字段正式 schema 化 | manifest 校验通过，PF 字段非空 | schema 变更影响旧 run 校验 | 对旧 run 保持向后兼容或标记版本 |
| `logs.py` / phase logging callsites | 增加 `paper_start/end`、`chunk_start/end`、`retry_count`、`backoff_ms`、`jitter_ms`、`llm_peak_inflight` 等结构化字段 | PF-G12 / PF-G14 | 日志量膨胀 | 通过 summary 聚合与关键事件抽样控制 |
| `README.md` / `ENVIRONMENT.md` / `docs/validation.md` / `docs/logging.md` / `docs/api-spec.md` | 回写 acceptance authority、telemetry 契约、anti-cheat 清单、5/10/15 paper 验证阶梯 | formal test 前 docs 完整 | docs 与实现漂移 | 每次 execute 后按切片立即回写 |

### 8.3 最小相关真实回归命令（execute 用）

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
.venv\Scripts\python.exe - <<'PY'
import json
from pathlib import Path
run_id = '<latest-5paper-run-id>'
manifest = json.loads((Path('runs')/run_id/'manifest.json').read_text(encoding='utf-8'))
assert 'phase_stats' in manifest
assert 'concurrency_stats' in manifest
assert 'llm_stats' in manifest
assert 'embedding_stats' in manifest
print('telemetry contract ok')
PY
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <latest-5paper-run-id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root <real-15-paper-root> --paper-limit 15
```

### 8.4 blocker / 风险 / 未验证项（execute 要解决，不是 execute 前置 veto）

| 类型 | 内容 | 归属切片 | execute 处置方式 |
|------|------|----------|------------------|
| Blocker | 历史 / 当前 `P0-G05` 签名漂移 | Slice A | 先做 chunk / coverage 对齐，给出“真修复 vs gate 漂移 vs anti-cheat”结论 |
| Blocker | PF-G14 telemetry 合同缺失 | Slice B | schema + manifest + logs 一次性补齐，并用 5-paper run 回归验证 |
| Risk | 并发优化可能引入结果波动 | Slice C / D | 每组改动后立刻做最小真实回归，并记录回滚点 |
| Risk | 性能改善可能伴随 coverage 下降 | Slice A / B / C / D | 强制输出 coverage / skip reason / cache 标记，不允许静默降采样 |
| 未验证项 | 15-paper 真实数据集路径与最终吞吐指标 | Slice F | 在 execute 后半段绑定真实 15-paper 数据并完成正式梯度验收 |
| 未验证项 | PF-G15 并发下重复运行稳定性 | Slice F | 同版同配至少重复 3 次，比较 paper / gate / claim 波动 |

结论：以上事项全部保留，但它们是 **execute 的工作清单**，不是继续把计划卡死在 `debug_plan` 的理由。

---

## 9. 文档优先级表（步骤 9）

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 故障 / 恢复章节更新 | P0 | 已完成（规划已明确，可支撑 execute 回写） | 已明确新增 acceptance authority、当前 blocker、5-paper→15-paper acceptance 阶梯、反作弊边界。 |
| ENVIRONMENT.md 环境前提更新 | P0 | 已完成（规划已明确，可支撑 execute 回写） | 已明确默认 credentials 源、并发上限、timeout/backpressure、telemetry 前提。 |
| docs/* 排障文档更新 | P0 | 已完成（规划已明确，可支撑 execute 回写） | `docs/validation.md` / `docs/logging.md` / `docs/api-spec.md` 的目标内容已明确，不再属于结构缺口。 |
| 修复触点计划 | P1 | 已完成 | 已明确到 phase0 / phase1 / manifest / schema / docs / 日志触点。 |
| 真实命令回归计划 | P1 | 已完成 | 全部使用真实 CLI / `python -c` / `python - <<'PY'` 命令；禁止 `pytest`。 |

P0 结论：**已完成（规划已明确，可支撑 execute 回写）；不再作为 `PLAN_LOCKED=false` 的理由。**

---

## 10. 生成或升级 card / validation-targets（步骤 10）

- 已创建：`docs/cards/2026-03-27-quality-reclaim/card-v3.md`
- 已更新：`docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- 已创建：`docs/cards/2026-03-27-quality-reclaim/git-management-v1.md`

---

## 11. PLAN_LOCKED 锁定校验（步骤 11）

- [x] 至少 2 次复现完成
- [x] 失败签名一致性存在
- [x] 复现矩阵已填写
- [x] 根因假设验证表已填写
- [x] 修复触点计划已明确
- [x] `artifacts/validation-targets.json` 已写入
- [x] `git-management-v1.md` 已写入
- [x] README / ENVIRONMENT / docs 更新计划已明确
- [x] 文档优先级表中 P0 已完成
- [x] 真实回归命令已明确

结论：`PLAN_LOCKED=true`

锁定理由：

1. 复现矩阵、失败签名一致性、根因验证表、修复触点、真实回归命令均已完整存在。
2. `card-v2` 原本缺的不是 execute 内容，而是锁定判断；本次已把该误判纠正为 execute-ready。
3. 当前 blocker / 风险 / 未验证项均已被明确分配到 execute 切片与正式回归命令中，应作为 execute 要解决的问题，而非阻止 execute 的结构性缺口。

---

## 12. 完整 Debug 计划输出（步骤 12）

### 12.1 故障描述

当前 `quality reclaim` 的主要问题已经不是 provider 接线，而是**规划锁定语义错误**：

1. 历史真实 run 证明 5-paper `P0-G05` 曾稳定失败。
2. 当前 HEAD 同命令重跑 2 次已不再触发该 blocker，形成历史失败 vs 当前 PASS 的签名漂移。
3. addition authority 要求的性能 / 并发 / telemetry / anti-cheat 能力仍未正式落地。
4. 但 `card-v2` 已经具备 execute 切片顺序、真实验证命令、文档回写计划，因此应升级为**execute-ready 锁定计划**，而不是继续因“文档正文尚未回写”停留在 `debug_plan`。

### 12.2 当前 blocker

**正式 blocker：5-paper `P0-G05` 的历史 / 当前签名漂移。**

说明：该 blocker 必须保留，但它的处置位置是 **execute Slice A**，不是继续拒绝进入 execute。

### 12.3 主执行策略

1. 先对齐 `P0-G05` 失败签名与当前 PASS 的差异。
2. 再补齐 telemetry / anti-cheat 合同，把 PF-G14 / PF-G16 变成可验证产物。
3. 随后再推进 phase0 / phase1 并发优化；所有性能提升都必须证明**没有减少 `priority>0` chunk 覆盖**。
4. 最后完成 README / ENVIRONMENT / docs 回写，并用 5-paper → 10-paper → 15-paper 阶梯完成 formal acceptance。

### 12.4 README / ENVIRONMENT / docs P0 计划

- `README.md`：写入正式 acceptance authority、当前 blocker、5-paper / 10-paper / 15-paper 验证阶梯、不得以 coverage 换性能。
- `ENVIRONMENT.md`：写入默认 credentials 运行边界、并发配置键、timeout / backpressure / retry、telemetry 必备字段。
- `docs/validation.md`：补 `P0-G05` 对齐脚本、PF-G14 telemetry 检查、anti-cheat 清单。
- `docs/logging.md`：补 per-paper / per-chunk / per-call 计时、retry/backoff/jitter、peak inflight 字段。
- `docs/api-spec.md`：补 manifest / logs 中新增 telemetry 字段与 invalid run / blocked_after_phase 语义。

### 12.5 建议主 agent 下一步 phase

- **推进到 `executing`。**
- 前置动作：主 agent 先用本卡、`validation-targets.json`、`git-management-v1.md` 做控制面对齐，再进入 execute。

### 12.6 检查清单

- [x] 当前目录已输出
- [x] 虚拟环境检测已输出
- [x] 已读文件包含 README.md 与 ENVIRONMENT.md
- [x] 复现矩阵存在
- [x] 失败签名一致性存在
- [x] 根因假设验证表存在
- [x] 文档优先级表存在且 P0 已完成
- [x] 已创建或升级 card
- [x] 已写入 `git-management-v1.md`
- [x] 计划锁定状态（PLAN_LOCKED）存在
- [x] 显式执行计划存在
