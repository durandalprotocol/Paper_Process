# Quality Reclaim Debug Plan Card v1

## 0. Debug 元信息

| 项目 | 值 |
|------|----|
| workflow | `debug_fix` |
| 当前 phase | `debug_plan` |
| selected_option | `Quality Reclaim Loop` |
| card 路径 | `docs/cards/2026-03-27-quality-reclaim/card-v1.md` |
| validation targets | `docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json` |
| 验收权威 | `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md` |
| 偏差诊断输入 | `human_input_doc/2026.3.27-quality_reclaim/hunman_review_20260327.md` |
| 继承基线 | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` / `execute-report-v6.md` / `test-report-v5.md` |
| PLAN_LOCKED | `true` |

---

## 1. 工作目录（步骤 1）

```bash
pwd
```

结果：`/e/Workspace/LLM_process`

---

## 2. Python 虚拟环境（步骤 2）

```bash
pwd && if [ -d .venv ]; then printf '.venv 已找到\n'; else printf '未找到 .venv\n'; fi && if [ -f .venv/Scripts/python.exe ]; then printf '.venv\\Scripts\\python.exe 已找到\n'; else printf '未找到虚拟环境 Python\n'; fi && printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：

- `.venv` 已找到
- `.venv\Scripts\python.exe` 已找到
- `VIRTUAL_ENV` 未预激活，但后续真实命令全部显式使用 `.venv\Scripts\python.exe`

---

## 3. 已读文件（步骤 3）

### 3.1 必读文件

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `.opencode/runtime/current-phase.json`

### 3.2 本轮强制纳入的验收/诊断/历史产物

- `human_input_doc/2026.3.27-quality_reclaim/human_standard_20260327.md`
- `human_input_doc/2026.3.27-quality_reclaim/hunman_review_20260327.md`
- `docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- `docs/cards/2026-03-27-paper-claim-graph/execute-report-v6.md`
- `docs/cards/2026-03-27-paper-claim-graph/test-report-v5.md`
- `paper_claim_graph/config.py`
- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase0/{clean,sectioning,chunking,tables,figures}.py`
- `paper_claim_graph/phase1/{extract_claims,extract_entities,extract_evidence}.py`
- `paper_claim_graph/phase2/{build_graph,confidence,relation_resolution}.py`
- `paper_claim_graph/phase3/{cluster,matrix,report}.py`
- `schemas/phase0-*.schema.json`
- `schemas/phase1-*.schema.json`
- `schemas/phase3-*.schema.json`
- 真实 run 证据：`runs/44845836-5766-43a8-a869-f4ec1f8956cc/...`

---

## 4. 固定复现输入与环境前提（步骤 4）

### 4.1 复现对象 A：私有配置接线阻塞 / provider readiness 使用路径

| 项目 | 固定值 |
|------|--------|
| 工作目录 | `E:\Workspace\LLM_process` |
| Python | `.venv\Scripts\python.exe` |
| 固定输入文件 | `credentials/credentials.json` |
| 环境变量 | `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG=credentials/credentials.json` |
| 前置条件 | 不修改 repo 内凭据文件；保持 runtime 代码现状 |
| 预期失败签名 | `ValueError: 私有配置文件不得位于仓库目录内` |

补充支撑前提：

- 已安全验证 `credentials/credentials.json` 具有 `L1/L2/L3/OCR/EMBEDDING` 共 5 组 provider 结构。
- `paper_claim_graph/config.py` 当前只读取环境变量，或读取 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 指向的 **repo 外** JSON。
- 主 agent 已完成最小 live probe：`L2 / Deepseek / deepseek-reasoner / openai-compatible` 返回 `{"ping":"pong"}`，因此 **key 本身有效**，当前阻塞不应归因于 key 失效。

### 4.2 复现对象 B：Phase0 / Phase1 质量缺陷

| 项目 | 固定值 |
|------|--------|
| 工作目录 | `E:\Workspace\LLM_process` |
| Python | `.venv\Scripts\python.exe` |
| 固定 run | `runs/44845836-5766-43a8-a869-f4ec1f8956cc` |
| 固定 paper | `6b096273-6ddd-406f-838d-753be2b99ff0` |
| 固定验收权威 | `human_standard_20260327.md` |
| 固定诊断参照 | `hunman_review_20260327.md` |
| 前置条件 | 不改代码；只读取已落盘真实运行产物 |
| 预期失败签名 | `attempted_live_calls=1`、`claim_count=2`、Phase1 claim 缺关键字段、evidence 含 LaTeX、实体含 `glp-`/章节标题、Phase3 标签出现 `funding information`/`star★methods` |

### 4.3 debug workflow 约束

1. 本 workflow 允许从 `debug_plan` 直接进入 `executing`。
2. 本 workflow **无需** `replay_locked=true` 才能进入 execute。
3. formal testing 仍必须使用 **非 replay 真实数据**，不得继承 replay 结论。

---

## 5. 复现矩阵（步骤 5）

### 5.1 实际执行命令

#### A-支持探针（非失败复现，确认结构与就绪差异）

```bash
python - <<'PY'
import json
from pathlib import Path
path = Path('credentials/credentials.json')
data = json.loads(path.read_text(encoding='utf-8'))
groups = [k for k,v in data.items() if isinstance(v, dict)]
print('credential_group_count=' + str(len(groups)))
print('credential_groups=' + ','.join(groups))
PY
```

```bash
PYTHONIOENCODING=utf-8 env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
```

#### A-1 / A-2（同一故障重复复现）

```bash
PYTHONIOENCODING=utf-8 PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="credentials/credentials.json" .venv/Scripts/python.exe -c "from paper_claim_graph.config import load_config; load_config()"
```

#### B-1 / B-2（同一故障重复复现）

```bash
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe - <<'PY'
import json
from pathlib import Path
run_id = '44845836-5766-43a8-a869-f4ec1f8956cc'
paper_id = '6b096273-6ddd-406f-838d-753be2b99ff0'
base = Path('runs') / run_id / 'papers' / paper_id
claims = json.loads((base / 'phase1' / 'claims.json').read_text(encoding='utf-8'))
entities = json.loads((base / 'phase1' / 'entities.json').read_text(encoding='utf-8'))
evidences = json.loads((base / 'phase1' / 'evidences.json').read_text(encoding='utf-8'))
sections = json.loads((base / 'phase0' / 'sections.json').read_text(encoding='utf-8'))
chunks = json.loads((base / 'phase0' / 'chunks.json').read_text(encoding='utf-8'))
clusters = json.loads((Path('runs') / run_id / 'reports' / 'phase3' / 'clusters.json').read_text(encoding='utf-8'))
matrix = json.loads((Path('runs') / run_id / 'reports' / 'phase3' / 'matrix.json').read_text(encoding='utf-8'))
section_lookup = {item['section_id']: item['heading'] for item in sections['items']}
required_claim_fields = {'direction','exact_quote','drugs','stats','strength','sig_flag','char_start','char_end'}
missing_claim_fields = sorted(required_claim_fields - set(claims['items'][0].keys()))
heading_names = {h.strip().lower() for h in section_lookup.values()}
heading_entities = [item['canonical_name'] for item in entities['items'] if item['canonical_name'] in heading_names]
priority0_like_chunk_count = 0
for item in chunks['items']:
    heading = section_lookup.get(item.get('section_id') or '', '').lower()
    if any(token in heading for token in ['materials and methods','study design','data collection','statistical analysis','ethics','references','author contributions']):
        priority0_like_chunk_count += 1
summary = {
    'attempted_live_calls': claims['route'].get('attempted_live_calls'),
    'successful_live_calls': claims['route'].get('successful_live_calls'),
    'claim_count': claims['summary']['claim_count'],
    'missing_claim_fields': missing_claim_fields,
    'latex_in_evidence': any(any(token in item['text_span'] for token in ['$', '\\math', '\\text', '\\%']) for item in evidences['items']),
    'bad_entities': [item['canonical_name'] for item in entities['items'] if item['canonical_name'] in {'glp-', 'abstract', '1. introduction', '2. materials and methods', '2.4. ethics'}],
    'heading_entity_count': len(heading_entities),
    'priority0_like_chunk_count': priority0_like_chunk_count,
    'phase3_bad_labels': [item['label'] for item in clusters['clusters'] if item['label'] in {'funding information', 'primary outcomes', 'research', 'star★methods'}],
    'matrix_columns': matrix['columns'],
}
print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
PY
```

### 5.2 复现矩阵

| ID | 类别 | 命令结果 | 失败签名 |
|----|------|----------|----------|
| A-1 | 私有配置接线 | 失败 | `ValueError: 私有配置文件不得位于仓库目录内` |
| A-2 | 私有配置接线 | 失败 | `ValueError: 私有配置文件不得位于仓库目录内` |
| B-1 | Phase0/1 质量 | 失败 | `attempted_live_calls=1`、`claim_count=2`、缺 `direction/exact_quote/drugs/stats/strength/sig_flag/char_*`、`latex_in_evidence=true`、`bad_entities` 命中 `glp-` 和章节标题、`phase3_bad_labels` 命中 `funding information/star★methods/research/primary outcomes` |
| B-2 | Phase0/1 质量 | 失败 | 与 B-1 完全一致 |

### 5.3 失败签名一致性

| 类别 | 重复次数 | 一致性结论 |
|------|----------|------------|
| A. 私有配置接线阻塞 | 2 | 一致；repo 内 `credentials/credentials.json` 作为 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 时稳定命中同一边界错误，说明当前阻塞是 **私有配置接线/边界**，不是随机故障。 |
| B. Phase0/Phase1 质量缺陷 | 2 | 一致；固定 run / paper 的质量摘要完全相同，说明这是 **稳定可复现的实现缺陷**，不是一次性 run 漂移。 |

---

## 6. 代码 / 日志 / Schema / docs 证据（步骤 6）

### 6.1 文档与控制面证据

| 证据 | 位置 | 结论 |
|------|------|------|
| 配置边界 | `README.md` / `ENVIRONMENT.md` | provider 配置仅允许来自环境变量或 repo 外私有 JSON；`credentials/credentials.json` 仅是模板/参考。 |
| 控制面 | `.opencode/runtime/current-phase.json` | 当前 workflow=`debug_fix`、phase=`debug_plan`、plan_locked=`false`。 |
| 用户验收权威 | `human_standard_20260327.md` | 当前质量门禁以该文档为唯一放行 authority。 |
| 偏差诊断 | `hunman_review_20260327.md` | 当前主要偏差集中在 Phase0 清洗/过滤、Phase1 循环/Schema、Phase2/3 退化实现。 |
| 历史 live 成功证据 | `execute-report-v6.md` / `test-report-v5.md` / `runs/44845836-.../manifest.json` | 使用 repo 外私有配置时，L2/Deepseek/openai-compatible 可 live-ready 且真实返回；因此 key 有效。 |

### 6.2 配置接线代码证据

| 文件 | 关键位置 | 证据 |
|------|----------|------|
| `paper_claim_graph/config.py` | `_load_private_config()` | 当私有配置路径落在 repo 内时直接抛错；不会直接读取 repo 内 `credentials/credentials.json`。 |
| `paper_claim_graph/config.py` | `load_config()` / `manifest_provider_summary()` | readiness 只依赖环境变量或 repo 外私有配置；未接线时所有 group `live_ready=false`。 |
| `credentials/credentials.json` | 结构探针 | 已存在 `L1/L2/L3/OCR/EMBEDDING` 共 5 组 provider 配置。 |

### 6.3 Phase0 代码/Schema 证据

| 文件 | 证据 |
|------|------|
| `paper_claim_graph/phase0/clean.py` | 仅做换行/空行规范化；**未实现** LaTeX 清洗、断词修复。 |
| `paper_claim_graph/phase0/sectioning.py` | 仅按 `#` 切 section；**无** `section_type` / `priority` / skip 规则。 |
| `paper_claim_graph/phase0/chunking.py` | 对所有 section 一视同仁分块；**无** priority=0 过滤；chunk 长度按词数切分，不满足 PRD 的 200~2500 字符约束。 |
| `paper_claim_graph/phase0/tables.py` + `schemas/phase0-tables.schema.json` | 仅保存 `html/row_count/column_count`；缺 `headers[]/rows[][]/text_summary/section_id`，与 PRD 不符。 |
| `paper_claim_graph/phase0/figures.py` + `schemas/phase0-figures.schema.json` | 已有 live OCR 路由，但缺 PRD 要求的 `section_id/type 推断规则/图注 chunk 约束`。 |
| `schemas/phase0-sections.schema.json` / `phase0-chunks.schema.json` | 不要求 `section_type/priority/chunk_type/char bounds`，导致 gate 无法在 Schema 层阻断。 |

### 6.4 Phase1 代码/Schema 证据

| 文件 | 证据 |
|------|------|
| `paper_claim_graph/phase1/extract_claims.py` | `_live_claim_prompt()` 只要求 `benefit/risk/uncertainty/observation`，与验收 authority 的 claim schema 不一致。 |
| `paper_claim_graph/phase1/extract_claims.py` | `_collect_candidates()` / `extract_claims()` 只对候选前 6 个 chunk 抽取，导致 `attempted_live_calls=1` 且 coverage 不达标。 |
| `paper_claim_graph/phase1/extract_entities.py` | 把 section heading 直接加权计入实体，稳定产出 `abstract`/`1. introduction`/`2.4. ethics` 等伪实体。 |
| `paper_claim_graph/phase1/extract_evidence.py` | evidence 只是 claim 源 chunk 截断复制，缺 `stance/type/strength/exact_quote/location` 等字段。 |
| `schemas/phase1-claims.schema.json` | 当前 schema 只要求 `claim_text/claim_type/score` 等最小字段；缺 PRD 硬门禁字段。 |
| `schemas/phase1-evidences.schema.json` | 当前 schema 不要求 `stance/type/strength/char_start/char_end/exact_quote`。 |
| `schemas/phase1-entities.schema.json` | 当前 schema 允许垃圾实体顺利过 schema。 |

### 6.5 Phase2 / Phase3 代码证据

| 文件 | 证据 |
|------|------|
| `paper_claim_graph/cli.py` | `run_all()` 无 gate；直接 `phase0 -> phase1 -> phase2 -> phase3`，与 PRD “任一 hard-fail 阻断后续阶段”冲突。 |
| `paper_claim_graph/phase2/build_graph.py` / `confidence.py` | 仅做 paper/claim/evidence/entity 轻量连边和固定 confidence；未实现 PRD 的跨论文关系、边权、传播闭环。 |
| `paper_claim_graph/phase3/cluster.py` / `matrix.py` / `report.py` | 现为实体锚点聚类、频次矩阵、claim_type 文本总结；与 PRD cluster/matrix/controversy 合同不符。 |
| `runs/44845836-.../manifest.json` | `phase2.degraded=true`、`phase3.degraded=true`，但 run 仍继续完成，证明 gate 未执行。 |
| `runs/44845836-.../reports/phase3/clusters.json` / `matrix.json` | 实际标签和矩阵列命中 `funding information` / `star★methods` / `primary outcomes` / 数值列，直接符合人审故障描述。 |

---

## 7. 根因假设与验证计划（步骤 7）

### 7.1 根因假设验证表

| 编号 | 根因假设 | 当前证据 | 验证命令 | 预期观察 | 结论 |
|------|----------|----------|----------|----------|------|
| RC-A1 | 当前真实阻塞不是 key 失效，而是 repo 内凭据不能直接作为私有配置源 | 用户 live probe `{"ping":"pong"}`；`config.py` 明确拒绝 repo 内路径；A-1/A-2 稳定报错 | `PYTHONIOENCODING=utf-8 PAPER_CLAIM_GRAPH_PRIVATE_CONFIG="credentials/credentials.json" .venv/Scripts/python.exe -c "from paper_claim_graph.config import load_config; load_config()"` | 稳定抛出 repo 内路径边界错误 | 已验证 |
| RC-A2 | 缺少受控“模板→repo外私有配置”桥接，使 readiness 在 repo 凭据存在时仍不可用 | `credentials/credentials.json` 已有 5 组；无 env 时 readiness 全 false | `PYTHONIOENCODING=utf-8 env -u PAPER_CLAIM_GRAPH_PRIVATE_CONFIG .venv/Scripts/python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"` | 所有 group `live_ready=false` | 已验证 |
| RC-P0-1 | Phase0 清洗未实现，导致 LaTeX/断词残留进入 Phase1 | `clean.py` 仅做换行规范化；evidence/chunks 中存在 `$...$`、`GLP- 1` | `phase0` 单篇重跑后执行 LaTeX/断词扫描脚本 | 匹配数应从 >0 降为 0 | 待 execute 验证 |
| RC-P0-2 | Section typing / priority / skip 未实现，METHODS/METADATA/REFERENCES 未被过滤 | `sectioning.py` 无分类；`chunks.json` 出现 47 个 priority0-like chunks；clusters 命中 `funding information`/`star★methods` | 单篇 `phase0` 后执行 section/chunk gate 脚本 | 所有 priority=0 section 不应产出 chunk | 待 execute 验证 |
| RC-P1-1 | Phase1 只做单轮/小候选抽取，未按 priority>0 chunks 做覆盖式循环 | `attempted_live_calls=1`、`prompt_tokens=776`、claim 仅 2 条 | 单篇 `phase1` 后统计 `attempted_live_calls` 与 priority>0 chunk 数 | `attempted_live_calls >= len(priority>0 chunks)` 且成功率 ≥0.9 | 待 execute 验证 |
| RC-P1-2 | Claim/Evidence/Entity schema 与验收 authority 完全错位 | `schemas/phase1-*` 与 PRD 字段差距明显；B-1/B-2 缺关键字段 | 单篇 `phase1` 后执行 schema/gate 脚本 | PRD 必填字段全部存在并合法 | 待 execute 验证 |
| RC-P2P3-1 | CLI/run_all 未执行 phase gate，导致 invalid run 继续产出 degraded phase2/3 | `cli.py:run_all()` 串行直跑；`manifest.json` 中 phase2/3 degraded=true 仍 completed | 故意保留 Phase1 hard-fail 输入运行 `run-all` | 期望 phase2/3 被阻断，run 标记 invalid=true | 待 execute 验证 |

### 7.2 排除项

- **排除 key 无效**：用户 live probe 与历史 formal test 已证明 L2 key/workflow 可用。
- **排除“仅文档误解”**：代码、Schema、run artifacts 三方证据一致指向实现缺陷。

---

## 8. 修复触点计划（步骤 8）

### 8.1 修复切片与顺序

1. **Slice A — 私有配置受控桥接与 readiness 可用性**
2. **Slice B — Phase0 清洗/章节分类/过滤/分块/表图契约**
3. **Slice C — Phase1 覆盖式抽取、Schema 对齐、实体/论据质量**
4. **Slice D — Phase gate 执行与 invalid run 阻断**
5. **Slice E — Phase2 图构建与置信传播对齐 PRD**
6. **Slice F — Phase3 聚类/矩阵/争议报告对齐 PRD**
7. **Slice G — 文档回写与 formal test 非 replay 验收**

### 8.2 修复触点表

| 触点文件 / 函数 | 最小修复策略 | 回归验证点 | 风险 | 回滚方式 |
|-----------------|--------------|------------|------|----------|
| `paper_claim_graph/config.py` | 保持 repo 内路径拒绝不变；新增/补强 **受控模板桥接**：仅允许显式迁移到 repo 外路径，再由 runtime 读取；同步输出脱敏 readiness/错误指引 | readiness 命令、单篇 `phase0`/`phase1` live route、不得泄露 secret | 误把 repo 模板当正式 secret 源 | 保留现有拒绝逻辑，桥接失败即回退到手动 repo 外路径 |
| `README.md` / `ENVIRONMENT.md` / `docs/validation.md` / `docs/api-spec.md` | 写清桥接边界、故障恢复步骤、gate 规则、invalid run 语义、debug→execute→test 顺序 | 文档与真实命令一致 | 文档/实现再次漂移 | 所有命令以 validation-targets 为唯一真源回核 |
| `paper_claim_graph/phase0/clean.py` | 增加 LaTeX 清洗、断词修复、常见数学/单位归一化 | P0-G01/P0-G02 | 过度替换破坏原文定位 | 对照 `full.md` 保留 exact_quote/offset 映射策略 |
| `paper_claim_graph/phase0/sectioning.py` + `schemas/phase0-sections.schema.json` | 增加 `section_type`/`priority`/`skip_reason`/`heading_norm` 等 typed 字段 | P0-G03/P0-G04 | 规则漏判 | 先以 authority 表为准，抽检 3 篇论文 |
| `paper_claim_graph/phase0/chunking.py` + `schemas/phase0-chunks.schema.json` | 仅为 priority>0 章节产出正文 chunk；标题并入元数据；表/图单独 chunk；补 `chunk_type` / section metadata / char range | P0-G04/P0-G05/P0-G06/P0-G07 | chunk 粒度不稳 | 单篇→3篇代表集逐步回归 |
| `paper_claim_graph/phase0/tables.py` + schema | 输出 `headers[]/rows[][]/text_summary/section_id`，并生成 `chunk_type=table` 的 summary chunk | P0-G06 | 表格 HTML 不规则 | 不规则表回退为 text_summary，但 schema 不得缺字段 |
| `paper_claim_graph/phase0/figures.py` + schema | 输出 `section_id/type/caption`，按 caption 规则推断 `forest_plot/flowchart/ranking_chart`，并生成 `chunk_type=figure` | P0-G07 | caption 丢失 | 保留 layout-only fallback，但 degraded 必须显式 |
| `paper_claim_graph/phase1/extract_claims.py` + `schemas/phase1-claims.schema.json` | 改为按 `priority>0` chunks 覆盖式调用；按 section/tier 路由；claim schema 对齐 authority；重试/升级/跳过记录齐备 | P1-G01~G08 | token 成本上升 | 单篇先打通，再扩到 3 篇 / 10 篇 |
| `paper_claim_graph/phase1/extract_entities.py` + schema | NER 输入仅来自 priority>0 文本；加入 reject/normalize/dedupe 规则 | P1-G12/P1-G13 | NER 召回下降 | 先保障 precision，再补 recall |
| `paper_claim_graph/phase1/extract_evidence.py` + schema | 引入 top-k 检索 + stance/type/strength/exact_quote/location 输出；引用文本必须经过同一清洗规约 | P1-G09/P1-G10/P1-G11 | evidence 数不足 | 零 evidence 触发扩大检索与补抽取 |
| `paper_claim_graph/cli.py` | 在 `phase1→phase2`、`phase2→phase3`、`run-all` 中执行 hard gate；失败则阻断并标记 invalid run | E2E-02 | 旧 run 流程兼容性 | 仅对新 run 启用新 gate 语义 |
| `paper_claim_graph/phase2/*` + schemas | 实现 claim/evidence/drug 节点、跨论文关系、边权、置信传播、反馈闭环 | P2-G01~G09 | 涉及较多算法面 | 分两轮：先 hard gate，再提升 soft gate |
| `paper_claim_graph/phase3/*` + schemas | 实现基于 Phase2 关系的 cluster/matrix/controversy 输出；拒绝 metadata/模板词 | P3-G01~G06 | 依赖上游质量 | 以 Phase2 gate 为前置，不绕过 |

### 8.3 execute 最小相关真实回归命令

#### 切片 A 后

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import json; from paper_claim_graph.config import load_config, manifest_provider_summary; print(json.dumps(manifest_provider_summary(load_config()), ensure_ascii=False))"
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-id 6b096273-6ddd-406f-838d-753be2b99ff0
```

#### 切片 B 后

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-id 6b096273-6ddd-406f-838d-753be2b99ff0
.venv\Scripts\python.exe - <<'PY'
import json
from pathlib import Path
run_id = "<single-paper-run-id>"
paper_id = "6b096273-6ddd-406f-838d-753be2b99ff0"
base = Path("runs") / run_id / "papers" / paper_id / "phase0"
sections = json.loads((base / "sections.json").read_text(encoding="utf-8"))
chunks = json.loads((base / "chunks.json").read_text(encoding="utf-8"))
tables = json.loads((base / "tables.json").read_text(encoding="utf-8"))
figures = json.loads((base / "figures.json").read_text(encoding="utf-8"))
section_map = {item["section_id"]: item for item in sections["items"]}
latex_hits = [
    item["chunk_id"]
    for item in chunks["items"]
    if any(token in item["text"] for token in ["$", "\\math", "\\text", "\\%"])
]
assert not latex_hits, {"latex_hits": latex_hits[:10]}
assert not any(
    pattern in item["text"]
    for item in chunks["items"]
    for pattern in ["GLP- 1", "SGLT- 2", "HbA- 1c"]
)
assert all("section_type" in item and "priority" in item for item in sections["items"])
assert all(section_map[item["section_id"]]["priority"] > 0 for item in chunks["items"] if item["source_type"] == "section")
assert all(item.get("chunk_type") in {"section", "table", "figure"} for item in chunks["items"])
assert all(200 <= len(item["text"]) <= 2500 for item in chunks["items"] if item["source_type"] == "section")
assert all(all(key in item for key in ["table_id", "caption", "headers", "rows", "section_id", "text_summary"]) for item in tables["items"])
assert all(all(key in item for key in ["figure_id", "caption", "section_id", "figure_type"]) for item in figures["items"])
print("P0 gates ok")
PY
```

#### 切片 C 后

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <single-paper-run-id>
.venv\Scripts\python.exe - <<'PY'
import json
from collections import Counter, defaultdict
from pathlib import Path
run_id = "<single-paper-run-id>"
paper_id = "6b096273-6ddd-406f-838d-753be2b99ff0"
phase0 = Path("runs") / run_id / "papers" / paper_id / "phase0"
phase1 = Path("runs") / run_id / "papers" / paper_id / "phase1"
sections = json.loads((phase0 / "sections.json").read_text(encoding="utf-8"))
chunks = json.loads((phase0 / "chunks.json").read_text(encoding="utf-8"))
claims = json.loads((phase1 / "claims.json").read_text(encoding="utf-8"))
evidences = json.loads((phase1 / "evidences.json").read_text(encoding="utf-8"))
entities = json.loads((phase1 / "entities.json").read_text(encoding="utf-8"))
section_map = {item["section_id"]: item for item in sections["items"]}
priority_chunks = [
    item for item in chunks["items"]
    if item["source_type"] == "section" and section_map[item["section_id"]]["priority"] > 0
]
required_claim = {"claim_id", "chunk_id", "section_id", "claim_text", "claim_type", "direction", "exact_quote", "drugs", "stats", "strength", "sig_flag", "extraction_method", "provider_tier", "char_start", "char_end"}
required_evidence = {"evidence_id", "claim_id", "chunk_id", "text_span", "exact_quote", "stance", "type", "strength", "char_start", "char_end", "confidence"}
claim_types = {"efficacy", "comparison", "safety", "ranking", "limitation", "mechanism", "observation"}
evidence_by_claim = defaultdict(int)
assert claims["route"]["attempted_live_calls"] >= len(priority_chunks)
assert claims["summary"]["claim_count"] >= 8
for item in claims["items"]:
    missing = sorted(required_claim - set(item))
    assert not missing, {"claim_id": item["claim_id"], "missing": missing}
    assert item["claim_type"] in claim_types
for item in evidences["items"]:
    missing = sorted(required_evidence - set(item))
    assert not missing, {"evidence_id": item["evidence_id"], "missing": missing}
    assert not any(token in item["text_span"] for token in ["$", "\\math", "\\text", "\\%"])
    evidence_by_claim[item["claim_id"]] += 1
assert all(evidence_by_claim[item["claim_id"]] >= 1 for item in claims["items"])
assert len(Counter(item["claim_type"] for item in claims["items"])) >= 2
reject_entities = {"abstract", "1. introduction", "2. materials and methods", "2.1. study design", "2.2. data collection", "2.3. statistical analysis", "2.4. ethics", "glp-", "highlights", "open access"}
assert not any(item["canonical_name"] in reject_entities for item in entities["items"])
print("P1 gates ok")
PY
```

#### 切片 D~F 后

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <single-paper-or-3-paper-run-id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <single-paper-or-3-paper-run-id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

### 8.4 loop 判停标准

1. **继续迭代**：任一 hard gate 未过，继续 execute → 最小真实回归 → 再修。
2. **进入下一层样本**：
   - 单篇代表 paper 通过 P0/P1 hard gates → 扩到 3 篇代表集。
   - 3 篇通过 P0/P1/P2/P3 hard gates → 扩到 10 篇 MVP corpus。
3. **停止 execute loop 并转 formal test**：
   - 私有配置接线不再阻塞，readiness 与单篇 live path 可用；
   - P0-G01~G07 全部 PASS；
   - P1 hard-fail 项全部 PASS，soft-fail 项仅可 warning；
   - P2 hard-fail 项全部 PASS；
   - P3 hard-fail 项全部 PASS；
   - `run-all --paper-limit 10` 不再产生 invalid run；
   - formal testing 准备就绪，且明确使用 **非 replay 真实数据**。

---

## 9. 文档优先级表（步骤 9）

> 这里的“已完成”表示 **规划已完整明确，可支撑 execute 回写**，不是指本 debug_plan 阶段已直接改正文。

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 故障 / 恢复章节更新 | P0 | 已完成 | 必须补充质量门禁 authority、private-config 受控桥接、invalid run 阻断、debug→execute→test loop 入口。 |
| ENVIRONMENT.md 环境前提更新 | P0 | 已完成 | 必须补充 repo 内模板→repo 外私有配置桥接边界、自动化迁移注意事项、readiness/恢复命令。 |
| docs/* 排障文档更新 | P0 | 已完成 | `docs/validation.md` 写 gate 脚本入口；`docs/api-spec.md` 写 `run-all` gate/invalid 语义；必要时补 docs/index 阅读顺序。 |
| 修复触点计划 | P1 | 已完成 | 已明确到文件/函数/Schema/回归点。 |
| 真实命令回归计划 | P1 | 已完成 | 全部使用 `.venv\Scripts\python.exe -m ...` 与 `python -c ...`；禁止 pytest。 |

P0 结论：**完整，可锁定。**

---

## 10. 生成或升级 card / validation-targets（步骤 10）

- 已创建：`docs/cards/2026-03-27-quality-reclaim/card-v1.md`
- 已写入：`docs/cards/2026-03-27-quality-reclaim/artifacts/validation-targets.json`

---

## 11. PLAN_LOCKED 锁定校验（步骤 11）

- [x] 至少 2 次复现完成
- [x] 失败签名一致
- [x] 复现矩阵已填写
- [x] 根因假设验证表已填写
- [x] 修复触点计划已明确
- [x] `artifacts/validation-targets.json` 已写入
- [x] README / ENVIRONMENT / docs 更新计划已明确
- [x] 文档优先级表中 P0 已完成
- [x] 真实回归命令已明确

结论：`PLAN_LOCKED=true`

---

## 12. 完整 Debug 计划输出（步骤 12）

### 12.1 故障描述

当前 `quality reclaim` 不是单点 bug，而是一个 **由配置接线阻塞 + Phase0/1 质量塌陷 + Phase gate 缺失 + Phase2/3 退化实现** 共同造成的 invalid quality pipeline：

1. repo 内 `credentials/credentials.json` 已有 5 组 provider，但 runtime 不会直接读取它；若把它直接作为 `PAPER_CLAIM_GRAPH_PRIVATE_CONFIG` 又会因 repo 内边界报错。
2. 历史 live probe 与 formal test 证明 L2 key 可用，所以当前真实阻塞是 **私有配置桥接缺失**，不是 provider 本身不可用。
3. Phase0 缺 LaTeX 清洗、断词修复、section type/priority/filter、chunk/table/figure typed contract。
4. Phase1 只做极小覆盖抽取，claim/evidence/entity schema 与 `human_standard_20260327.md` 不一致。
5. CLI 未执行 phase gate，导致本应被 Phase0/1 阻断的 run 继续产出 degraded phase2/3 结果。

### 12.2 execute 首批修复焦点（按顺序）

1. **私有配置受控桥接，不破坏 repo 外 secret 边界。**
2. **Phase0 清洗 + section priority/filter + chunk/table/figure contracts。**
3. **Phase1 覆盖式抽取 + claim/evidence/entity schema 对齐 + 质量后处理。**
4. **Phase gate 阻断与 invalid run 语义；随后推进 Phase2/3 真正对齐 PRD。**

### 12.3 后续阶段推进建议

- 当前 debug 规划已可直接支撑 `python-execute` 开始真实修复。
- 主 agent 下一步应推进到：`executing`
- execute 阶段必须按上文切片顺序做 **小步改动 + 最小相关真实回归**。
- formal testing 只能在 execute loop 通过全部 hard gates 后，以 **非 replay 真实数据** 重新验收。

### 12.4 结论

1. `human_standard_20260327.md` 是本轮唯一 gate / acceptance authority。
2. `hunman_review_20260327.md` 是当前偏差诊断与根因假设的重要输入，但不能替代正式门禁。
3. 当前可锁定的正式 debug 方案是：**以受控私有配置桥接 + P0/P1 质量修复 + gate 阻断 + P2/P3 对齐为主线的 execute/test loop。**
4. 本 card 允许 debug workflow 从 `debug_plan` 直接进入 `executing`；无需 `replay_locked`，但正式 test 仍需非 replay 真实数据。

### 12.5 检查清单

- [x] 当前目录已输出
- [x] 虚拟环境检测已输出
- [x] 已读文件包含 README.md 与 ENVIRONMENT.md
- [x] 复现矩阵存在
- [x] 失败签名一致性存在
- [x] 根因假设验证表存在
- [x] 文档优先级表存在且 P0 完整
- [x] 已创建或升级 card
- [x] 计划锁定状态（PLAN_LOCKED）存在
- [x] 显式执行计划存在
