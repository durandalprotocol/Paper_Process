# PRD Refactor Formal Card v2

## 0. 元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| 当前 phase | `feature_plan_draft` |
| 当前 mode | `draft` |
| card_dir | `docs/cards/2026-03-28-prd-refactor` |
| 当前 card | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| 上一版本 | `docs/cards/2026-03-28-prd-refactor/card-v1.md` |
| architecture scan | `docs/cards/2026-03-28-prd-refactor/architecture-scan-v1.md` |
| architecture review | `docs/cards/2026-03-28-prd-refactor/architecture-review-v1.md` |
| validation targets | `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json` |
| git management | `docs/cards/2026-03-28-prd-refactor/git-management-v1.md` |
| product authority | `human_input_doc/architecturePRD.md` |
| quality authority | `human_input_doc/20260328-quality_/20260328-quality.md` |
| selected option | `Option B — PRD-aligned clean-slate refactor on top of current infra` |
| architecture_selected | `true` |
| ask_allowed | `false` |
| 历史输入边界 | `docs/cards/2026-03-27-quality-reclaim/*`、旧 L3-era runs/cards 仅作诊断历史，不是实现 authority |
| PLAN_LOCKED | `true` |

## 1. draft 前置读取结果

### 1.1 工作目录与虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv`：已找到
- `.venv/Scripts/python.exe`：已找到
- `VIRTUAL_ENV`：未预激活；后续真实命令必须显式使用 `.venv\Scripts\python.exe`

### 1.2 `.opencode/runtime/current-phase.json`

| 字段 | 结果 |
|------|------|
| `workflow` | `feature_change` |
| `phase` | `feature_plan_draft` |
| `card_dir` | `docs/cards/2026-03-28-prd-refactor` |
| `card_path` | `docs/cards/2026-03-28-prd-refactor/card-v1.md` |
| `architecture_selected` | `true` |
| `selected_option` | `Option B — PRD-aligned clean-slate refactor on top of current infra` |
| `ask_allowed` | `false` |

判定：当前 phase 合法，且 `phase=feature_plan_draft`，因此当前 `mode=draft`。

### 1.3 已读绑定文件

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/cards/2026-03-28-prd-refactor/architecture-scan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/architecture-review-v1.md`
- `docs/cards/2026-03-28-prd-refactor/card-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/repo-map.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/dependency-map.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/affected-files.json`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`

### 1.4 当前 card 目录读取结果

| 产物 | 状态 | 说明 |
|------|------|------|
| `architecture-scan-v1.md` | 已读取 | scan 已完成，含依赖关系表与变更触点影响表 |
| `architecture-review-v1.md` | 已读取 | review 已批准进入 draft |
| `card-v1.md` | 已读取 | 仅为 scan shell，不能作为正式 locked card |
| `git-management-vN.md` | 不存在 | 本次 draft 必须补齐 |
| `ask-notes-vN.md` | 不存在 | `ask_allowed=false`，当前不需要 |
| `artifacts/*.json` | 已读取 | repo/dependency/affected baseline 已齐备 |

## 2. 已确认的最终架构与范围边界

### 2.1 最终决策（已批准，非候选）

1. 选项固定为 `Option B — PRD-aligned clean-slate refactor on top of current infra`。
2. 目标设计只允许 `L1 / L2` 两层模型架构。
3. 所有 obsolete/conflicting compatibility code 必须删除，不保留 compatibility layer。
4. 文档清洗必须发生在 `L0 / Phase0`。
5. canonical assembly 固定为 `text.json + visuals.json -> prepared.md`。
6. 默认并发目标固定为 `32`；每次调用都必须带显式 timeout；transport/network worker 在需要时可扩到 `128`。
7. 旧 quality-reclaim loop 仅作历史/诊断输入，绝不能再作为实现 blueprint。
8. `human_input_doc/20260328-quality_/20260328-quality.md` 是正式 validation / release gate authority。

### 2.2 Feature 目标（一句话）

把当前仓库重构为以 `architecturePRD.md` 为唯一产品 authority、以 `20260328-quality.md` 为唯一质量 authority 的两层（L1/L2）论文分析流水线，并删除旧三层/L3/compatibility/quality-reclaim blueprint 残留。

### 2.3 范围内

- 文档 authority 重置：`README.md`、`ENVIRONMENT.md`、`AGENTS.md`、`docs/*`
- 配置与路由重置：删除 `L3` 与旧 private-config compatibility 语义
- `L0 / Phase0`：paragraph-group L1 cleaning、visual extraction、`prepared.md` assembly
- `Phase1`：每篇论文一次 L2 全文提取，输出 canonical extraction bundle
- `Phase2 / Phase3`：L2-only relation / graph / confidence / cluster / matrix / controversy
- schema / logging / validation / invalid-run 语义与质量闸门闭环
- replay build 输入、真实来源要求、执行命令、正式测试命令、Git 提交分组闭环

### 2.4 范围外

- 不保留双轨兼容执行面
- 不把旧 `paper-assets/*/claims/claims.json` 升格为 canonical 输出
- 不把 replay 结果当 formal test 结论
- 不在 draft 阶段改业务代码

### 2.5 显式删除清单

- 所有 `L3` runtime / schema / docs 引用
- `private-config-bridge`
- 旧 private-config compatibility paths
- 仅为了保留 superseded chunk-first loop 而存在的 canonical 行为
- 所有继续维持旧三层架构的文档叙事

## 3. 文档优先级表（P0 必须完整）

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新计划 | P0 | 已完成 | 重写为 PRD authority + quality authority + L1/L2-only + `prepared.md` canonical path + explicit timeout/concurrency policy |
| AGENTS.md 更新计划 | P0 | 已完成 | 保持 phase/card/replay/execute/test 纪律，同时去除与旧 blueprint 绑定的歧义表述 |
| ENVIRONMENT.md 更新计划 | P0 | 已完成 | 只保留 L1/L2 runtime policy、repo credentials/环境变量边界、显式 timeout 与 network worker 约束 |
| docs/* 更新计划 | P0 | 已完成 | `docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/validation.md`、`docs/api-spec.md`、`docs/contracts.md` 必须与新架构闭环 |
| Schema 更新计划 | P1 | 已完成 | 新增/重写 `text.json`、`visuals.json`、`prepared.md`、`extraction.json`、phase2/3 schema 与 invalid-run gate 契约 |
| 代码修改计划 | P1 | 已完成 | 执行面按 L0/Phase0 → Phase1 → Phase2/3 重排，并删除 compatibility code |
| 真实命令测试计划 | P1 | 已完成 | 只使用真实 CLI / compile / schema / provider-summary 命令，不使用 pytest 替代 |
| Replay 构建输入计划 | P1 | 已完成 | replay 只服务 execute 高频回归；真实来源、覆盖范围、留给 formal test 的结论已明确 |

## 4. 正式执行计划

### 4.1 Group A — P0 authority/doc closure

**目标**

- 先重写全部 P0 文档，使人类契约不再引用旧三层/L3/quality-reclaim blueprint。

**触点文件**

- `README.md`
- `ENVIRONMENT.md`
- `AGENTS.md`
- `docs/index.md`
- `docs/module-dependencies.md`
- `docs/domain-models.md`
- `docs/validation.md`
- `docs/api-spec.md`
- `docs/contracts.md`

**完成定义**

- 所有文档都明确：`Option B`、`L1/L2-only`、`L0/Phase0 cleaning`、`text.json + visuals.json -> prepared.md`、default concurrency `32`、mandatory timeout、network worker `128`、quality doc binding、replay/test 边界。

### 4.2 Group B — config/router/compatibility deletion

**目标**

- 把 runtime/config/provider routing 从旧三层兼容架构收缩为目标两层架构。

**触点文件 / 函数**

- `paper_claim_graph/config.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/providers/ocr_router.py`
- `paper_claim_graph/providers/openai_compatible.py`
- `paper_claim_graph/providers/gemini_native.py`
- `paper_claim_graph/cli.py::private-config-bridge`（删除）

**完成定义**

- 逻辑层只暴露 `L1` / `L2`。
- 所有 live 调用配置点都要求显式 timeout。
- transport/network worker 上限可由执行参数显式设置至 `128`。
- 删除 obsolete compatibility code，不留下 fallback dual path。

### 4.3 Group C — `L0 / Phase0` refactor + canonical assembly

**目标**

- 用 PRD 的 paragraph-group cleaning + visual extraction + assembly 替换旧 chunk-first canonical path。

**触点文件 / 函数**

- `paper_claim_graph/cli.py`
- `paper_claim_graph/phase0/clean.py`
- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase0/figures.py`
- `paper_claim_graph/phase0/tables.py`
- `paper_claim_graph/phase0/chunking.py`（退役或降级为非 canonical 内部辅助）
- `paper_claim_graph/run_manifest.py`
- `logs.py`
- `validators.py`
- `schemas/phase0-*.json`

**完成定义**

- `text.json`：paragraph/section/table contract 与顺序、覆盖、修复质量闭环。
- `visuals.json`：figure/table understanding contract 与 caption binding 闭环。
- `prepared.md`：由纯代码从 `text.json + visuals.json` 组装，成为 Phase1 唯一 canonical 输入。
- Phase0 不再以 chunk-first artifacts 作为 canonical 对外输出。

### 4.4 Group D — Phase1 full-paper L2 extraction redesign

**目标**

- 用“每篇论文一次 L2 全文提取”替换旧 per-chunk extraction blueprint。

**触点文件 / 函数**

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_evidence.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `paper_claim_graph/phase1/dedupe.py`
- `paper_claim_graph/cli.py`
- `schemas/phase1-*.json`

**完成定义**

- 输出 canonical `extraction.json`（或等价 schema-contract bundle），其内容闭环覆盖 `claims/evidences/entities`。
- 去重、统计字段、traceability、stance distribution、entity normalization 均按质量文档闭环。
- 每次 L2 调用必须有显式 timeout；Phase1 full-paper timeout rate 需纳入 release gate。

### 4.5 Group E — Phase2/3 L2-only normalization

**目标**

- 保留 graph/report 方向，但去掉一切 L3 语义，统一到 L2-only reasoning。

**触点文件 / 函数**

- `paper_claim_graph/phase2/build_graph.py`
- `paper_claim_graph/phase2/relation_resolution.py`
- `paper_claim_graph/phase2/confidence.py`
- `paper_claim_graph/phase3/cluster.py`
- `paper_claim_graph/phase3/matrix.py`
- `paper_claim_graph/phase3/report.py`
- `schemas/phase2-*.json`
- `schemas/phase3-*.json`

**完成定义**

- relation / contradiction / refinement / controversy 只走 L2。
- confidence propagation、feedback retry、invalid-run gate、final report auditability 与 quality doc 对齐。
- Phase2/3 失败时必须明确 `invalid_run=true`、`blocked_after_phase`、`gate_failures[]`。

### 4.6 Group F — schema/logging/validation/release-gate closure

**目标**

- 把 schema、日志、validator、manifest、质量门禁统一到新架构。

**触点文件**

- `paper_claim_graph/run_manifest.py`
- `logs.py`
- `validators.py`
- `schemas/run-manifest.schema.json`
- `schemas/phase0-*.json`
- `schemas/phase1-*.json`
- `schemas/phase2-*.json`
- `schemas/phase3-*.json`
- `docs/validation.md`

**完成定义**

- manifest/logs 必须记录 timeout、retry、concurrency、invalid-run、quality-gate、provider-summary 脱敏信息。
- 新 schema 与 validator 命令可枚举、可校验、可回链。
- release gate 在 docs + schema + validation-targets + git management 中一致。

## 5. README / ENVIRONMENT / AGENTS / docs closure

### 5.1 README closure

- 用新执行链重写项目定位：`L0/Phase0 -> Phase1 -> Phase2 -> Phase3`
- 明确 canonical outputs：`text.json`、`visuals.json`、`prepared.md`、`extraction.json`、phase2/3 artifacts
- 明确默认并发 `32`、network worker `128`、每次调用显式 timeout
- 明确 `paper-assets/` 是 immutable real inputs，`runs/<run_id>/` 是 canonical runtime outputs

### 5.2 ENVIRONMENT closure

- 只保留 L1/L2 provider boundary 与 OCR/embedding supporting surfaces
- 删除旧 L3 / private-config compatibility 作为正式运行前提的描述
- 强制要求 timeout 参数、provider summary 脱敏输出、repo credentials 与 env 的优先级边界

### 5.3 AGENTS closure

- 保持 phase/card/replay/execute/test 纪律
- 明确 draft 后 execute 必须按“强相关改动 -> 最小真实回归 -> 全仓 commit”节奏
- 明确 replay 只服务 execute 高频回归，formal test 必须用非 replay 真实数据

### 5.4 docs closure

- `docs/index.md`：更新阅读顺序与当前 card 指针
- `docs/module-dependencies.md`：改写为 PRD pipeline dependency map
- `docs/domain-models.md`：补全 `text.json` / `visuals.json` / `prepared.md` / `extraction.json` / graph/report models
- `docs/validation.md`：写入质量门禁、release gate、invalid-run 语义、replay/test 边界
- `docs/api-spec.md`：以 CLI + 文件契约描述目标命令与输出
- `docs/contracts.md`：更新 docs-first / card-first 与新 artifact contract 的职责边界

## 6. Schema / logging / validation closure

### 6.1 Schema closure

- Phase0 canonical contracts 必须覆盖：paragraph coverage、order restoration、table/figure binding、cross-object references
- `prepared.md` 需有明确 assembly legality / mapping completeness contract
- Phase1 contract 必须闭环 `claims/evidences/entities`
- Phase2/3 contract 必须闭环 relation / confidence / cluster / matrix / controversy / audit trail
- 旧 chunk-first canonical schema 应退役或降级为非 authority 辅助契约

### 6.2 Logging closure

- 新日志事件至少覆盖：`phase0:paragraph_clean`、`phase0:visual_extract`、`phase0:assemble_prepared`、`phase1:paper_extract`、`phase2:relation_check`、`phase2:feedback_retry`、`phase3:controversy`
- 每个 live 调用都要带 timeout、attempt、latency、route summary、degraded/failure state
- 不记录 secret，不记录 provider 原始敏感响应

### 6.3 Validation closure

- validator 必须可列举新 schema 集合
- invalid-run gate 必须在 manifest 与 logs 中显式可见
- `artifacts/validation-targets.json` 作为 replay / execute / test 共享桥接输入
- 质量文档中的 hard gates 与 release gates 必须在 formal test 中逐项落地

## 7. Replay build 输入与真实来源要求

### 7.1 replay build 输入

- 当前 locked card：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- validation bridge：`docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- Git plan：`docs/cards/2026-03-28-prd-refactor/git-management-v1.md`
- 真实输入来源：`paper-assets/<paper_id>/content/content.json`、`parse/mineru/full.md`、`layout.json`、`images/*`、`parse-artifact-manifest.json`
- 历史诊断 runs（仅作 replay 设计输入，不作 authority）：
  - `runs/0d52e858-37e8-46ca-966a-a3757d6601b9`
  - `runs/bf503d9a-d102-446d-8297-83fe4fa5e399`
  - `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073`

### 7.2 真实来源要求

- 禁止使用无来源 fake mock 作为 replay 输入
- 禁止把旧 `claims/claims.json` 当 canonical source
- execute 高频回归可使用 replay，但 replay 不能替代以下正式结论：
  - 质量文档全部 release gates
  - 三次重复运行一致率
  - 非 replay 真值样本验收
  - 医学重点样本专项集验收

### 7.3 回归边界

- replay 重点覆盖：Phase0 assembly 稳定性、Phase1 extraction schema closure、Phase2/3 graph/report structural integrity、timeout/retry/invalidation telemetry
- formal test 必须额外覆盖：真实 provider readiness、真实 `paper-assets` 运行、质量门禁、release gate、3-run consistency、医学重点样本

## 8. 执行命令（execute 期正式命令）

以下命令是 execute/test 必须落地的真实程序命令；不允许用 pytest 代替。所有 live/path-critical 调用都必须显式 timeout。

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id> --phase1-timeout-sec 120
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <run_id> --relation-timeout-sec 90 --feedback-timeout-sec 90
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <run_id> --report-timeout-sec 90
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128
```

说明：如当前 CLI 尚未暴露上述 timeout / worker 参数，execute 必须先补齐 CLI 契约，再进入正式回归。

## 9. 真实测试命令（formal test 期）

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128
```

说明：formal test 必须使用非 replay 真实数据；如 provider 未就绪，只能验证 safe-failure/degraded path，不能宣称通过 release gate。

## 10. 验收标准与质量 / release gates

### 10.1 全流程 gates

- 端到端成功率 `>= 99%`
- 3-run 核心结论一致率 `>= 95%`
- 最终 `claims/evidences/entities` 闭环，无悬空 ID

### 10.2 Phase0 (`L1`) gates

- paragraph coverage `>= 99.5%`
- paragraph order reconstruction `= 100%`
- character corruption `<= 0.2%`
- statistical-symbol repair accuracy `>= 99%`
- duplicate / missing paragraphs `= 0`
- cross-batch schema consistency `= 100%`
- rerun drift `<= 1%`
- figure/table recall `>= 98%`
- key numeric extraction accuracy `>= 95%`
- caption-number binding `>= 99%`
- unit/direction accuracy `>= 97%`

### 10.3 `prepared.md` assembly gates

- tag-structure legality `= 100%`
- content mapping completeness `>= 99.5%`
- cross-object reference success `= 100%`
- token reduction vs raw JSON `>= 30%`
- semantic-equivalence spot-check accuracy `>= 98%`

### 10.4 Phase1 (`L2`) extraction gates

- valid deduped claim ratio `>= 90%`
- claim duplication `<= 5%`
- direction accuracy `>= 95%`
- significance accuracy `>= 95%`
- degraded/undetermined ratio `<= 10%`
- evidence-to-claim binding `>= 98%`
- stance distribution 不能塌缩为 all-support
- key statistical field completeness `>= 95%`
- traceability back to section/figure/table `>= 98%`
- entity coverage `>= 90%`
- normalization accuracy `>= 95%`
- synonym merge accuracy `>= 95%`

### 10.5 Phase2/3 (`L2`) gates

- cross-evidence conflict recall `>= 90%`
- low-certainty labeling accuracy `>= 95%`
- literature-summary vs structured-output consistency `>= 98%`
- final report auditability `= 100%`

### 10.6 SLA / release gates

- 单篇端到端 latency：`P50 <= 6 min`、`P95 <= 12 min`
- Phase1 full-paper timeout rate `<= 1%`
- automatic retry 后成功率 `>= 99.5%`
- fatal failure requiring human intervention `<= 0.5%`
- release requires:
  1. 所有 `100%` 类 hard gates 全通过；
  2. 其余核心指标 `>= 95%`；
  3. 医学重点样本（复杂图表 / 低质量 OCR）专项集通过率 `>= 95%`。

## 11. Git 提交分组 / 回退策略摘要

正式 Git 管理产物见：`docs/cards/2026-03-28-prd-refactor/git-management-v1.md`

本卡要求 execute 阶段严格遵守：

1. Group A：先完成 P0 文档 authority reset，并完成最小文档/validator 快检后全仓 commit。
2. Group B：完成 config/router/compatibility deletion，并完成 provider-summary + compile 快检后全仓 commit。
3. Group C：完成 Phase0 + assembly，并完成单篇真实 `phase0` 回归后全仓 commit。
4. Group D：完成 Phase1 extraction，并完成单篇真实 `phase1` 回归后全仓 commit。
5. Group E：完成 Phase2/3，并完成 `run-all --paper-limit 3` 最小相关回归后全仓 commit。
6. Group F：完成 schema/logging/validation/release-gate closure，并完成 `run-all --paper-limit 10` 或当前可达最大真实集合验证后全仓 commit。

规则：

- 不允许只 add 不 commit。
- 每次提交必须覆盖整个仓库当前工作区。
- 每次提交都必须记录 commit hash、提交前摘要、最小回归命令、回退点说明。

## 12. PLAN_LOCKED 校验

| 校验项 | 结果 | 说明 |
|--------|------|------|
| scan 已完成并存在 scan 产物 | 通过 | `architecture-scan-v1.md` + `artifacts/*.json` 已存在 |
| 依赖关系表与变更触点影响表完成 | 通过 | 已在 `architecture-scan-v1.md` 中固化 |
| 架构已选定且 review 已完成 | 通过 | `architecture-review-v1.md` 已批准，`Option B` 已固定 |
| 功能目标与范围边界明确 | 通过 | 本卡第 2 节已锁定 |
| README / AGENTS / ENVIRONMENT / docs 更新计划明确 | 通过 | 本卡第 3、5 节已闭环 |
| Schema / 日志 / 校验计划明确 | 通过 | 本卡第 6 节已闭环 |
| `artifacts/validation-targets.json` 已写入且与正式 card 一致 | 通过 | 已写入并与本卡质量/回归目标一致 |
| `git-management-vN.md` 已写入且与正式 card 中的提交策略一致 | 通过 | `git-management-v1.md` 已写入 |
| replay 构建输入、真实来源要求、回归路径明确 | 通过 | 本卡第 7 节已闭环 |
| 执行命令与真实测试命令明确 | 通过 | 本卡第 8、9 节已闭环 |
| 文档优先级表中 P0 已完成 | 通过 | 本卡第 3 节 P0 全部为“已完成” |
| 未决策项为 0 | 通过 | 架构、质量、删除策略、并发/timeout 均已固定 |

## 13. 结论

`PLAN_LOCKED=true`

当前 draft 已满足 plan lock checklist。后续只能基于本卡、`artifacts/validation-targets.json` 与 `git-management-v1.md` 进入 replay build / execute 审核，不得重新回到 repo-wide scan。

## 检查点

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已读文件包含 README.md / ENVIRONMENT.md / AGENTS.md
- [x] 已明确当前 mode
- [x] mode=draft 时已读取当前 card 目录既有产物
- [x] mode=draft 时已填写文档优先级表，且 P0 完整
- [x] mode=draft 时已创建或升级正式 card
- [x] mode=draft 时已写入 `artifacts/validation-targets.json`
- [x] mode=draft 时已写入 `git-management-v1.md`
- [x] mode=draft 时已输出计划锁定状态（PLAN_LOCKED）
