# Paper Claim Graph Card v2

## 0. 标题与主题

- 标题：`Paper Claim Graph — Feature Plan Draft`
- 主题：`paper-claim-graph`
- 日期：`2026-03-27`
- workflow：`feature_change`
- 当前 phase：`feature_plan_draft`
- 当前 mode：`draft`
- selected_option：`Artifact-First Batch Pipeline`
- PLAN_LOCKED=true

## 1. 当前版本与上一版本关系

- 当前版本：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- 上一版本：`docs/cards/2026-03-27-paper-claim-graph/card-v1.md`
- 关系说明：`card-v1.md` 是 scan 阶段轻壳 card；`card-v2.md` 基于 `architecture-scan-v1.md`、`architecture-review-v1.md`、`artifacts/repo-map.json`、`artifacts/dependency-map.json`、`artifacts/affected-files.json` 与 P0 文档阅读结果，升级为可进入后续 replay_build / execute / test 审查链路的正式 feature 计划卡。

## 2. 规划输入与已读产物

### 2.1 当前 card 目录既有产物

- `docs/cards/2026-03-27-paper-claim-graph/architecture-scan-v1.md`
- `docs/cards/2026-03-27-paper-claim-graph/architecture-review-v1.md`
- `docs/cards/2026-03-27-paper-claim-graph/card-v1.md`
- `docs/cards/2026-03-27-paper-claim-graph/artifacts/repo-map.json`
- `docs/cards/2026-03-27-paper-claim-graph/artifacts/dependency-map.json`
- `docs/cards/2026-03-27-paper-claim-graph/artifacts/affected-files.json`

### 2.2 P0 文档与契约输入

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/index.md`
- `docs/workflows.md`
- `docs/module-dependencies.md`
- `docs/contracts.md`
- `docs/domain-models.md`
- `docs/logging.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `docs/openapi.md`
- `docs/cards/README.md`
- `.opencode/runtime/current-phase.json`

## 3. Feature 目标与范围

### 3.1 功能目标

在当前模板仓库上落地一个**面向 `paper-assets/<paper_id>/parse/mineru/full.md + images/` 的批处理式 paper claim graph 系统**：使用统一 CLI 和 typed artifacts，按 Phase0→Phase1→Phase2→Phase3 执行，并把运行态输出固定写入 `runs/<run_id>/`。

### 3.2 范围边界

1. MVP 执行范围以当前 `paper-assets/` 中**现有 10 篇 papers** 为准。
2. 模块边界、run manifest、Schema 与 CLI 设计必须保持**可扩展到 15+ papers**，不得把 10 篇写死进核心实现。
3. `paper-assets/` 是真实输入源；`runs/` 是真实运行产物根目录；两者边界不可混淆。
4. 现有 `paper-assets/*/claims/claims.json` 只能作为对照样本，不作为目标系统的 canonical 输出。
5. 本次 MVP 不新增 HTTP 服务；对外接口以 CLI / 文件契约为主，`openapi/openapi.yaml` 保持模板 health 基线不扩展。

### 3.3 安全与配置边界

1. `human_input_doc/OCR.txt` 与 `human_input_doc/LLM_rules.txt` 中的明文 provider/base_url/api key **绝不入 repo**。
2. 所有 provider 配置只允许通过**环境变量**或**本地私有配置**加载。
3. 允许进入执行链路的配置结构仅限：`L1_*`、`L2_*`、`L3_*`、`OCR_*`、`EMBEDDING_*`；card、artifacts、docs 中只记录结构，不记录真实值。
4. replay build 与 execute/test 只允许引用脱敏后的配置结构说明，不允许生成任何明文 secret 快照。

## 4. 文档优先级表

> `状态=已完成` 表示**规划已明确且可锁定**，不是指文件已在本次 draft 阶段被实际修改。

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新计划 | P0 | 已完成 | 补充 paper claim graph 目标、目录结构、CLI 入口、`paper-assets/`→`runs/` 边界、10 篇 MVP 与 15+ 可扩展约束。 |
| AGENTS.md 更新计划 | P0 | 已完成 | 保持现有 phase/card/replay 规则不变；执行阶段仅做一致性校对，不新增隐藏 delegation 或新 phase。 |
| ENVIRONMENT.md 更新计划 | P0 | 已完成 | 增加 `L1/L2/L3/OCR/EMBEDDING` 环境变量结构、本地私有配置边界、无明文 key 规则、provider 排障入口。 |
| docs/* 更新计划 | P0 | 已完成 | `docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md` 必须闭环；`docs/openapi.md` 说明保持最小 health 合同。 |
| Schema 更新计划 | P1 | 已完成 | 新增 Phase0~3、paper manifest、run manifest 等 Schema，并明确 validators 接入点。 |
| 代码修改计划 | P1 | 已完成 | 新增 `paper_claim_graph/` 业务包与 CLI/config/run manifest/phase modules；仅最小扩展 `logs.py`、`validators.py`。 |
| 真实命令测试计划 | P1 | 已完成 | 使用真实 CLI / `python -m ...` 命令；禁止 pytest 充当主验证路径。 |
| Replay 构建输入计划 | P1 | 已完成 | replay 只允许基于真实 `paper-assets`、真实 `runs/<run_id>`、脱敏配置结构与 validation targets 构建。 |

## 5. 计划正文

### 5.1 推荐执行顺序

1. **文档与契约先行**：先完成 README / ENVIRONMENT / docs 的边界澄清，再落 Schema 与模块骨架，避免实现先行导致契约漂移。
2. **配置与运行骨架**：建立 `paper_claim_graph/config.py`、`paper_claim_graph/run_manifest.py`、`paper_claim_graph/cli.py`，确保从第一步起就有安全配置入口与真实命令入口。
3. **Phase0 优先落地**：先把 `full.md`、`images/`、`layout.json`、`parse-artifact-manifest.json` 转成 schema-valid 的清洗 / 章节 / table / figure / chunk typed artifacts。
4. **Phase1 再接入 LLM 路由**：在 Phase0 artifact 稳定后，再实现 claims / evidence / entities 提取，保证每一步有可落盘中间产物与校验点。
5. **Phase2 / Phase3 以 artifact 驱动**：Graph、cluster、matrix、controversy report 均只消费上游 validated artifacts，不直接回读原始输入目录。
6. **运行产物统一归档到 `runs/<run_id>/`**：manifest 记录输入 paper 集、阶段状态、provider tier、degraded 标记、关键产物路径，作为 replay build 的真实来源。
7. **execute 与 replay 边界显式化**：execute 期间允许围绕真实来源构建 replay；test 仍必须使用非 replay 的真实数据与真实命令重新验收。

### 5.2 MVP 交付切片

#### 切片 A：文档 / 契约 / 配置骨架

- README / ENVIRONMENT / docs 闭环更新。
- `requirements.txt` 补充运行依赖。
- 新增 `paper_claim_graph/config.py`：只读 env / 本地私有配置，不回写 secrets。
- 新增 `paper_claim_graph/run_manifest.py`：记录 run 元信息与阶段状态。
- 新增 `paper_claim_graph/cli.py`：统一 `phase0`、`phase1`、`phase2`、`phase3`、`run-all` 命令入口。

#### 切片 B：Phase0 artifact 化

- 输入：`paper-assets/<paper_id>/content/content.json`、`parse/mineru/full.md`、`parse/mineru/images/*`、`parse/mineru/layout.json`、`parse/parse-artifact-manifest.json`。
- 输出：`runs/<run_id>/papers/<paper_id>/phase0/sections.json`、`chunks.json`、`tables.json`、`figures.json`。
- 要求：每个输出都必须有 Schema、日志、validators 校验入口。

#### 切片 C：Phase1 抽取

- 输入：Phase0 validated artifacts。
- 输出：`runs/<run_id>/papers/<paper_id>/phase1/claims.json`、`evidences.json`、`entities.json`。
- 要求：LLM tier 选择、degraded 标记、prompt/response 摘要只记录脱敏信息。

#### 切片 D：Phase2 图构建

- 输入：所有 Phase1 validated artifacts。
- 输出：`runs/<run_id>/graph/phase2/graph.json`、`relations.json`、`confidence.json`。
- 要求：图节点/边必须可追溯回 paper_id 与 claim/evidence/entity 来源。

#### 切片 E：Phase3 聚合输出

- 输入：Phase2 graph artifacts。
- 输出：`runs/<run_id>/reports/phase3/clusters.json`、`matrix.json`、`controversy-report.json`。
- 要求：支持对 10 篇 MVP 输出聚合结果，同时结构不依赖固定论文数量。

## 6. 触点文件 / 函数

| 触点 | 类型 | 计划动作 | 关键函数 / 模块 |
|------|------|----------|----------------|
| `README.md` | 文档 | 更新 | 新增 feature 目标、目录结构、CLI 入口、运行边界 |
| `ENVIRONMENT.md` | 文档 | 更新 | 新增 env/private-config 结构、provider 变量组、secrets 规则 |
| `AGENTS.md` | 文档 | 一致性校对，默认不改 phase 规则 | `feature_plan_draft` / `replay_build` / `execute` / `test` 约束保持不变 |
| `docs/index.md` | 文档 | 更新 | 纳入 paper-claim-graph 相关 docs 阅读顺序 |
| `docs/module-dependencies.md` | 文档 | 更新 | 增加 config / CLI / phase0~3 / provider router / run manifest 依赖 |
| `docs/domain-models.md` | 文档 | 更新 | 新增 `paper`、`section`、`chunk`、`table`、`figure`、`claim`、`evidence`、`entity`、`graph cluster` |
| `docs/logging.md` | 文档 | 更新 | 明确 `run_id`、`paper_id`、`phase`、`provider_tier`、`degraded`、`artifact_path` |
| `docs/validation.md` | 文档 | 更新 | 明确 per-phase 校验、validation-targets、replay/test 边界 |
| `docs/api-spec.md` | 文档 | 更新 | 把 CLI / 文件接口定义为本次 MVP 的对外接口 |
| `docs/openapi.md` | 文档 | 更新 | 说明 OpenAPI 维持最小 health 合同，不作为 MVP 主接口 |
| `openapi/openapi.yaml` | 合同 | 保持不变 | 继续保留模板 health 基线 |
| `requirements.txt` | 依赖 | 更新 | 补足配置、数据模型、图处理、provider 接入所需依赖 |
| `logs.py` | 基础设施 | 最小扩展 | `setup_loggers`、`log_step`、`log_data`、`log_warning`、`finalize_logs` |
| `validators.py` | 基础设施 | 最小扩展 | `load_schema`、`validate_output`、`validate_input`、`validate_file`、`list_schemas` |
| `schemas/*.schema.json` | 合同 | 新增 | Phase0~3 / paper manifest / run manifest 等合同 |
| `paper_claim_graph/config.py` | 新增代码 | 新增 | 安全读取 env/private-config |
| `paper_claim_graph/run_manifest.py` | 新增代码 | 新增 | run manifest 读写与状态推进 |
| `paper_claim_graph/cli.py` | 新增代码 | 新增 | `phase0` / `phase1` / `phase2` / `phase3` / `run-all` |
| `paper_claim_graph/phase0/*` | 新增代码 | 新增 | `clean` / `sectioning` / `tables` / `figures` / `chunking` |
| `paper_claim_graph/providers/llm_router.py` | 新增代码 | 新增 | L1/L2/L3 tier 路由 |
| `paper_claim_graph/providers/ocr_router.py` | 新增代码 | 新增 | OCR / vision 路由 |
| `paper_claim_graph/phase1/*` | 新增代码 | 新增 | claims / evidences / entities / dedupe |
| `paper_claim_graph/phase2/*` | 新增代码 | 新增 | graph / relation_resolution / confidence |
| `paper_claim_graph/phase3/*` | 新增代码 | 新增 | cluster / matrix / report |
| `runs/<run_id>/*` | 运行产物 | 新增 | manifest、per-paper phase artifacts、graph、reports、logs |

## 7. 文档更新项

| 文件 | 更新内容 | 锁定结论 |
|------|----------|----------|
| `README.md` | 描述 paper claim graph 系统目标、推荐目录、CLI 入口、输入/输出边界、10 篇 MVP 与 15+ 设计目标 | 必改 |
| `ENVIRONMENT.md` | 定义 `L1/L2/L3/OCR/EMBEDDING` 变量组、私有配置边界、provider 排障入口、无明文 key 规则 | 必改 |
| `AGENTS.md` | 仅做一致性校对；本 feature 不新增 phase，不改变 replay/test 边界 | 本次 feature 计划不改正文 |
| `docs/index.md` | 把新增/更新 docs 纳入阅读顺序 | 必改 |
| `docs/module-dependencies.md` | 补 Phase0~3、CLI、router、run manifest 依赖图 | 必改 |
| `docs/domain-models.md` | 补核心领域对象及其来源/去向/校验/日志要求 | 必改 |
| `docs/logging.md` | 补批处理日志字段与最小观测要求 | 必改 |
| `docs/validation.md` | 补 per-phase schema 校验、validation-targets bridge、replay/test 边界 | 必改 |
| `docs/api-spec.md` | 明确 CLI / 文件接口输入输出、错误语义、日志要求 | 必改 |
| `docs/openapi.md` | 说明 OpenAPI 维持 health baseline，不扩成业务 API | 必改 |
| `openapi/openapi.yaml` | 保持模板 health 合同不变 | 本次 MVP 不改 |

## 8. Schema / 日志 / 校验计划

### 8.1 Schema 计划

| Schema | 生产者 | 消费者 | 计划用途 |
|--------|--------|--------|----------|
| `schemas/paper-manifest.schema.json` | CLI / corpus loader | run manifest / replay build | 描述输入 paper 集与来源 |
| `schemas/run-manifest.schema.json` | `run_manifest.py` | replay build / execute / test | 记录 run_id、paper 集、阶段状态、provider tier、degraded 标记 |
| `schemas/phase0-sections.schema.json` | `phase0/sectioning.py` | Phase1 | 章节结构输出 |
| `schemas/phase0-chunks.schema.json` | `phase0/chunking.py` | Phase1 | 文本 / figure chunk 输出 |
| `schemas/phase0-tables.schema.json` | `phase0/tables.py` | Phase1 / test | 表格结构化输出 |
| `schemas/phase0-figures.schema.json` | `phase0/figures.py` | Phase1 / test | 图片 / caption / OCR 结构化输出 |
| `schemas/phase1-claims.schema.json` | `phase1/extract_claims.py` | Phase2 / report | claim 输出 |
| `schemas/phase1-evidences.schema.json` | `phase1/extract_evidence.py` | Phase2 / report | evidence 输出 |
| `schemas/phase1-entities.schema.json` | `phase1/extract_entities.py` | Phase2 / report | entity 输出 |
| `schemas/phase2-graph.schema.json` | `phase2/build_graph.py` | Phase3 / replay / test | 图节点 / 边 / 关系 / 置信传播输出 |
| `schemas/phase3-report.schema.json` | `phase3/report.py` | test / downstream consumers | 聚合报告、争议报告、矩阵输出 |

### 8.2 日志计划

| 字段 | 来源 | 要求 |
|------|------|------|
| `run_id` | CLI / run manifest | 所有阶段日志必带 |
| `paper_id` | corpus loader / phase modules | per-paper 日志必带 |
| `phase` | CLI / stage runner | 标识 `phase0~phase3` 或 `run-all` |
| `provider_tier` | config / llm_router / ocr_router | 记录 `L1/L2/L3/OCR/EMBEDDING` 层级，不记录真实 key |
| `degraded` | router / phase modules | 记录升级 / 降级 / fallback 是否发生 |
| `artifact_path` | writers | 记录产物落点，支撑 replay 与排障 |
| `input_summary` / `output_summary` | logs helpers | 仅记录脱敏摘要，不记录全文或 secrets |
| `error_code` / `message` | exceptions / validators | 校验失败或运行失败时必须可定位 |

### 8.3 校验计划

| 校验对象 | 校验入口 | 失败预期 |
|----------|----------|----------|
| provider 配置结构 | `paper_claim_graph/config.py` + 文档约束 | 缺字段或非法配置时立即失败，错误信息不暴露 secret |
| per-paper 输入完整性 | CLI phase0 入口 + `paper-manifest.schema.json` | 缺 `full.md` / images / parse manifest 时写明 paper_id 并终止该 run |
| Phase0 artifacts | `validators.validate_output` / `validate_file` | Schema 不匹配时阻断进入 Phase1 |
| Phase1 artifacts | `validators.validate_output` / `validate_file` | Schema 不匹配时阻断进入 Phase2 |
| Phase2 artifacts | `validators.validate_output` / `validate_file` | 图结构不合法时阻断进入 Phase3 |
| Phase3 artifacts | `validators.validate_output` / `validate_file` | 报告结构不合法时阻断 test 验收 |
| run manifest | `validators.validate_file` | 缺阶段状态 / 来源记录 / provider tier 时视为 run 不可 replay |
| validation-targets / regression-profile 对齐 | replay / execute / test 读取 card 目录 artifacts | 不一致时禁止继续阶段推进 |

## 9. 执行命令

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

执行约束：

1. 所有真实执行均使用 `.venv\Scripts\python.exe`。
2. 禁止用 pytest 或自定义 tests 脚本替代主验证路径。
3. `run-all --paper-limit 10` 是当前 MVP corpus 命令；设计上不得把 10 写死到内部模块。

## 10. replay 构建输入

| 输入类别 | 真实来源要求 | 用途 | 边界 |
|----------|--------------|------|------|
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` | replay 规划基线 | 必须以本 card 为权威计划 |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` | replay / execute / test 共用桥接输入 | 必须与本 card 一致 |
| immutable inputs | `paper-assets/*/content/content.json`、`paper-assets/*/parse/parse-artifact-manifest.json`、`paper-assets/*/parse/mineru/full.md`、`paper-assets/*/parse/mineru/images/*`、`paper-assets/*/parse/mineru/layout.json` | 提供真实论文资料来源 | 不允许伪造 paper 输入 |
| real runs | `runs/<run_id>/manifest.json`、`runs/<run_id>/papers/<paper_id>/phase0/*.json`、`runs/<run_id>/papers/<paper_id>/phase1/*.json`、`runs/<run_id>/graph/phase2/*.json`、`runs/<run_id>/reports/phase3/*.json` | 作为 replay 高速回归来源 | 必须来自真实 execute 运行，不允许无来源 mock |
| config structure | `L1_*`、`L2_*`、`L3_*`、`OCR_*`、`EMBEDDING_*` 环境变量结构；必要时配套本地私有配置文件结构说明 | replay build 识别 provider tier 与 degraded 路径 | 只记录结构，不记录真实值 |

### 10.1 replay 目标回归路径

1. 单篇 paper 的 Phase0 artifact 生成与 schema 校验。
2. 基于真实 run snapshot 的 Phase1/Phase2/Phase3 小步回归。
3. 代表性多篇 paper（建议从 10 篇 MVP 中裁剪 3 篇）端到端快速回归。

### 10.2 必须留给非 replay 正式 test 的结论

1. live provider / OCR 在**非 replay 真实环境**中的有效性。
2. 当前 10 篇 paper 全量 run 的真实质量与鲁棒性。
3. 15+ papers 扩展时的真实 corpus 选择、运行稳定性与边界情况。
4. 新鲜输入、未录制 run、未裁剪样本上的 graph / report 正确性。
5. secrets 管理、配置缺失、降级路径在真实环境中的失败表现。

## 11. 真实命令测试命令

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10
```

测试要求：

1. 先做单篇 / 3 篇代表集真实命令验证，再做 10 篇 MVP 全量验证。
2. execute 阶段可结合 replay 做高频回归，但测试阶段必须重新使用**非 replay 真实数据**做正式结论。
3. 任何命令若依赖 provider 配置，只允许从环境变量或本地私有配置读取；不得把明文 key 写入 repo 或运行产物。

## 12. 验收标准

1. 文档闭环完成：README / ENVIRONMENT / docs 与 card 一致，无 phase/card/replay 边界冲突。
2. 统一 CLI 可运行 `phase0`、`phase1`、`phase2`、`phase3`、`run-all`。
3. `paper-assets/` 作为 immutable inputs、`runs/<run_id>/` 作为 runtime outputs 的边界被明确执行。
4. MVP 可以对当前 10 篇 papers 运行，且模块 / manifest / schema 设计不写死 10，保留 15+ 扩展能力。
5. 所有 Phase0~3 与 run manifest 产物均有 Schema，并接入 `validators.py`。
6. `logs.py` 日志链路可记录 `run_id`、`paper_id`、`phase`、`provider_tier`、`degraded`。
7. 明文 API key / provider 私有配置不进入 repo、docs、cards、artifacts、运行产物。
8. `artifacts/validation-targets.json` 与正式 card 一致，足以支撑后续 replay / execute / test。
9. replay build 输入、真实来源要求、回归路径与不覆盖项清晰，无无来源 mock 空间。
10. 未决策项为 0。

## 13. PLAN_LOCKED 校验

- [x] `mode=scan` 已完成并存在 scan 产物
- [x] 依赖关系表与变更触点影响表已存在并被本 card 使用
- [x] 架构已选定且 review 已完成
- [x] 功能目标与范围边界明确（10 篇 MVP，15+ 可扩展）
- [x] README / AGENTS / ENVIRONMENT / docs 更新计划明确
- [x] Schema / 日志 / 校验计划明确
- [x] `artifacts/validation-targets.json` 已写入且与正式 card 一致
- [x] replay 构建输入、真实来源要求、回归路径明确
- [x] 执行命令与真实测试命令明确
- [x] 文档优先级表中 P0 已完成
- [x] 未决策项为 0

## 14. 检查点

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已读文件包含 README.md / ENVIRONMENT.md / AGENTS.md
- [x] 已明确当前 mode=draft
- [x] 已读取当前 card 目录既有产物
- [x] 已确认 `architecture_selected=true` 与 `selected_option=Artifact-First Batch Pipeline`
- [x] 已填写文档优先级表，且 P0 完整
- [x] 已升级正式 card 至 `card-v2.md`
- [x] 已写入 `artifacts/validation-targets.json`
- [x] 已完成 PLAN_LOCKED 锁定校验

## 15. 结论

- 本 card 以 `Artifact-First Batch Pipeline` 为唯一正式执行方案。
- MVP 执行基线为当前 `paper-assets/` 的 10 篇 papers，但核心契约必须保持 15+ 可扩展。
- 明文 API key 绝不入 repo；provider 配置只允许来自环境变量 / 本地私有配置。
- replay 只服务 execute 高频回归；live provider 效果、全量 10 篇真实性能与 15+ 扩展结论必须留给非 replay 正式 test。
- `PLAN_LOCKED=true`。
