# Architecture Scan v1 — PRD Refactor

## 0. 扫描元信息

| 项目 | 值 |
|------|----|
| 工作目录 | `/e/Workspace/LLM_process` |
| 虚拟环境 | `.venv` 已存在，`.venv/Scripts/python.exe` 已存在，`VIRTUAL_ENV` 未预激活 |
| 当前 workflow | `feature_change` |
| 当前 phase | `feature_arch_scan` |
| 当前 mode | `scan` |
| 当前 card_dir | `docs/cards/2026-03-28-prd-refactor` |
| 当前 card_path | `docs/cards/2026-03-28-prd-refactor/card-v1.md` |
| primary authority | `human_input_doc/architecturePRD.md` |
| 历史输入边界 | `docs/cards/2026-03-27-quality-reclaim/` 与既有旧 scan 仅作历史/诊断输入，不是本轮实现 authority |

## 1. 工作目录（步骤 1）

```bash
pwd
```

结果：`/e/Workspace/LLM_process`

---

## 2. Python 虚拟环境（步骤 2）

```bash
if [ -d .venv ]; then printf '.venv 已找到\n'; else printf '未找到 .venv\n'; fi
if [ -f .venv/Scripts/python.exe ]; then printf '.venv\\Scripts\\python.exe 已找到\n'; else printf '未找到虚拟环境 Python\n'; fi
printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：

- `.venv` 已找到。
- `.venv/Scripts/python.exe` 已找到。
- `VIRTUAL_ENV` 未预激活；后续真实命令仍应显式使用 `.venv/Scripts/python.exe`。

---

## 3. 读取 `.opencode/runtime/current-phase.json`（步骤 3）

已读取：`.opencode/runtime/current-phase.json`

| 字段 | 结果 |
|------|------|
| `workflow` | `feature_change` |
| `phase` | `feature_arch_scan` |
| `card_dir` | `docs/cards/2026-03-28-prd-refactor` |
| `card_path` | `docs/cards/2026-03-28-prd-refactor/card-v1.md` |
| `architecture_selected` | `false` |
| `selected_option` | `null` |
| `ask_allowed` | `false` |
| `feature_plan_session_id` | 文件中不存在；当前不阻塞 scan |

判定：phase 合法，可继续执行 feature scan。

---

## 4. 读取 README.md / ENVIRONMENT.md / AGENTS.md（步骤 4）

已读取：

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- 以及 `docs/index.md`、`docs/workflows.md`、`docs/module-dependencies.md` 作为 P0 文档闭环补充

提取结论：

1. 当前仓库已经不是空模板，而是**可运行的 paper claim graph 实现**：`paper_claim_graph/`、`schemas/`、`runs/`、`logs` 证据都存在。
2. `phase` 是控制面，`card_dir` 是业务产物面；scan 只能写当前 card 目录产物。
3. `feature_arch_scan` 是唯一允许 repo-wide scan 的阶段；当前阶段合法。
4. 现有 docs 仍显著携带**L1/L2/L3/OCR/EMBEDDING + private-config compatibility + quality-reclaim** 叙事。
5. 用户本轮明确要求：
   - 旧 quality-reclaim loop **只作历史/诊断输入**；
   - 唯一 PRD authority 是 `human_input_doc/architecturePRD.md`；
   - 目标架构只允许 **L1 / L2 两层模型架构**；
   - 删除 obsolete/conflicting compatibility code，不保留 compatibility layers；
   - 文档清洗必须发生在 **L0 / Phase0**；
   - 默认并发目标 **32**，每次调用必须有 timeout；必要时网络线程层可扩到 **128**。

---

## 5. mode 判定（步骤 5）

- 当前 `phase=feature_arch_scan`
- 因此当前 `mode=scan`

结论：允许全仓扫描；**禁止**写 draft/locked 正式计划。

---

## 6A. 全仓扫描（步骤 6A）

执行命令：

```bash
rg --files
rg --files -g "*.py"
rg --files -g "*.json"
rg --files -g "*.md"
```

### 6A.1 仓库目录分层

| 分类 | 结果 |
|------|------|
| 代码 | `paper_claim_graph/` 共 27 个 Python 文件；另有 `logs.py`、`validators.py` |
| Schema/配置 | `schemas/*.json` 共 18 个；`credentials/credentials.json` 已存在 |
| 文档 | `README.md`、`ENVIRONMENT.md`、`AGENTS.md`、`docs/*.md`、`docs/cards/*` |
| 真实输入 | `paper-assets/` 当前有 10 篇论文，每篇都具备 `content.json`、`full.md`、`layout.json`、`parse-artifact-manifest.json` |
| 历史派生产物 | 每篇 `paper-assets/*/claims/claims.json` 仍存在，但只能视为 legacy sample |
| 运行产物 | `runs/` 当前共 63 个 run，其中 28 个完整 phase0~3 run、20 个 phase0-only run、10 个 invalid run |
| 工作流资产 | `.opencode/runtime/current-phase.json`、`.opencode/skills/*`、当前 card 目录 |

### 6A.2 关键扫描结论

1. 当前 repo **已经有完整执行面**，并非“从零搭建”；因此本轮是**架构重构**，不是质量回收循环续写。
2. 当前运行时配置现实：`credentials/credentials.json` 只提供 `L1` / `L2` / `OCR` / `EMBEDDING` 四组；**没有 L3 凭据**。
3. 但当前代码与 docs 仍保留大量 `L3`、`private-config-bridge`、旧兼容路径与旧质量回收叙事。
4. 当前 `paper_claim_graph` 真实架构是：
   - Phase0：规则清洗 + section/table/figure/chunk；
   - Phase1：**per-chunk** 提取；
   - Phase2：图构建 + relation + confidence；
   - Phase3：cluster + matrix + controversy。
5. 该 current-state 与 PRD authority 的主要冲突点是：
   - PRD 要求 **L0/Phase0 段落级 L1 清洗 + figure L1 并行 + pure-code assembly → prepared.md**；
   - PRD 要求 **Phase1 每篇论文 1 次 L2 全文提取**；
   - PRD 要求 **Phase2/3 仍使用 L2，不再存在 L3 层**；
   - 用户要求删除 compatibility code，而不是双轨并存。

---

## 7A. 全仓函数与入口扫描（步骤 7A）

执行命令：

```bash
rg -n "if __name__|def main|def run_" -g "*.py"
rg -n "def " -g "*.py"
rg -n "validate_input|validate_output|validate_file|setup_loggers|log_step|log_data|log_warning|@trace" -g "*.py"
```

### 7A.1 关键入口

| 文件 | 入口 / 函数 | 结论 |
|------|-------------|------|
| `paper_claim_graph/cli.py` | `run_phase0` / `run_phase1` / `run_phase2` / `run_phase3` / `run_all` / `run_private_config_bridge` / `main` | 当前统一 CLI 入口，且仍包含 compatibility bridge 命令 |
| `validators.py` | `if __name__ == "__main__"` | schema 工具入口，不是业务流水线入口 |

### 7A.2 当前函数面重点

| 模块 | 当前关键函数/职责 | 对 refactor 的意义 |
|------|------------------|--------------------|
| `paper_claim_graph/config.py` | `_read_group` / `describe_provider_sdk` / `load_config` | 当前 L3 与 compatibility 入口的根节点 |
| `paper_claim_graph/providers/llm_router.py` | `resolve_llm_route` | 当前优先级 `L2 -> L1 -> L3`，与新两层架构冲突 |
| `paper_claim_graph/phase0/clean.py` | `normalize_markdown` | 当前仅规则清洗，不是 PRD 的 L1 paragraph cleaning |
| `paper_claim_graph/phase0/sectioning.py` | `extract_sections` | 当前 section typing / priority 可复用部分语义 |
| `paper_claim_graph/phase0/figures.py` | `extract_figures` | 已有 multimodal OCR/vision 基础，但需纳入 PRD L1 并行预处理 |
| `paper_claim_graph/phase0/chunking.py` | `build_chunks` | 当前 chunk-first canonical artifact，是 PRD 偏离点 |
| `paper_claim_graph/phase1/extract_claims.py` | `extract_claims` | 当前 per-chunk + section-tier routing，是最大结构性偏离 |
| `paper_claim_graph/phase2/relation_resolution.py` | `resolve_cross_paper_relations` | 当前 relation live route 与 contradiction analysis 仍引用 L3 |
| `paper_claim_graph/phase2/confidence.py` | `build_confidence` | feedback 文本仍写 `run L3 contradiction analysis` |
| `paper_claim_graph/phase3/report.py` | `build_report` | controversy 报告 live path 仍绑定 L3 |
| `paper_claim_graph/run_manifest.py` | `create_manifest` / `merge_manifest_telemetry` | 当前 manifest / telemetry 基础设施可复用 |
| `logs.py` / `validators.py` | 日志与 schema 校验骨架 | 可作为重构复用底座 |

---

## 8A. 读取相关 Schema / 代码 / 日志 / docs（步骤 8A）

### 8A.1 已读文件

#### P0 文档

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/index.md`
- `docs/workflows.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `docs/contracts.md`

#### authority / 历史 / 当前 card

- `human_input_doc/architecturePRD.md`
- `docs/cards/2026-03-28-prd-refactor/card-v1.md`
- `docs/cards/2026-03-27-quality-reclaim/card-v3.md`
- `docs/cards/2026-03-27-paper-claim-graph/architecture-scan-v1.md`

#### 代码 / Schema

- `paper_claim_graph/cli.py`
- `paper_claim_graph/config.py`
- `paper_claim_graph/run_manifest.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/providers/ocr_router.py`
- `paper_claim_graph/phase0/clean.py`
- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase0/chunking.py`
- `paper_claim_graph/phase0/figures.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase2/build_graph.py`
- `paper_claim_graph/phase2/relation_resolution.py`
- `paper_claim_graph/phase2/confidence.py`
- `paper_claim_graph/phase3/report.py`
- `schemas/run-manifest.schema.json`
- `schemas/phase0-chunks.schema.json`
- `schemas/phase1-claims.schema.json`

#### 运行与日志证据

- `runs/0d52e858-37e8-46ca-966a-a3757d6601b9/manifest.json`
- `runs/0d52e858-37e8-46ca-966a-a3757d6601b9/logs/0d52e858-37e8-46ca-966a-a3757d6601b9/index.json`
- `runs/bf503d9a-d102-446d-8297-83fe4fa5e399/manifest.json`
- `runs/bf503d9a-d102-446d-8297-83fe4fa5e399/logs/bf503d9a-d102-446d-8297-83fe4fa5e399/index.json`
- `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/manifest.json`
- `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/logs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/index.json`

### 8A.2 PRD 与 current-state 差异诊断

| 维度 | PRD authority | 当前实现 | 结论 |
|------|---------------|----------|------|
| 模型层数 | 只允许 `L1` / `L2` | 代码与 docs 仍显式保留 `L3` | 必须删除 L3 路径 |
| Phase0 文本清洗 | L0/Phase0 段落组 `L1` 并发清洗 | `normalize_markdown()` 规则清洗 | 需要重构 |
| Figure 处理 | L1 多模态，与文本清洗并行 | OCR route 已存在 | 可复用部分能力，但要重排到 PRD 流程 |
| 组装输出 | `text.json + visuals.json -> prepared.md` | 当前无 canonical `prepared.md` | 需要新增 canonical assembly layer |
| Phase1 | 每篇论文 1 次 L2 全文提取 | 当前 per-chunk 提取 + chunk telemetry | 需要重构，不能继续沿用为 blueprint |
| Phase2 | 跨论文判断与反馈都在 L2 | 当前 relation 可用 L1/L2，矛盾分析用 L3 | 需要归一到 L2-only |
| Phase3 | controversy 报告在 L2 | 当前 `report.py` 用 L3 | 需要归一到 L2-only |
| 配置兼容层 | 删除 obsolete compatibility code | 仍存在 `private-config-bridge`、private config 兼容路径 | 需要删除 |
| 默认并发目标 | 默认 32；必要时网络线程 128；每次调用必须 timeout | 当前 phase0 默认 `min(5,paper_count)`；phase1 默认 chunk=4 / global=10 | 需要重设 |

### 8A.3 当前配置现实（已做脱敏结构探针）

| 观察项 | 结果 |
|------|------|
| `credentials/credentials.json` 顶层分组 | `L1` / `L2` / `OCR` / `EMBEDDING` |
| 当前 `L3` 凭据 | 不存在 |
| 当前运行时脱敏 provider 摘要 | `L1` live-ready；`L2` live-ready；`OCR` live-ready；`EMBEDDING` live-ready；`L3` not configured |
| 关键现实 | repo 已经朝“两层 + OCR/embedding capability”现实移动，但 code/docs 仍残留旧三层架构 |

### 8A.4 历史输入边界

| 历史材料 | 用途 | 非用途 |
|----------|------|--------|
| `docs/cards/2026-03-27-quality-reclaim/*` | 诊断旧 telemetry、旧 gate 漂移、旧 runs 的来源背景 | 不能作为本轮实现 blueprint |
| `docs/cards/2026-03-27-paper-claim-graph/architecture-scan-v1.md` | 提供上一次结构化 scan 的历史对照 | 不能覆盖当前 PRD authority |
| 旧 runs / old L3-era manifests | 诊断当前代码曾如何运行 | 不能定义 target architecture |

---

## 9A. 依赖关系表与变更触点影响表（步骤 9A）

### 9A.1 模块 / 函数依赖关系表

| 模块 / 层 | 当前依赖 | 当前职责 | 主要问题 / refactor 含义 |
|-----------|----------|----------|--------------------------|
| `human_input_doc/architecturePRD.md` | 无 | 新 refactor 唯一 authority | 必须覆盖旧 quality loop blueprint |
| 文档层 `README/ENVIRONMENT/AGENTS/docs/*` | 代码 / schema / phase 规则 | 人类契约 | 当前叙事与 PRD authority 冲突 |
| `config.py` | env / repo credentials / optional private config | provider 结构与 route 基础 | 仍保留 L3 与 compatibility semantics |
| `providers/llm_router.py` | `config.py` | LLM route 选择 | 当前优先级含 L3 |
| `providers/ocr_router.py` | `config.py` | OCR/vision route 选择 | 需与 L1 逻辑层对齐 |
| `cli.py` | config / manifest / logs / validators / 全 phases | 统一 orchestration | 当前是旧架构总入口，重构关键面 |
| `phase0/*` | `paper-assets` + OCR route | 当前基础 artifact 生成 | 缺 PRD paragraph cleaning + prepared assembly |
| `phase1/*` | phase0 chunks + section priorities + llm_router | 当前 per-chunk extraction | 与 PRD one-call-per-paper 冲突最大 |
| `phase2/*` | phase1 outputs + routing | relation / graph / confidence | 当前仍存在 L3 contradiction path |
| `phase3/*` | phase2 outputs + routing | cluster / matrix / report | 当前 report 仍存在 L3 path |
| `run_manifest.py` + `logs.py` + `validators.py` | filesystem + schema | runtime infra | 最可复用的底座 |
| `schemas/*.json` | validators | typed contracts | 需按新 artifact 族重写/升级 |
| `paper-assets/*` | 无 | immutable real inputs | 当前 10 papers 足够 scan；目标仍要支持 15+ |
| `runs/*` / `logs/*` | cli + manifests | 历史执行证据 | 仅作为诊断与未来 replay 来源 |

### 9A.2 变更触点影响表

| 触点 | 变更类型 | 原因 | 风险等级 |
|------|----------|------|----------|
| `README.md` | 重写 | 当前总叙事仍锚定旧实现与旧层数 | 高 |
| `ENVIRONMENT.md` | 重写 | 需要明确两层模型架构、timeout、并发 32/128、删除 compatibility guidance | 高 |
| `docs/index.md` | 更新 | 绑定新 card 与新阅读顺序 | 低 |
| `docs/module-dependencies.md` | 重写 | 当前依赖图描述旧 chunk-first system | 高 |
| `docs/domain-models.md` | 重写 | 新增 paragraph-group clean output / visuals / prepared doc / extraction bundle | 高 |
| `docs/validation.md` | 重写 | 删除 quality-reclaim authority 与 L3 检查项 | 高 |
| `docs/api-spec.md` | 重写 | CLI / file contract 需要对应新 PRD 架构 | 高 |
| `paper_claim_graph/config.py` | 重构 + 删除旧路径 | 去掉 L3 / private bridge / compatibility semantics | 高 |
| `paper_claim_graph/cli.py` | 大改 | 统一 orchestration 必须切到 PRD 流程 | 高 |
| `paper_claim_graph/phase0/*` | 大改 | 清洗与 prepared assembly 必须前置到 L0/Phase0 | 高 |
| `paper_claim_graph/phase1/*` | 重写 | 不能再把 chunk-first 方案当 blueprint | 高 |
| `paper_claim_graph/phase2/*` | 重构 | 归一为 L2-only reasoning | 中高 |
| `paper_claim_graph/phase3/report.py` | 重构 | 删除 L3 争议报告路径 | 中高 |
| `run_manifest.py` / `logs.py` / `validators.py` | 复用+升级 | 仍是底座，但要对齐新 artifact 名称与 telemetry | 中 |
| `schemas/*.json` | 升级/替换 | 现有 contracts 多数绑定旧阶段粒度 | 高 |
| `runs/*` | 新产物 | 新架构仍应继续写 runs，旧 runs 只作历史 evidence | 中 |

---

## 10A. 架构候选与推荐方案（步骤 10A）

### 10A.1 功能目标（一句话）

把当前仓库重构为**以 `human_input_doc/architecturePRD.md` 为唯一 authority 的两层模型（L1/L2）论文分析流水线**，并删除旧质量回收与 compatibility 方向留下的冲突路径。

### 10A.2 约束条件

1. scan 阶段禁止改业务代码。
2. 旧 quality-reclaim 材料只能做历史/诊断输入。
3. target 设计不能保留 compatibility layer。
4. target 模型架构只允许 L1 / L2 两层。
5. `credentials/credentials.json` 当前现实必须纳入考虑，且不能泄露 secret。
6. 文档清洗必须发生在 L0 / Phase0。
7. 默认并发目标是 32；每次调用必须有 timeout；必要时网络线程层可到 128。

### 10A.3 候选 A：最小改动地压缩当前 chunk-first 流水线

**描述**

- 保留现有 `phase0 -> chunk -> phase1 per-chunk extraction -> phase2 -> phase3` 主体。
- 仅删除 L3、压缩路由优先级、补一点 docs。

**优点**

- 代码改动面最小。
- 对当前 runs / schema 破坏最少。

**缺点**

- 与 PRD authority 的 **prepared.md + full-paper single L2 extraction** 正面冲突。
- 实际上继续把旧 quality-reclaim / chunk-first 方向当 blueprint。
- 仍会遗留大量“旧形态残留”。

**结论**

- **不推荐**。

### 10A.4 候选 B：PRD-aligned clean-slate refactor on top of current infra（推荐）

**描述**

- 复用 `paper-assets`、`logs.py`、`validators.py`、`run_manifest.py`、schema/CLI 基础。
- 按 PRD 重排执行链：
  1. **L0 / Phase0a**：paragraph-group split + L1 并发清洗；
  2. **L0 / Phase0b**：figure/image multimodal L1 并行理解；
  3. **Assembly**：纯代码生成 canonical prepared document；
  4. **Phase1**：每篇论文 1 次 L2 全文提取 extraction bundle；
  5. **Phase2**：L2-only 跨论文关系 + 图构建 + 置信传播 + 反馈；
  6. **Phase3**：L2-only 聚类 / matrix / controversy output。
- 删除 L3 与 private-config bridge 等 obsolete compatibility code。

**优点**

- 与唯一 authority 完整一致。
- 可以清晰执行“两层模型架构 + 不保留 compatibility layer”。
- 仍可复用当前真实 corpus、run/log/schema/validator 基础设施。

**缺点**

- Phase0/Phase1 改动面大。
- 需要迁移 schema / docs / telemetry / regression targets。

**结论**

- **推荐**。

### 10A.5 候选 C：双轨过渡（旧路径 + 新 PRD 路径并存）

**描述**

- 保留旧 chunk-first 代码，同时新增一套 PRD path，通过开关选择。

**优点**

- 短期回退更容易。

**缺点**

- 与“删除 obsolete/conflicting compatibility code、不保留 compatibility layers”直接冲突。
- docs、schema、execute、test、replay 会被双轨复杂度拖垮。

**结论**

- **应直接排除**。

### 10A.6 推荐方案

**推荐方案名**：候选 B — **PRD-aligned clean-slate refactor on top of current infra**

**推荐原因**：

1. 唯一同时满足 `PRD authority`、`L1/L2-only`、`delete compatibility code`、`quality-reclaim superseded` 四个硬约束。
2. 允许保留当前 repo 已经积累的真实基础设施，而不继续沿用错误的 execution blueprint。
3. 便于在 draft 阶段把并发目标（默认 32 / 网络线程 128 / mandatory timeout）写成正式计划，而不是局部参数修补。

### 10A.7 初步 scope

1. 文档层：全面重写 P0 docs 叙事。
2. 配置/路由层：删除 L3 与 compatibility 桥接路径，统一到两层模型架构。
3. Phase0：引入 paragraph-group cleaning、visual extraction、assembly output。
4. Phase1：改为 full-paper L2 extraction bundle。
5. Phase2/3：保留 graph/report 方向，但所有 live reasoning 归一到 L2。
6. Schema/manifest/logging：对齐新 canonical artifacts 与新 timeout/concurrency policy。

### 10A.8 主要风险

| 风险 | 说明 | 缓解思路 |
|------|------|----------|
| Phase0/Phase1 结构重写量大 | 当前 chunk-first 与 PRD 目标差异最大 | draft 中必须按 slice 切分，不走一次性大爆改 |
| OCR 与 L1 逻辑层边界 | 当前现实仍有 `OCR` 单独配置组 | architecture review 需确认是否并入逻辑 L1 层表达 |
| 旧 runs / replay 兼容性 | 新 artifact 族会改变 | 仅保留历史 runs 为诊断输入；后续 replay 重新建立 |
| docs 与代码不同步 | 当前 docs 已有大量旧路径 | draft 必须把 P0 docs 作为先行闭环内容 |

---

## 11A. 写入 scan 产物（步骤 11A）

已写入当前 `card_dir`：

- `docs/cards/2026-03-28-prd-refactor/architecture-scan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/repo-map.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/dependency-map.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/affected-files.json`
- `docs/cards/2026-03-28-prd-refactor/card-v1.md`（已由 placeholder 升级为 scan shell；**不是** draft/locked plan）

---

## 12A. 完整 scan 结论（步骤 12A）

### 12A.1 结论

1. 当前仓库已有真实可运行流水线，但它体现的是**被用户显式 supersede 的旧方向**。
2. 本轮 refactor 不应继续围绕 quality-reclaim loop 或 chunk-first pipeline 修补，而应转向 **PRD-aligned 两层模型架构**。
3. 推荐在 `feature_arch_review` 选择 **候选 B**，并把以下 review 决策写入 review 产物：
   - 选定 PRD-aligned clean-slate refactor；
   - 明确 L3 与 private-config compatibility 路径全部删除；
   - 明确 L0/Phase0 cleaning + prepared document assembly 为 canonical path；
   - 明确默认并发 32、mandatory timeout、网络线程层可扩到 128；
   - 明确旧 quality-reclaim 仅保留为历史诊断输入。

### 12A.2 进入 `feature_arch_review` 前是否仍缺前置要求？

**不缺 scan 阶段必需产物。**

当前仍待 `feature_arch_review` 完成的事项仅有：

1. 在 review 中正式确认推荐架构选项；
2. 明确是否把当前 `OCR` 配置组在逻辑层归入 `L1` 表达；
3. 确认删除列表（L3、private-config-bridge、其他 compatibility code/doc）；
4. 确认 draft 阶段的正式 scope 边界。

---

## 检查点

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已读文件包含 README.md / ENVIRONMENT.md / AGENTS.md
- [x] 已明确当前 mode
- [x] mode=scan 时已完成全仓扫描结果
- [x] mode=scan 时已输出依赖关系表与变更触点影响表
- [x] mode=scan 时已写入 `architecture-scan-v1.md` 与 `artifacts/*.json`
- [ ] mode=draft 时已读取当前 card 目录既有产物（当前不适用）
- [ ] mode=draft 时已填写文档优先级表，且 P0 完整（当前不适用）
- [ ] mode=draft 时已创建或升级正式 card（当前不适用）
- [ ] mode=draft 时已写入 `artifacts/validation-targets.json`（当前不适用）
- [ ] mode=draft 时已写入 `git-management-vN.md`（当前不适用）
- [ ] mode=draft 时已输出计划锁定状态（PLAN_LOCKED）（当前不适用）
