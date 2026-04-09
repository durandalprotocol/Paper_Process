# Architecture Scan v1 — All-LLM v2/v3 Replan

## 0. 扫描元信息

| 项目 | 值 |
|------|----|
| 工作目录 | `/e/Workspace/LLM_process` |
| 虚拟环境 | `.venv` 已存在，`.venv/Scripts/python.exe` 已存在，`VIRTUAL_ENV` 未预激活 |
| 当前 workflow | `feature_change` |
| 当前 phase | `feature_arch_scan` |
| 当前 mode | `scan` |
| 当前 card_dir | `docs/cards/2026-03-30-all-llm-v2-v3-replan` |
| 当前 card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md` |
| authority 1 | `human_input_doc/20260328-quality_/architecturePRD-v2.md` |
| authority 2 | `human_input_doc/20260328-quality_/20260328-quality-v3.md` |
| authority 3 | `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md` |
| 历史诊断输入（非 binding） | `docs/cards/2026-03-29-phase0-2-quality-upgrade/*` |
| 推荐 selected_option | `Option M2 — Staged hybrid migration to DB-first all-LLM architecture` |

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

- `.venv` 已找到
- `.venv/Scripts/python.exe` 已找到
- `VIRTUAL_ENV` 未预激活；后续真实命令仍需显式使用 `.venv/Scripts/python.exe`

---

## 3. 读取 `.opencode/runtime/current-phase.json`（步骤 3）

已读取：`.opencode/runtime/current-phase.json`

| 字段 | 结果 |
|------|------|
| `workflow` | `feature_change` |
| `phase` | `feature_arch_scan` |
| `card_dir` | `docs/cards/2026-03-30-all-llm-v2-v3-replan` |
| `card_path` | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md` |
| `architecture_selected` | `false` |
| `selected_option` | `null` |
| `ask_allowed` | `false` |
| `feature_plan_session_id` | 文件中不存在；当前不阻塞 scan |

判定：当前 phase 合法，且必须执行 `mode=scan`。

---

## 4. 读取 README.md / ENVIRONMENT.md / AGENTS.md / authority docs（步骤 4）

已读取：

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/index.md`
- `docs/workflows.md`
- `docs/module-dependencies.md`
- `docs/contracts.md`
- `docs/domain-models.md`
- `docs/validation.md`
- `schemas/human_acceptance_contract.schema.json`
- `human_input_doc/20260328-quality_/architecturePRD-v2.md`
- `human_input_doc/20260328-quality_/20260328-quality-v3.md`
- `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
- `docs/cards/2026-03-29-phase0-2-quality-upgrade/architecture-scan-v1.md`（diagnostic only）

提取结论：

1. 当前 repo 文档 authority 仍停留在旧 `architecturePRD.md + quality-v2 + file-first canonical chain`。
2. 新 authority stack 已实质变更为：**全 LLM 多阶段架构 + PostgreSQL SoT + pgvector + FinalClaims/Evidences/Entities/cross-paper/final output 的更硬结果验收**。
3. 旧 `2026-03-29-phase0-2-quality-upgrade` card 只能作为风险与历史诊断输入，**不能**作为本轮绑定架构。
4. 本轮不是“补几个字段”，而是要判断：现有代码库应以何种迁移策略承接 `Phase 1A/1B/1C/1D + DB-first phase boundaries + pgvector + review_report/final_output`。
5. scan 阶段允许全仓扫描，但**不锁定计划**、不进入 execute/test 结论。

---

## 5. mode 判定（步骤 5）

- 当前 `phase=feature_arch_scan`
- 因此当前 `mode=scan`

结论：允许全仓扫描；禁止 draft / execute / test 级业务代码修改。

---

## 6A. 全仓扫描（步骤 6A）

执行命令：

```bash
rg --files
rg --files -g "*.py"
rg --files -g "*.json"
rg --files -g "*.md"
```

### 6A.1 仓库切片

| 分类 | 直接相关范围 | 结论 |
|------|--------------|------|
| 代码 | `paper_claim_graph/cli.py`、`config.py`、`run_manifest.py`、`phase0/*`、`phase1/*`、`phase2/*`、`phase3/*`、`providers/*`、`logs.py`、`validators.py` | 当前运行主干全部位于文件型 pipeline |
| Schema/配置 | `schemas/*.json`、`opencode.json`、`requirements.txt` | 现有 schema 只覆盖 file artifacts，无 DB schema / vectors schema |
| 文档 | `README.md`、`ENVIRONMENT.md`、`AGENTS.md`、`docs/*`、旧 cards | 文档 authority 仍描述旧 file-first canonical runtime |
| 真实输入 | `paper-assets/*` | 当前可用真实论文输入为 10 篇 corpus |
| 真实运行证据 | `runs/*` | 已有大量 file-based run 证据，可作为 migration replay/test 诊断输入 |

### 6A.2 扫描统计

| 指标 | 结果 |
|------|------|
| 总文件数（排除 `.git/.venv`） | `4405` |
| Python 文件数 | `29` |
| JSON 文件数 | `2608` |
| Markdown 文件数 | `438` |
| `paper-assets` 论文数 | `10` |
| `runs` 目录数 | `152` |
| 完整 phase0~3 run 数 | `58` |
| phase0-only run 数 | `35` |
| invalid runs | `21` |

### 6A.3 全仓扫描关键结论

1. 当前 repo **不是 greenfield**；CLI、schema validator、run manifest、logs、paper corpus、旧 run inventory 都可复用。
2. 但当前主架构仍是 **filesystem-first**：`paper-assets -> runs/<run_id>/papers/... -> graph/phase2 -> reports/phase3`。
3. 当前代码没有 PostgreSQL repository 层、迁移系统、DB-backed resume、pgvector ANN、Phase1A/1B/1C/1D 分层模块。
4. 当前 phase1 仍是 `prepared.md -> reconstruction -> chunk-first extract_claims/evidences/entities -> extraction.json`，与 `architecturePRD-v2.md` 的 **1A/1B/1C/1D 多段闭环** 不一致。
5. 当前 phase3 仅有 `clusters/matrix/controversy-report`，缺少 authority v3 明确要求的 **review_report / final_output / FinalClaims 主体语义**。

---

## 7A. 全仓函数与入口扫描（步骤 7A）

执行命令：

```bash
rg -n "if __name__|def main|def run_" -g "*.py"
rg -n "def " -g "*.py"
rg -n "validate_input|validate_output|validate_file|setup_loggers|log_step|log_data|log_warning|@trace" -g "*.py"
```

### 7A.1 关键入口

| 文件 | 入口 / 函数 | 与本任务的关系 |
|------|-------------|----------------|
| `paper_claim_graph/cli.py` | `run_phase0` / `run_phase1` / `run_phase2` / `run_phase3` / `run_all` | 当前全链路 orchestrator |
| `paper_claim_graph/cli.py` | `_build_text_artifact` / `_build_visuals_artifact` / `_build_prepared_markdown` | 当前 phase0 file artifacts 组装逻辑 |
| `paper_claim_graph/phase1/extract_claims.py` | `extract_claims` | 当前 chunk-first claim 抽取入口 |
| `paper_claim_graph/phase1/extract_evidence.py` | `extract_evidences` | 当前 evidence 从 claim/chunk 派生，不是 retrieval-based final evidence closure |
| `paper_claim_graph/phase1/extract_entities.py` | `extract_entities` | 当前 entity 仍是 surface-driven normalization |
| `paper_claim_graph/phase2/relation_resolution.py` | `resolve_cross_paper_relations` | 当前 phase2 只对 claim pair 做 relation 判定；无 Phase1B/1D recall substrate |
| `paper_claim_graph/phase2/confidence.py` | `build_confidence` | 当前为 file artifact 上的数学传播 |
| `paper_claim_graph/phase3/cluster.py` / `report.py` | `build_clusters` / `build_report` | 当前 phase3 没有 review_report/final_output 汇总面 |
| `paper_claim_graph/run_manifest.py` | `create_manifest` / `load_manifest` | 当前 run authority 在 JSON manifest，不在 DB |

### 7A.2 入口级扫描结论

1. 现有入口严格绑定文件路径，**没有 DB phase boundary 抽象层**。
2. `run_manifest.py` 只有 filesystem workspace / JSON manifest 能力；`invalid_run` 与 `blocked_after_phase` 也只记在文件里。
3. `extract_evidences.py` 明确表明当前 evidence 更偏 claim 派生：每 claim 构造 evidence，stance 规则化判断，无法满足 v3 的 `all evidence for each FinalClaim` 要求。
4. `relation_resolution.py` / `cluster.py` 仍围绕当前 claim records，而不是 `FinalClaims[] + ReviewNotes[] + DB-backed recall`。

---

## 8A. 读取相关 Schema / 代码 / 日志 / docs（步骤 8A）

### 8A.1 已读代码 / schema / 运行证据

- `paper_claim_graph/cli.py`
- `paper_claim_graph/run_manifest.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_evidence.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `paper_claim_graph/phase2/build_graph.py`
- `paper_claim_graph/phase2/relation_resolution.py`
- `paper_claim_graph/phase2/confidence.py`
- `paper_claim_graph/phase3/cluster.py`
- `paper_claim_graph/phase3/report.py`
- `schemas/phase1-extraction.schema.json`
- `schemas/phase3-clusters.schema.json`
- `schemas/phase3-report.schema.json`
- `docs/cards/2026-03-29-phase0-2-quality-upgrade/architecture-scan-v1.md`

### 8A.2 当前 file/data-flow vs `architecturePRD-v2.md`

| authority 目标 | 当前 repo 实现 | 差距判断 |
|---|---|---|
| Phase0 0A/0B/0C/0D/0E：物理预切 + 三通道并行 + 机械合并，输出 `FusedChunks[]` / `CleanTables[]` / `CleanImages[]` | 当前 phase0 输出 `text.json`、`visuals.json`、`prepared.md`，内部是 `sectioning/tables/figures/chunking`；没有显式 `text_blocks/raw_tables/raw_images/block_index/clean_texts/clean_tables/clean_images/fused_chunks` artifact family | **高差距** |
| Phase1A：L1 宽口径粗提取 `RawClaims[]` | 当前 phase1 直接从重建 chunks 生成 final-ish `claims/evidences/entities` bundle | **缺失** |
| Phase1B：embedding + ANN Top10 + coverage gap + supplement claims + cross-paper clusters | repo 中无 embedding 调用链、无 ANN index、无 cluster recall、无 supplement_claims / cross_clusters 实体 | **完全缺失** |
| Phase1C：L2 合并精炼到 `MergedClaims[] + Evidence[] + Entity[]` | 当前 phase1 无 `merged_claims` 层，直接 bundle 输出 | **缺失** |
| Phase1D：L2 审核、Top5 重新召回、`FinalClaims[] + ReviewNotes[]` | 当前 repo 无 review_results / review_notes / final_claims family | **完全缺失** |
| Phase2 以 `FinalClaims` 为输入做 graph + L2 cross-paper judgement + confidence propagation | 当前 phase2 直接消费 `extraction.json` 中 claims/evidences/entities | **中高差距** |
| Phase3 包含 claim clusters / matrix / controversy report / review report / final output | 当前 phase3 只有 `clusters.json` / `matrix.json` / `controversy-report.json` | **中高差距** |

### 8A.3 当前 storage/run/snapshot/restart model vs `StorgePRD-v1-redacted.md`

| storage authority 目标 | 当前 repo 实现 | 差距判断 |
|---|---|---|
| PostgreSQL 是 Single Source of Truth | 当前 `runs/<run_id>` JSON/MD 文件即权威运行产物 | **根本冲突** |
| 每 phase 先写 DB 再 dump JSON 快照 | 当前直接写 JSON/MD 到文件系统 | **完全缺失** |
| 断点续跑从 DB 读 status / 上游表，不依赖文件系统 | 当前 resume 依赖 `manifest.json` + 既有 artifact 路径 | **完全缺失** |
| pgvector 保存 embeddings 与 ANN 索引 | 当前 repo 无 pgvector / DB vectors / ANN repository | **完全缺失** |
| 业务表按 `meta/phase0/phase1/vectors/phase2/phase3` 分 schema | 当前 repo 无 DB schema / migrations | **完全缺失** |
| JSON 只是只读 snapshot 投影 | 当前 JSON 是 runtime authority 本体 | **根本冲突** |

### 8A.4 当前 output contracts vs `20260328-quality-v3.md`

| v3 验收目标 | 当前 repo 可见面 | 差距判断 |
|---|---|---|
| FinalClaims 必须逐条可溯源、完整、去重、限定保留、source_papers 准确 | 当前没有 `FinalClaims[]` 主体；只有 phase1 `claims[]` 和 phase3 representative cluster text | **结构性阻断** |
| 每个 FinalClaim 的所有证据都要被提取，stance 要准确 | 当前 `extract_evidences.py` 为每 claim 派生 evidence，无法证明 all-support/contradict/partial 完备性 | **结构性阻断** |
| Entities 要完整、归一化正确、类型正确 | 当前 entity 提取仍是 surface-form + top20 cutoff | **高差距** |
| 跨论文关系需 AGREE/CONTRADICT/REFINE/INDEPENDENT 准确，且矛盾不得漏检 | 当前 phase2 有 relation body，但输入不是 FinalClaims，且缺少 ANN/cluster-backed recall substrate | **中高差距** |
| 置信度需与多篇支持/矛盾 evidence 一致 | 当前 confidence 在当前 claim graph 上可算，但不具备 FinalClaim-level evidence basis | **中高差距** |
| 最终输出需 comparison matrix、controversy report、review report、global no-miss / no-hallucination | 当前缺 `review_report` 与 `final_output`；也无 FinalClaim-level completeness proof | **结构性阻断** |

### 8A.5 repo-vs-authority gap matrix

| 主题 | 当前 repo | authority 目标 | gap 级别 | scan 结论 |
|------|-----------|----------------|----------|-----------|
| Runtime SoT | filesystem-first runs | PostgreSQL SoT + JSON snapshots | Critical | 不能按 incremental patch 处理 |
| Phase boundaries | `phase0 -> phase1 -> phase2 -> phase3` file artifacts | `phase0 -> 1A -> 1B -> 1C -> 1D -> 2 -> 3` DB-first | Critical | 需要结构性重排 |
| Retrieval/embeddings | 几乎无 | embedding + pgvector ANN 是 Phase1B/1D 核心 | Critical | 新增基础设施必需 |
| Final review loop | 无 Phase1D | FinalClaims + ReviewNotes | Critical | 必须新增 |
| Output contract | extraction/graph/clusters/report | FinalClaims/Evidences/Entities/final outputs | High | schema/runtime/docs 均需更新 |
| Resume model | manifest.json + file artifacts | DB status driven resume | Critical | runner/persistence 必须重构 |
| JSON role | runtime authority | DB snapshot projection | Critical | snapshot 策略需反转 |

### 8A.6 PostgreSQL SoT + pgvector + DB-first phase boundaries 的直接影响

1. **repo 结构**：需要新增 `migrations/`、`db/connection.py`、`db/repositories/*`、`snapshot.py`、`vector_repo`，并将现有 phase 逻辑与 IO 解耦。
2. **runner / CLI**：当前 `cli.py` 直接拼装文件路径；目标需要先建 / 恢复 `meta.runs`，再按 DB progress 驱动 phase/subphase。
3. **持久化**：`run_manifest.py` 不再是唯一运行权威，而应退为 JSON summary / snapshot descriptor；主状态进入 DB。
4. **snapshot 策略**：JSON 不能再先写后读；必须改为 `DB commit -> SELECT -> snapshot dump`，保证 runs/ 只是 DB 投影。
5. **phase 输入输出**：各 phase 不再从上游 JSON 读取，而是从 DB repository 读取；JSON 只用于调试、人工审阅、回归 diff。
6. **ANN / embedding**：当前 phase2/phase3 关系判定前缺少 retrieval substrate；pgvector 会直接改变 phase1/phase2 的输入组织方式。
7. **restart / resume**：当前 based-on-files 的恢复逻辑不足以满足 storage PRD；必须引入按 `run_id + status` 的幂等 upsert 和恢复点判定。

---

## 9A. 依赖关系表与变更触点影响表（步骤 9A）

### 9A.1 模块 / 函数依赖关系表

| 上游 | 下游 | 当前依赖 | authority 影响 |
|------|------|----------|----------------|
| `paper-assets/*` | `cli.run_phase0` | 直接读 `content.json/full.md/images/parse manifest` | 输入源可保留，但 phase0 子产物需改为 DB-first |
| `cli.run_phase0` | `text.json/visuals.json/prepared.md` | 直接文件写出 | 将改为 phase0 表 + snapshot |
| `prepared.md` | `run_phase1 -> extract_claims/evidences/entities` | 从 prepared 重建 chunks 再抽取 | 将拆为 1A/1B/1C/1D，不再只有单 bundle |
| `extract_claims` | `extract_evidences` / `extract_entities` | claim surface 直接驱动 evidence/entity | 将改为 merged/final claim + retrieval-backed evidence/entity closure |
| `extraction.json` | `phase2 build_graph / relation_resolution / confidence` | 当前 phase2 authority | 将被 `final_claims/final_evidences/final_entities` 取代 |
| `relations.json` | `phase3 cluster / matrix / report` | 当前 phase3 依据 relation items | 仍可保留概念，但输入语义升级为 FinalClaim graph |
| `run_manifest.py` | 全阶段 resume / telemetry | 文件 manifest 权威 | 将退为 snapshot summary，DB 成为主权威 |

### 9A.2 变更触点影响表

| 触点组 | 影响文件 / 目录 | 影响性质 | 风险 |
|--------|------------------|----------|------|
| Docs authority reset | `README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/contracts.md`、`docs/validation.md` | 需要改写 canonical architecture 描述 | 若不先改，execute/test 会继续引用旧 authority |
| DB foundation | `migrations/*`、新 `paper_claim_graph/db/*`、`config.py` | 新增 PostgreSQL / pgvector runtime substrate | 若缺，无法承接 storage PRD |
| Runner/orchestration | `cli.py`、`run_manifest.py`、潜在 `orchestrator/*` | phase/subphase 与 resume 模型重构 | 风险最高 |
| Phase0 split | `phase0/*` | 从 file-assembler 过渡到 0A~0E DB-first outputs | 中高风险 |
| Phase1 redesign | 新 `phase1a/*`、`phase1b/*`、`phase1c/*`、`phase1d/*` 或在现目录重构 | 当前最大架构 delta | 最高风险 |
| Phase2/3 contract upgrade | `phase2/*`、`phase3/*`、schemas | 输入从 claims bundle 升级为 final-claim graph | 中高风险 |
| Validator/schema layer | `schemas/*.json`、`validators.py` | 新增 DB snapshot 与 final output contracts | 中风险 |

---

## 10A. 架构候选与推荐方案（步骤 10A）

### 10A.1 功能目标（一句话）

在当前代码库基础上，为新的 authority stack 落地 **DB-first 的全 LLM 多阶段论文结论抽取系统**，最终输出可被 `20260328-quality-v3.md` 审核的 `FinalClaims/Evidences/Entities/cross-paper/final outputs`。

### 10A.2 约束条件

1. 三份 human docs 是正式上游约束。
2. 当前 scan 是新 workflow 实例，不延续旧 card 的绑定方案。
3. 允许 full repo scan，但本阶段不实现业务代码。
4. 必须默认追求当前阶段约束下的 **最优实现（最优实现）**，不是“先小补丁凑合”。
5. 现有 CLI / logs / validators / corpus / runs 是资产，但不是更高 authority。

### 10A.3 候选方案

| 选项 | 名称 | 描述 | 优点 | 主要问题 |
|------|------|------|------|----------|
| M1 | Incremental file-pipeline patching | 在当前 `phase0/phase1/phase2/phase3` file-first 流水线上逐步补 embedding、review、final outputs | 变更面看似小 | 与 PostgreSQL SoT、DB-first boundaries、JSON snapshot role 根本冲突；会留下大量 adapter debt |
| M2 | **Staged hybrid migration to DB-first all-LLM architecture** | 保留现有 repo、CLI、logs、validators、paper corpus、cards/workflow discipline；新增 DB/migrations/repositories/vector layer，按阶段把 runtime authority 从文件迁到 DB，并重构 1A/1B/1C/1D | 兼顾现实复用与 authority 对齐；适合分阶段 execute | 需要明确 transitional dual-write / snapshot policy，架构改动仍然很大 |
| M3 | Clean-slate replatform | 新建 package/tree，基本只复用 corpus 与 docs discipline | 架构最干净 | 对当前 repo 资产复用最差；风险高；不必要地扩大本轮范围 |

### 10A.4 推荐方案

**推荐：`Option M2 — Staged hybrid migration to DB-first all-LLM architecture`**

### 10A.5 为什么 M2 是本轮最优实现（最优实现）

1. 它正面承认：**这不是纯 incremental migration**，因为 storage authority、phase boundaries、embedding/ANN、Phase1D、final output contracts 都已变更。
2. 它也避免无谓 clean-slate：当前 repo 的 CLI、validators、logging、paper corpus、run inventory、docs-first/card-first workflow 仍然有价值。
3. 它能把“broader architectural replan”的设计要求落到“可执行的 staged migration”上：设计上重排，实施上分阶段。
4. 对 scan 阶段而言，M2 在 authority 对齐与实施可行性之间平衡最好，因此是**当前阶段约束下的最优实现**。

### 10A.6 对“这轮属于哪类迁移”的明确判断

- **不是**：incremental migration on current codebase
- **是**：**staged hybrid migration**
- 补充说明：其背后需要 **architectural replan 级设计**，但不建议以 clean-slate repo 重建方式执行

### 10A.7 docs / contracts / runtime pointers 的后续更新影响

若采用 M2，后续至少需要更新：

| 类别 | 需要更新的指针 / 文档 / 契约 |
|------|-------------------------------|
| 顶层 authority docs | `README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/contracts.md`、`docs/validation.md` |
| workflow/card 产物 | 当前 card、后续 `validation-targets.json`、`git-management-vN.md`、replay inputs、test reports |
| schema/contracts | `schemas/run-manifest.schema.json`、phase0/phase1/phase2/phase3 contracts，新增 final outputs / review report / DB snapshot contracts |
| runtime pointers | CLI phase/subphase naming、manifest semantics、resume strategy、run directory snapshot layout、provider summary 描述 |
| DB/runtime config | 新增 `DATABASE_URL` / pgvector / migrations / connection pool / snapshot policy 文档 |

### 10A.8 scan-only evidence vs 仍未知项

| 类型 | 已有 scan 证据 | 仍未知直到 execute/test |
|------|---------------|--------------------------|
| 架构差距 | 已明确识别 file-first vs DB-first、phase1 single bundle vs 1A/1B/1C/1D、无 pgvector、无 FinalClaims 主体 | 实际迁移复杂度与最佳切分顺序 |
| 运行资产可复用性 | 已确认 CLI/logs/validators/corpus/runs 可复用 | 复用后是否会引入过多 adapter debt |
| quality-v3 契约差距 | 已确认 FinalClaims/Evidences/Entities/review_report/final_output 缺口 | 新实现能否在真实 run 上通过 v3 全量验收 |
| storage PRD 差距 | 已确认当前没有 PostgreSQL/pgvector/repositories/migrations | execute 后 DB 性能、resume 稳定性、snapshot correctness |
| replay/test 边界 | scan 已识别未来需要 DB snapshots + real-source regression | formal non-replay acceptance 结果 |

---

## 11A. 写入 scan 产物（步骤 11A）

已写入：

- `docs/cards/2026-03-30-all-llm-v2-v3-replan/architecture-scan-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/prd-alignment-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/optimality-review-v1.md`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/repo-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/dependency-map.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/affected-files.json`
- `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`

说明：本次 scan **不锁定计划**，`PLAN_LOCKED=false` 仍然成立。

---

## 12A. 完整 scan 报告（步骤 12A）

### 推荐结论

- 推荐方案：`Option M2 — Staged hybrid migration to DB-first all-LLM architecture`
- 当前判断：本轮应作为 **staged hybrid migration** 推进
- scan does **not** lock the plan

### top blockers / gaps

1. 当前 runtime authority 仍是 filesystem，而非 PostgreSQL SoT
2. 完全缺失 pgvector / embedding / ANN recall substrate
3. 当前 phase1 没有 1A/1B/1C/1D，无法对齐 `FinalClaims + ReviewNotes`
4. 当前 output contracts 不能承接 quality-v3 的 FinalClaims/Evidences/Entities/final outputs 验收
5. 当前 runner/resume/snapshot 模型与 storage PRD 根本不一致

### scan 阶段结论

当前 scan 已足以支撑 `scope=scan` 的 PRD audit 与后续 `feature_arch_review`：

- authority 已按新三份 human docs 对齐
- repo-vs-authority 差距已显式落表
- 候选方案与推荐方案已明确
- PostgreSQL SoT + pgvector + DB-first boundaries 的结构影响已明确
- 已显式区分 scan-only evidence 与 execute/test 未知项

## 13. 检查点

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已读文件包含 README.md / ENVIRONMENT.md / AGENTS.md
- [x] 已明确当前 mode
- [x] mode=scan 时已完成全仓扫描结果
- [x] mode=scan 时已输出依赖关系表与变更触点影响表
- [x] mode=scan 时已写入 `architecture-scan-v1.md` 与 `artifacts/*.json`
- [x] 已显式注明 scan does not lock the plan
