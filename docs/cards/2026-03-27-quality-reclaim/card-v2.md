# Quality Reclaim Debug Plan Card v2

## 0. Debug 元信息

| 项目 | 值 |
|------|----|
| workflow | `debug_fix` |
| 当前 phase | `debug_plan` |
| selected_option | `Quality Reclaim Loop` |
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v2.md` |
| validation targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` |
| 当前控制面 | `.opencode/runtime/current-phase.json`（`plan_locked=false`） |
| primary acceptance authority | `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md` |
| addition acceptance authority | `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md` |
| diagnosis / review authority | `human_input_doc/2026.3.27-quality_reclaim/hunman_review_20260327.md` |
| 直接历史输入 | `docs/cards/2026-03-27-quality-reclaim/card-v1.md` / `execute-report-v5.md` / `execute-report-v6.md` |
| 固定 run 证据 | `runs/51bf1197-8180-49ec-a429-67f5a15ce5cc/manifest.json` / `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json` / `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json` |
| 本轮新增复现 run | `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json` / `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json` |
| PLAN_LOCKED | `false` |

### 0.1 本轮必须继承的已知事实

1. `credentials/credentials.json` 现在是**正式默认 runtime 配置源**，不是临时 bridge 输入。
2. Deepseek/OpenAI、Gemini OCR、L3 `gpt-5.4 responses` **已修通，不再是当前 blocker**。
3. 当前质量主 blocker 仍按正式计划锚定为 **5-paper `P0-G05`**；但本轮当前 HEAD 重跑未再命中历史失败签名，说明需要先完成**失败签名对齐 / 反作弊验证**，不能把“看起来 PASS”直接当 closure。
4. `human_standard_20260328_addition_v1.md` 现为**正式新增 acceptance authority**；性能 / 并发 / telemetry / 反作弊要求必须与原质量门禁同级纳入计划。
5. **不能通过减少 `priority>0` chunk 覆盖来换性能**；任何靠降采样、静默跳过、缺 telemetry 的“假快”都不得视为通过。

---

## 1. 工作目录（步骤 1）

```powershell
Get-Location
```

结果：`E:\Workspace\LLM_process`

---

## 2. Python 虚拟环境（步骤 2）

```powershell
if (Test-Path .venv) { '.venv 已找到' } else { '未找到 .venv' }
if (Test-Path .venv\Scripts\python.exe) { '.venv\Scripts\python.exe 已找到' } else { '未找到虚拟环境 Python' }
Write-Output "VIRTUAL_ENV=$env:VIRTUAL_ENV"
```

结果：

- `.venv` 已找到。
- `.venv\Scripts\python.exe` 已找到。
- `VIRTUAL_ENV` 未预激活；后续真实命令全部显式使用 `.venv\Scripts\python.exe`。

---

## 3. 已读文件（步骤 3）

### 3.1 必读文件

- `.opencode/runtime/current-phase.json`
- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md`
- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260328_addition_v1.md`
- `human_input_doc/2026.3.27-quality_reclaim/hunman_review_20260327.md`
- `docs/cards/2026-03-27-quality-reclaim/card-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v5.md`
- `docs/cards/2026-03-27-quality-reclaim/execute-report-v6.md`
- `runs/51bf1197-8180-49ec-a429-67f5a15ce5cc/manifest.json`
- `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json`
- `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json`

### 3.2 为复现与证据补充读取的代码 / schema / 日志资产

- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/run_manifest.py`
- `schemas/run-manifest.schema.json`
- `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json`
- `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json`
- `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/logs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/index.json`

---

## 4. 固定复现输入与环境前提（步骤 4）

### 4.1 复现对象 A：5-paper `P0-G05` 历史稳定失败 + 当前 HEAD 签名漂移

| 项目 | 固定值 |
|------|--------|
| 触发命令 | `.venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5` |
| 工作目录 | `E:\Workspace\LLM_process` |
| Python | `.venv\Scripts\python.exe` |
| 输入根目录 | `paper-assets` |
| 配置路径 | `credentials/credentials.json`（正式默认源） |
| 环境变量 | 不强制覆写 provider env；默认回落到 repo credentials |
| 运行前置条件 | `.venv` 存在；OCR live route ready；不改业务代码；同一仓库当前 HEAD |
| 历史固定 run | `15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf`、`b04378e1-19c3-4c63-b14f-958d080c14f0` |
| 本轮当前 HEAD run | `d770e084-e087-4eb9-9a0f-a6808ba43fe9`、`a458d4a4-080e-4ff7-b835-3990753d9e54` |
| 历史预期失败签名 | `invalid_run=true` + `blocked_after_phase=phase0` + `gate_failures=['P0-G05']` |
| 当前 HEAD 观测签名 | 同命令同输入 2 次均 `gate_failures=[]`，但历史 blocker 未被正式解释消除，需先完成失败签名对齐与反作弊核验 |

### 4.2 复现对象 B：性能 / 并发 / telemetry 证据不足或未达标

| 项目 | 固定值 |
|------|--------|
| 触发命令 | 与对象 A 相同：`.venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5` |
| 固定分析命令 | `.venv/Scripts/python.exe -c "...读取 manifest/index 汇总 phase0_total_sec、serial_deltas_sec、telemetry 字段缺失..."` |
| 配置路径 | `credentials/credentials.json`（正式默认源） |
| 运行前置条件 | 不改代码；读取本轮新 run 与历史 run manifest / index |
| 预期失败 / 缺口签名 | `manifest` 缺 `phase_stats/concurrency_stats/llm_stats/embedding_stats`；`phase0:paper` 时间戳串行；`phase1` chunk 并发上限代码只有 `max_workers=3`；未见 paper-level 并发上限 / backpressure / retry telemetry |

### 4.3 debug workflow 约束

1. 当前 phase 已回退到 `debug_plan`，控制面显示 `plan_locked=false`。
2. 本轮只做**规划**，不改业务代码。
3. 在 `P0-G05` 历史 / 当前签名未对齐、PF telemetry / 并发 acceptance 未建证前，**不得推进 execute**。

---

## 5. 复现矩阵（步骤 5）

### 5.1 实际执行命令

#### 命令 1 / 命令 2：同一真实程序命令重复执行 2 次

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
```

本轮实际输出 run_id：

- 第 1 次：`d770e084-e087-4eb9-9a0f-a6808ba43fe9`
- 第 2 次：`a458d4a4-080e-4ff7-b835-3990753d9e54`

#### 命令 3：历史 / 当前 run 对比与 telemetry 缺口汇总

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -c "import json, datetime; from pathlib import Path; runs=['15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf','b04378e1-19c3-4c63-b14f-958d080c14f0','d770e084-e087-4eb9-9a0f-a6808ba43fe9','a458d4a4-080e-4ff7-b835-3990753d9e54']; ..."
```

### 5.2 复现矩阵

| ID | 类别 | 证据来源 | 结果 | 失败 / 观测签名 |
|----|------|----------|------|-----------------|
| A-H1 | 5-paper `P0-G05` 历史复现 | `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json` | 失败 | `invalid_run=true`、`blocked_after_phase=phase0`、`gate_failures=['P0-G05']` |
| A-H2 | 5-paper `P0-G05` 历史复现 | `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json` | 失败 | 与 A-H1 同类一致；且在 `execute-report-v6.md` 被标记为当时最新 blocker |
| A-C1 | 同命令当前 HEAD 第 1 次 | `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json` | 未命中历史失败 | `invalid_run=false`、`gate_failures=[]`，但 `017e...` 的 `section_chunk_count=89` 与历史 `90` 高度接近，说明需要先验证是否通过 gate 漂移或 coverage 变化“假过关” |
| A-C2 | 同命令当前 HEAD 第 2 次 | `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json` | 未命中历史失败 | 与 A-C1 一致；同命令、同输入、同环境 2 次都未再现历史 `P0-G05`，形成**签名漂移** |
| B-1 | PF telemetry / 并发缺口 | `d770.../manifest.json` + `d770.../logs/.../index.json` | 失败 / 证据不足 | 缺 `phase_stats/concurrency_stats/llm_stats/embedding_stats`；`serial_deltas_sec=[38,19,26,14,25]`；`phase0_total_sec=122` |
| B-2 | PF telemetry / 并发缺口 | `a458.../manifest.json` + 对应 index | 失败 / 证据不足 | 与 B-1 一致；缺 telemetry，`serial_deltas_sec=[30,20,26,14,22]`，`phase0_total_sec=112` |

### 5.3 失败签名一致性

| 类别 | 重复次数 | 一致性结论 |
|------|----------|------------|
| A. 历史 5-paper `P0-G05` blocker | 2 | 一致；`15ad...` 与 `b043...` 都在同一真实命令下命中 `P0-G05`，可作为当前计划的 blocker 基线。 |
| A'. 当前 HEAD 同命令重跑 | 2 | 一致；`d770...` 与 `a458...` 都未再命中历史 `P0-G05`，说明当前不是“稳定失败”，而是**历史 blocker 与当前 HEAD 签名漂移**。这不是 closure 证据，而是需要 execute 优先解决的 debug 问题。 |
| B. 性能 / 并发 / telemetry 缺口 | 2 | 一致；两次当前 HEAD run 都缺 PF-G14 所需 telemetry，且 phase0 paper 事件表现为串行处理，无法证明 PF-G03 / PF-G05 / PF-G14 / PF-G16 已满足。 |

### 5.4 当前 blocker 结论

1. 计划仍以**5-paper `P0-G05`** 作为正式质量 blocker，因为它是 `execute-report-v6.md` 锚定的最新质量阻断点，且两份真实历史 manifest 一致命中。
2. 但当前 HEAD 相同命令已出现**签名漂移**，因此 execute 第一优先级不再是“盲修 provider”，而是：
   - 解释历史 `P0-G05` 为什么消失；
   - 证明当前 PASS 不是 gate 漂移或 coverage 缩减；
   - 补齐 PF telemetry / 并发证据，防止把“假快”误判为通过。

---

## 6. 代码 / 日志 / Schema / docs 证据（步骤 6）

### 6.1 文档与控制面证据

| 证据 | 位置 | 结论 |
|------|------|------|
| 控制面已回退 | `.opencode/runtime/current-phase.json` | 当前 `workflow=debug_fix`、`phase=debug_plan`、`plan_locked=false`；说明旧 card 已不能继续作为 execute 准入依据。 |
| card-v1 已过时 | `docs/cards/2026-03-27-quality-reclaim/card-v1.md` | 仍写 `PLAN_LOCKED=true`，与当前控制面冲突，必须升级正式产物。 |
| 配置正式源 | `README.md` / `ENVIRONMENT.md` | `credentials/credentials.json` 已被文档定义为正式默认 runtime 源。 |
| provider blocker 已解除 | `execute-report-v5.md` / `execute-report-v6.md` / `runs/51bf1197-8180-49ec-a429-67f5a15ce5cc/manifest.json` | Deepseek/OpenAI、Gemini OCR、L3 `gpt-5.4 responses` 已修通，不再是当前 blocker。 |
| 新增 acceptance authority | `human_standard_20260328_addition_v1.md` | PF-G01~PF-G16 已成为正式验收的一部分，不能只看 P0~P3 质量门禁。 |

### 6.2 5-paper blocker 证据

| 证据 | 位置 | 结论 |
|------|------|------|
| 历史 5-paper 失败 1 | `runs/15ad4bdb-d828-48f3-8c94-48ab4fbaf4bf/manifest.json` | `invalid_run=true`、`blocked_after_phase=phase0`、`gate_failures=['P0-G05']`。 |
| 历史 5-paper 失败 2 | `runs/b04378e1-19c3-4c63-b14f-958d080c14f0/manifest.json` | 同样 `P0-G05`；且为 `execute-report-v6` 明确认定的 blocker。 |
| 当前 HEAD 重跑 1 | `runs/d770e084-e087-4eb9-9a0f-a6808ba43fe9/manifest.json` | 同命令未再触发 `P0-G05`。 |
| 当前 HEAD 重跑 2 | `runs/a458d4a4-080e-4ff7-b835-3990753d9e54/manifest.json` | 与上一轮当前 HEAD 重跑一致，形成签名漂移。 |

### 6.3 性能 / 并发 / telemetry gap 证据

| 证据 | 位置 | 结论 |
|------|------|------|
| paper 级 phase0 串行循环 | `paper_claim_graph/cli.py:552-723`，尤其 `for paper in papers` | 当前 phase0 逐篇串行处理，没有 paper-level 并发调度。 |
| chunk 级并发上限不足 | `paper_claim_graph/phase1/extract_claims.py:748` | 仅 `ThreadPoolExecutor(max_workers=min(3, len(priority_chunks)))`，低于 PF-G04 要求的 `max >= 4`。 |
| run manifest 未定义 PF telemetry | `paper_claim_graph/run_manifest.py` + `schemas/run-manifest.schema.json` | schema 与写盘代码都没有 `phase_stats/concurrency_stats/llm_stats/embedding_stats`。 |
| 当前 run 缺 PF-G14 日志字段 | `runs/d770.../manifest.json` / `runs/a458.../manifest.json` | 两个新 run 都没有 PF-G14 所需 telemetry 对象。 |
| 当前 index 仅有 artifact/paper 事件 | `runs/d770.../logs/.../index.json` | 只有 `phase0:start` / `phase0:artifact` / `phase0:paper`；没有 per-call latency、retry、queue、inflight 并发统计。 |
| phase0 总耗时显著偏高 | `d770...` 与 `a458...` manifests | 5-paper `phase0_total_sec=122/112`；现有证据不足以支持 PF-G06，更无法证明 PF-G01 的 15-paper 目标。 |

### 6.4 反作弊风险证据

| 风险 | 证据 | 结论 |
|------|------|------|
| PASS 可能来自 gate 漂移或 chunk 合并 | 历史 `017e...` chunk 数 `90` 失败，当前 `89` 通过 | 差异过小，不能直接视为 blocker 消失。 |
| manifest 仅记录 `section_chunk_count` | `cli.py::_evaluate_phase0_gate()` / manifests | 还不足以证明 `priority>0` coverage 没有被减少。 |
| 无 skipped reason / queue / backpressure / cache_hit 记录 | `run-manifest.schema.json` / 当前 manifests / logs | PF-G16 无法验明“不是假快”。 |

---

## 7. 根因假设与验证计划（步骤 7）

### 7.1 根因假设验证表

| 编号 | 根因假设 | 当前证据 | 验证命令 | 预期观察 | 结论 |
|------|----------|----------|----------|----------|------|
| RC-1 | 历史 `P0-G05` 主要由 `017e...` 的 chunk 边界越界 / 过密切分触发 | `15ad...` 为 233 chunk，`b043...` 为 90 chunk，当前为 89 chunk | `.venv/Scripts/python.exe - <<'PY'` 比对 `b043...` 与当前 run 的 `017e.../phase0/chunks.json` 长度分布、section 分布、最短/最长 chunk `PY` | 历史 run 至少存在 1 个或多组超界 / 不合理切分；当前 run 应能定位为什么 89/90 的变化足以翻转 gate | 待验证 |
| RC-2 | 当前 HEAD “通过 `P0-G05`” 可能来自 `priority>0` 覆盖缩减、章节重分类或其他反作弊风险，而不是真修复 | 用户新增 authority 明确禁止靠减少覆盖换性能；manifest 目前只记录 `section_chunk_count` | `.venv/Scripts/python.exe - <<'PY'` 比较 `b043...`、`d770...`、`a458...` 的 priority>0 sections / section->chunk mapping / skip reasons `PY` | 若 coverage 少于历史且无合法理由，应判定为 anti-cheat 风险；若 coverage 等价，则可继续定位真正修复点 | 待验证 |
| RC-3 | PF-G14 telemetry contract 根本未落地，导致 PF-G01~PF-G16 无法 formal 判断 | `run_manifest.py`、`run-manifest.schema.json`、新旧 manifests 都缺 `phase_stats/concurrency_stats/llm_stats/embedding_stats` | `rg -n "phase_stats|concurrency_stats|llm_stats|embedding_stats|paper_max|chunk_max|llm_peak_inflight" paper_claim_graph schemas` | 搜索结果为空或仅出现在人类验收文档中 | 已验证 |
| RC-4 | 当前 phase0 没有 paper-level 并发调度，PF-G03 / PF-G06 先天不满足或证据不足 | `cli.py` 显式 `for paper in papers`；index 时间戳按 paper 串行推进 | `.venv/Scripts/python.exe - <<'PY'` 读取 `d770.../logs/.../index.json` 计算 `phase0:paper` 时间差 `PY` | 活跃 paper 数应接近 1；paper 事件按单队列推进 | 已验证 |
| RC-5 | 当前 phase1 chunk 并发上限仅 3，低于 addition authority 最低要求 | `extract_claims.py` 中 `max_workers=min(3, len(priority_chunks))` | `rg -n "ThreadPoolExecutor|max_workers" paper_claim_graph/phase1/extract_claims.py` | 明确看到 chunk 并发上限为 3，低于 PF-G04 的 `>=4` | 已验证 |
| RC-6 | 当前控制面回退后，旧 card 的锁定态已失效；若直接 execute 会使用过时计划 | `current-phase.json` 为 `plan_locked=false`，但 `card-v1.md` 仍写 `PLAN_LOCKED=true` | `Read current-phase.json` + `Read card-v1.md` | 锁状态不一致，必须升级正式 card | 已验证 |

### 7.2 排除项

- **排除 provider 接线 blocker**：`execute-report-v5.md` / `execute-report-v6.md` 已证明 credentials 默认源、Deepseek/OpenAI、Gemini OCR、L3 `gpt-5.4 responses` 均已打通。
- **排除“仅需回到 card-v1 继续执行”**：当前控制面已回退，且新增 acceptance authority 未被纳入 v1。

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
| `paper_claim_graph/phase0/chunking.py` | 对历史失败 paper 重建 chunk 边界诊断输出；修复长度/边界策略时必须同步产出 coverage 指标，不允许以少处理 chunks 换 PASS | 5-paper `phase0` + chunk 长度 / section coverage 审计脚本 | 误把 coverage 缩减当优化 | 保留历史/当前 run 双对比脚本，任何 coverage 下降先判 FAIL |
| `paper_claim_graph/cli.py::_evaluate_phase0_gate` | 扩展 gate 诊断：除长度与最少 chunk 数外，增加 priority>0 coverage、skip reason、历史 blocker paper 审计钩子 | 5-paper `P0-G05` 重新验明；不得出现“同指标未记录却宣称 PASS” | gate 语义变化导致误放行 | gate 变更必须与 docs/validation 同步并回读历史 run 对照 |
| `paper_claim_graph/cli.py::run_phase0` | 从串行 `for paper in papers` 迁移到可控 paper-level 并发；保留 provider route 摘要和失败隔离 | PF-G03 / PF-G06 / PF-G13 | 并发引入非确定性 | 用 limit=1 配置回退到串行基线 |
| `paper_claim_graph/phase1/extract_claims.py` | 把 chunk 并发上限改为可配置且 `max >= 4`；新增 per-call timeout / retry / queue telemetry | PF-G04 / PF-G10 / PF-G12 | provider 限流或 token 峰值增大 | 保留安全上限与回退配置 |
| `paper_claim_graph/run_manifest.py` | 写入 `phase_stats` / `concurrency_stats` / `llm_stats` / `embedding_stats` 骨架与 run-level summary | PF-G14 | schema 与落盘不一致 | 先更新 schema，再写 manifest |
| `schemas/run-manifest.schema.json` | 将新增 telemetry 字段正式 schema 化 | manifest 校验通过，PF 字段非空 | schema 变更影响旧 run 校验 | 对旧 run 保持向后兼容或标记版本 |
| `logs.py` / phase logging callsites | 增加 `paper_start/end`、`chunk_start/end`、`retry_count`、`backoff_ms`、`jitter_ms`、`llm_peak_inflight` 等结构化字段 | PF-G12 / PF-G14 | 日志量膨胀 | 通过 summary 聚合与关键事件抽样控制 |
| `README.md` | 写明当前 blocker、正式 acceptance authority、5-paper→15-paper 验证阶梯、反作弊边界 | 文档与 validation-targets 一致 | 文档滞后于实现 | 每次 execute 后先回写文档 |
| `ENVIRONMENT.md` | 写明默认 credentials 源、并发配置、timeout / backpressure / telemetry 前提 | 环境文档可直接驱动真实命令 | 环境说明缺项 | 以 validation-targets 为单一真源回核 |
| `docs/validation.md` / `docs/logging.md` / `docs/api-spec.md` | 写明 PF-G14 telemetry 契约、anti-cheat 检查点、5-paper / 10-paper / 15-paper acceptance 入口 | formal test 前 docs 完整 | docs 与 schema 漂移 | 所有字段先进入 schema / manifest 再写 docs |

### 8.3 最小相关真实回归命令（execute 用）

#### 切片 A 后：先复核 `P0-G05` 真状态

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
.venv\Scripts\python.exe - <<'PY'
import json
from pathlib import Path
run_id = '<latest-5paper-run-id>'
for paper_id in ['017e8499-ef4b-4594-a8b9-41f53cb4e00a','047df938-9adf-4249-b4ff-f329659c4149','421d9bad-3da5-45d1-80d4-fe7358168e7e','43f27450-d478-44c8-a971-ab65e99e00b4','6b096273-6ddd-406f-838d-753be2b99ff0']:
    chunks = json.loads((Path('runs')/run_id/'papers'/paper_id/'phase0'/'chunks.json').read_text(encoding='utf-8'))
    section_chunks = [item for item in chunks['items'] if item['source_type'] == 'section']
    lengths = [len(item['text']) for item in section_chunks]
    print(paper_id, {'count': len(section_chunks), 'min': min(lengths), 'max': max(lengths)})
PY
```

#### 切片 B 后：验证 telemetry / anti-cheat 契约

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
```

#### 切片 C / D 后：验证并发不靠降覆盖换性能

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <latest-5paper-run-id>
.venv\Scripts\python.exe - <<'PY'
import json
from pathlib import Path
run_id = '<latest-5paper-run-id>'
manifest = json.loads((Path('runs')/run_id/'manifest.json').read_text(encoding='utf-8'))
print(json.dumps({
    'phase_stats': manifest['phase_stats'],
    'concurrency_stats': manifest['concurrency_stats'],
    'llm_stats': manifest['llm_stats'],
    'embedding_stats': manifest['embedding_stats'],
}, ensure_ascii=False, indent=2))
PY
```

#### 切片 F 后：正式 acceptance 阶梯

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 5
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
# 若已绑定真实 15-paper 数据集，再执行：
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root <real-15-paper-root> --paper-limit 15
```

### 8.4 当前 performance / concurrency gap 结论

| 项目 | 当前状态 | 结论 |
|------|----------|------|
| PF-G03 论文级并发能力 | `phase0` 代码串行；新 run index 纸面上活跃论文数≈1 | 未达标 / 未建立证据 |
| PF-G04 chunk 级并发能力 | `phase1` 当前硬编码上限 3 | 未达标 |
| PF-G05 并发上限与资源保护 | 未见 `paper_concurrency_limit` / `global_llm_call_limit` / `backpressure` / timeout 字段 | 未达标 |
| PF-G06/PF-G07/PF-G14 | 当前 manifests 无 phase stats / latency / retry / concurrency summary | 证据不足 |
| PF-G16 反作弊 | 未记录 priority>0 coverage 等价性与 skipped reason | 证据不足，不能放行 |

---

## 9. 文档优先级表（步骤 9）

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 故障 / 恢复章节更新 | P0 | 待补充 | 必须写入新增 acceptance authority、当前 blocker、5-paper→15-paper acceptance 阶梯、反作弊边界。 |
| ENVIRONMENT.md 环境前提更新 | P0 | 待补充 | 必须写入默认 credentials 源、并发上限、timeout/backpressure、telemetry 前提。 |
| docs/* 排障文档更新 | P0 | 待补充 | `docs/validation.md` / `docs/logging.md` / `docs/api-spec.md` 必须补齐 PF-G14 与 anti-cheat 契约。 |
| 修复触点计划 | P1 | 已完成 | 已明确到 phase0 / phase1 / manifest / schema / docs / 日志触点。 |
| 真实命令回归计划 | P1 | 已完成 | 全部使用真实 CLI / `python -c` / `python - <<'PY'` 命令；禁止 `pytest`。 |

P0 结论：**未完成，不得锁定。**

---

## 10. 生成或升级 card / validation-targets（步骤 10）

- 已创建：`docs/cards/2026-03-27-quality-reclaim/card-v2.md`
- 已更新：`docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`

---

## 11. PLAN_LOCKED 锁定校验（步骤 11）

- [x] 至少 2 次复现完成
- [x] 失败签名一致性存在（历史 fail 2 次一致；当前 HEAD 漂移签名 2 次一致；PF gap 2 次一致）
- [x] 复现矩阵已填写
- [x] 根因假设验证表已填写
- [x] 修复触点计划已明确
- [x] `artifacts/validation-targets.json` 已写入
- [x] README / ENVIRONMENT / docs 更新计划已明确
- [ ] 文档优先级表中 P0 已完成
- [x] 真实回归命令已明确

结论：`PLAN_LOCKED=false`

原因：

1. 当前 HEAD 对历史 `P0-G05` blocker 出现**签名漂移**，根因尚未验证完毕。
2. PF-G14 telemetry 契约缺失，PF-G03 / PF-G04 / PF-G05 / PF-G16 不能 formal 放行。
3. README / ENVIRONMENT / docs 的 P0 正式更新仍待 execute 回写。

---

## 12. 完整 Debug 计划输出（步骤 12）

### 12.1 故障描述

当前 `quality reclaim` 已不再是 provider 接线问题，而是一个**质量 blocker 与 acceptance 扩容后的计划失配问题**：

1. provider 路由已修通，`credentials/credentials.json` 已成为正式默认运行源。
2. 历史真实 run 明确显示 5-paper `phase0` 曾稳定被 `P0-G05` 阻断。
3. 但当前 HEAD 同命令重跑 2 次已不再触发该 blocker，形成**历史失败签名 vs 当前 pass 签名漂移**。
4. 与此同时，新增 addition authority 要求的性能 / 并发 / telemetry / 反作弊能力并未正式落地，导致当前所谓 PASS 不能作为 formal closure。

### 12.2 当前 blocker

**正式 blocker：5-paper `P0-G05` 的历史 / 当前签名不一致，且尚未证明当前 PASS 不是 coverage 缩减或 gate 漂移。**

### 12.3 主执行策略

1. 先对齐 `P0-G05` 失败签名与当前 PASS 的差异。
2. 再把 performance / concurrency / telemetry / anti-cheat 契约做成 run-manifest + logs + docs 的正式能力。
3. 最后再进入并发优化；所有性能改进都必须建立在**不减少 `priority>0` chunk 覆盖**的前提下。

### 12.4 README / ENVIRONMENT / docs P0 计划

- `README.md`：补 blocker 现状、正式 acceptance authority、5-paper / 10-paper / 15-paper 验证阶梯、不得以 coverage 换性能。
- `ENVIRONMENT.md`：补默认 credentials 运行边界、并发配置键、timeout/backpressure/retry、telemetry 必备字段。
- `docs/validation.md`：补 `P0-G05` 对齐脚本、PF-G14 telemetry 检查、anti-cheat 清单。
- `docs/logging.md`：补 per-paper / per-chunk / per-call 计时、retry/backoff/jitter、peak inflight 字段。
- `docs/api-spec.md`：补 manifest / logs 中新增 telemetry 字段与 invalid run / blocked_after_phase 语义。

### 12.5 建议主 agent 下一步 phase

- **保持 `debug_plan`，不要推进到 `executing`。**
- 条件：只有当新的正式 card 与 validation-targets 被主 agent 审核接受，且明确接受 `PLAN_LOCKED=false` 的原因后，才决定是否继续本 phase 或要求补充规划。

### 12.6 检查清单

- [x] 当前目录已输出
- [x] 虚拟环境检测已输出
- [x] 已读文件包含 README.md 与 ENVIRONMENT.md
- [x] 复现矩阵存在
- [x] 失败签名一致性存在
- [x] 根因假设验证表存在
- [x] 文档优先级表存在且 P0 状态明确
- [x] 已创建或升级 card
- [x] 计划锁定状态（PLAN_LOCKED）存在
- [x] 显式执行计划存在
