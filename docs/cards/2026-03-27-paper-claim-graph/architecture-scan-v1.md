# Architecture Scan v1 — Paper Claim Graph

## 0. 扫描元信息

| 项目 | 值 |
|------|----|
| 工作目录 | `C:/Users/21983/Desktop/evidence-run-8eb0a5e8-7538-4aa4-9130-2d9e880e33f2-bundle` |
| 虚拟环境 | `.venv` 已存在，`.venv/Scripts/python.exe` 已存在 |
| 当前 workflow | `feature_change` |
| 当前 phase | `feature_arch_scan` |
| 当前 mode | `scan` |
| 当前 card_dir | `docs/cards/2026-03-27-paper-claim-graph` |
| 当前 card_path | `docs/cards/2026-03-27-paper-claim-graph/card-v1.md` |

## 1. 功能目标（一句话）

在当前模板仓库上补齐一个**面向论文 `full.md + images/` 的批处理式 claim graph 系统**：先做 Phase0 规则清洗切分，再做 Phase1 LLM claims/evidence/entities 提取，再做 Phase2 图构建与置信传播，最后做 Phase3 聚合输出。

## 2. 强约束

1. **禁止在 scan 阶段改业务代码**。
2. `feature_arch_scan` 是唯一允许全仓扫描的阶段；当前必须在 scan 结论后等待 `feature_arch_review`。
3. `PLAN_LOCKED=true` 前**不能进入 execute / replay / test**。
4. `human_input_doc/OCR.txt` 与 `human_input_doc/LLM_rules.txt` 含有明文 provider/base_url/api key，必须视为 **secrets**：
   - 不在 card / scan / artifacts / 输出中复写真实 key 或真实私有配置；
   - 只记录环境变量结构，如 `L1_PROVIDER` / `L1_BASE_URL` / `L1_MODEL` / `L1_API_KEY`、`L2_*`、`L3_*`、`OCR_*`；
   - 必须把“迁移到环境变量或本地私有配置”列为正式架构约束与后续文档触点。
5. 当前仓库仍是模板：仓库自有 Python 代码只有 `logs.py` 与 `validators.py`，尚无业务入口、批处理管线、实体模型、图构建实现、LLM/OCR 提供者层。
6. 用户需求写的是 **15 篇论文**，但当前 `paper-assets/` 下实际已扫描到 **10 个 paper 目录 / 10 份 `full.md` / 10 份 parse manifest / 10 份 `claims.json`**；数据入口范围尚未闭合。

## 3. 全仓扫描结果

### 3.1 目录分层

| 分类 | 现状 |
|------|------|
| 代码 | `logs.py`、`validators.py` |
| 合同 / Schema | `schemas/*.json`、`openapi/openapi.yaml` |
| 文档 | `README.md`、`ENVIRONMENT.md`、`AGENTS.md`、`docs/*.md`、`docs/cards/*` |
| 工作流控制面 | `.opencode/runtime/current-phase.json`、`.opencode/plugins/*`、`.opencode/skills/*` |
| 输入资料 | `human_input_doc/*`、`paper-assets/*/content/*`、`paper-assets/*/parse/mineru/full.md`、`paper-assets/*/parse/mineru/images/*` |
| 现有派生产物 | `paper-assets/*/claims/claims.json`（规则提取旧产物，非目标最终架构） |
| 运行产物 | `logs/` 不存在，`runs/` 当前为空 |

### 3.2 关键扫描结论

- 当前 repo 的**控制面与文档基线完整**，但**业务执行面几乎为空**。
- `paper-assets/` 已经具备较好的真实输入样本：每篇论文基本都有 `content/content.json`、`parse/mineru/full.md`、`parse/mineru/images/*`、`layout.json`、`parse-artifact-manifest.json`。
- 现有 `claims/claims.json` 是较早的规则型 claims 产物，只包含少量 claim 与 evidence span，**不足以覆盖 PRD 中的 Phase1/2/3 目标**。
- 当前没有真实 CLI / batch 入口，`validators.py` 的 `__main__` 只是 schema 演示，不是业务运行入口。
- 当前 `requirements.txt` 只有 `jsonschema`，**缺少实现 claim graph 系统所需的核心依赖**（如数据模型、图计算、嵌入/向量、LLM/OCR SDK、配置管理等）。

## 4. 已读文件

### 4.1 P0 文档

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
- `docs/openapi.md`
- `docs/api-spec.md`
- `docs/cards/README.md`

### 4.2 代码 / 合同

- `logs.py`
- `validators.py`
- `schemas/meta.schema.json`
- `schemas/error.schema.json`
- `schemas/health_response.schema.json`
- `openapi/openapi.yaml`
- `opencode.json`
- `requirements.txt`

### 4.3 需求与真实输入样本

- `human_input_doc/architecturePRD.md`
- `human_input_doc/OCR.txt`
- `human_input_doc/LLM_rules.txt`
- `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/parse/parse-artifact-manifest.json`
- `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/content/content.json`
- `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/claims/claims.json`
- `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/parse/mineru/full.md`

## 5. 函数与入口扫描

### 5.1 当前 Python 入口

| 文件 | 入口 | 结论 |
|------|------|------|
| `validators.py` | `if __name__ == "__main__"` | 仅用于 schema 校验示例，不是业务系统入口 |
| `logs.py` | 无主入口 | 仅提供日志基础设施 |

### 5.2 当前函数面

| 文件 | 关键函数 | 作用 |
|------|----------|------|
| `logs.py` | `setup_loggers` / `trace` / `log_step` / `log_data` / `log_warning` / `finalize_logs` | 运行日志、分片日志、摘要脱敏、函数索引 |
| `validators.py` | `load_schema` / `validate` / `validate_output` / `validate_input` / `validate_file` / `list_schemas` | JSON Schema 加载与输入/输出/文件级校验 |

### 5.3 当前入口缺口

1. 无统一业务 CLI，例如 `python -m ... phase0|phase1|phase2|phase3`。
2. 无配置入口，不能安全加载 `L1/L2/L3/OCR` provider 结构。
3. 无 corpus manifest / run manifest。
4. 无 Phase0 / Phase1 / Phase2 / Phase3 模块。
5. 无 graph schema、claim/evidence/entity schema、聚合输出 schema。

## 6. 当前系统诊断

### 6.1 README / ENVIRONMENT / AGENTS / docs 闭环

| 文档 | 当前职责是否明确 | 对本 feature 的结论 |
|------|------------------|--------------------|
| `README.md` | 是 | 需要在 draft 中补充 paper-claim-graph 的目标、目录结构、真实命令入口 |
| `ENVIRONMENT.md` | 是 | 需要在 draft 中补充 `L1/L2/L3/OCR` 环境变量结构与 secrets 迁移规则 |
| `AGENTS.md` | 是 | 控制面规则可沿用；需补充本 feature 的执行/回归文档触点 |
| `docs/index.md` | 是 | 需纳入新增 docs 的阅读顺序 |
| `docs/workflows.md` | 是 | workflow 基线可沿用，无需改变 phase 规则 |
| `docs/module-dependencies.md` | 是 | 需补充 claim graph 模块依赖与 Phase0~3 边界 |
| `docs/domain-models.md` | 基线存在 | 需扩展为 paper/section/chunk/table/figure/claim/evidence/entity/graph cluster |
| `docs/logging.md` | 基线存在 | 需落实 batch run、paper_id、phase、provider tier、degraded 标记 |
| `docs/validation.md` | 基线存在 | 需补充新的 schema 与真实命令验证入口 |
| `docs/openapi.md` / `docs/api-spec.md` | 基线存在 | 若继续保持非服务型系统，应把其定位为 CLI / 文件接口契约；可保留最小 health 合同 |

### 6.2 schema / logging / validation / 真实命令验证入口

| 维度 | 当前现状 | 对本 feature 的影响 |
|------|----------|--------------------|
| Schema | 只有 `meta/error/health_response` | 需要新增 Phase0~3 数据合同与 run manifest 合同 |
| Logging | `logs.py` 可复用且已有摘要脱敏 | 可作为批处理 run 的统一日志骨架 |
| Validation | `validators.py` 可复用 | 可作为新增 JSON 产物的统一校验入口 |
| 真实命令验证 | 当前只有模板级 py_compile / schema list / plugin import | draft 必须定义真正的 Phase0~3 CLI 命令；scan 阶段仅识别，不可直接 execute |

## 7. 模块 / 函数依赖关系表

| 模块 / 层 | 当前文件 | 依赖 | 说明 |
|-----------|----------|------|------|
| 控制面 | `.opencode/runtime/current-phase.json`、`.opencode/plugins/*`、`AGENTS.md` | card 目录、phase 规则 | 已就绪，不承载业务正文 |
| 文档契约层 | `README.md`、`ENVIRONMENT.md`、`docs/*`、`docs/cards/*` | 控制面、代码、Schema | 需要为本 feature 建立完整职责闭环 |
| 日志基础设施 | `logs.py` | `pathlib`、`logging` | 已具备脱敏摘要与函数级追踪能力 |
| 校验基础设施 | `validators.py` | `jsonschema`、`logs.py`、`schemas/*` | 已具备输入/输出/文件级校验链路 |
| 输入资产层 | `paper-assets/*/content/*`、`paper-assets/*/parse/mineru/*` | 外部论文内容与 parse 产物 | 当前最重要的真实输入来源 |
| 需求来源层 | `human_input_doc/*` | 用户需求 | 含 secrets，必须结构化迁移 |
| 现有 claim 派生产物 | `paper-assets/*/claims/claims.json` | `content/full.md` | 可做对照，但不是目标最终实现 |
| 未来 Phase0 | **待新增** | 输入资产层、日志、Schema、校验 | 清洗 / 章节识别 / 表格 / 图注 / chunk |
| 未来 OCR 子模块 | **待新增** | 图片文件、caption、OCR 环境配置、日志 | 视觉描述与 figure chunk 生成 |
| 未来 Phase1 | **待新增** | Phase0 输出、LLM 路由、嵌入、Schema、校验 | claim/evidence/entity 提取 |
| 未来 Phase2 | **待新增** | Phase1 输出、图算法、规则权重、LLM 升级策略 | 图构建 / 跨论文关系 / 置信传播 |
| 未来 Phase3 | **待新增** | Phase2 图结果、模板输出、Schema | 簇、矩阵、争议报告 |
| 未来 CLI / run orchestration | **待新增** | 全部阶段、日志、配置、validators | 真实命令入口与 run manifest |

## 8. 变更触点影响表

| 触点 | 变更类型 | 原因 | 风险等级 |
|------|----------|------|----------|
| `README.md` | 更新 | 补充系统目标、目录结构、真实 CLI、输入/输出说明 | 中 |
| `ENVIRONMENT.md` | 更新 | 增加 `L1/L2/L3/OCR` 环境变量结构与 secrets 迁移说明 | 高 |
| `AGENTS.md` | 轻量更新 | 补充本 feature 的文档与执行边界（如有必要） | 低 |
| `docs/index.md` | 更新 | 纳入新 docs 与阅读顺序 | 低 |
| `docs/module-dependencies.md` | 更新 | 增加 Phase0~3 与 provider/router 依赖图 | 中 |
| `docs/domain-models.md` | 更新 | 新增 paper/section/chunk/table/figure/claim/evidence/entity/cluster 模型 | 中 |
| `docs/logging.md` | 更新 | 明确 run_id / paper_id / phase / provider_tier / degraded 日志字段 | 中 |
| `docs/validation.md` | 更新 | 纳入新 Schema、validation target 与 CLI 验证入口 | 中 |
| `docs/api-spec.md` / `docs/openapi.md` / `openapi/openapi.yaml` | 评估更新 | 维持 health 模板或转为 CLI/file 接口说明 | 低 |
| `schemas/*` | 新增 | 新的数据契约与产物契约 | 高 |
| `logs.py` | 可能扩展 | 增加 batch 运行所需字段或 helper（尽量少改） | 中 |
| `validators.py` | 可能扩展 | 新 schema 名称、批量文件校验助手（可选） | 中 |
| `requirements.txt` | 更新 | 增加配置、数据模型、图算法、嵌入/LLM 依赖 | 高 |
| `paper_claim_graph/*`（或同等业务包） | 新增 | 实现最小可运行系统 | 高 |
| `runs/*` | 新增产物 | 作为真实 run / replay 来源 | 中 |

## 9. 架构候选

### 候选 A：单脚本串行管线

**描述**
- 用一个大脚本顺序执行 Phase0 → Phase1 → Phase2 → Phase3。
- 产物直接写到 `runs/<run_id>/`。

**优点**
- 上手快，适合从模板快速落地。
- CLI 面最少。

**缺点**
- 模块边界弱，Phase0/1/2/3 难以独立回归。
- 不利于 replay build 与 validation target 精准绑定。
- provider/router、OCR、graph、聚合输出都会耦合进单文件。
- 难以适应分层模型升级/降级策略。

**结论**
- 仅适合一次性原型，不适合当前 card-first / replay-first / docs-first 工作流。

### 候选 B：Artifact-First Batch Pipeline（推荐）

**描述**
- 保持 `paper-assets/` 作为输入与外部真实资料源。
- 新增业务包（建议 `paper_claim_graph/`），按 Phase0 / OCR / Phase1 / Phase2 / Phase3 拆分模块。
- 用统一 CLI 入口驱动批处理，所有执行写入 `runs/<run_id>/`，并通过 run manifest 记录输入来源、阶段状态、provider tier、degraded 标记。
- 每个阶段输出都有 JSON 合同，统一用 `validators.py` 校验，并通过 `logs.py` 记录关键步骤。

**优点**
- 符合模板的 docs-first、card-first、replay-friendly 模式。
- Phase0~3 可独立执行、独立验证、独立 replay。
- 便于把 10→15 篇论文缺口、provider secrets、模型分层策略都写入 run/config 契约。
- 易于形成 `validation-targets.json`、`regression-profile.json`、真实命令入口闭环。

**缺点**
- 初始文件数更多，需要先补齐文档、schema、配置层。
- 需要明确 run 目录、per-paper 中间产物、跨论文 graph 产物的边界。

**结论**
- 最符合当前仓库约束与后续 replay / execute / test 需求。

## 10. 推荐方案

### 推荐方案名

**Artifact-First Batch Pipeline（分阶段批处理 + typed artifacts + run manifest）**

### 推荐落地结构（scan 级别建议）

```text
paper_claim_graph/
├── __init__.py
├── cli.py                     # 真实命令入口：phase0/phase1/phase2/phase3/run-all
├── config.py                  # 只读取环境变量/本地私有配置，不落地 secrets
├── run_manifest.py            # run_id、输入论文列表、阶段状态、provider tier
├── phase0/
│   ├── clean.py
│   ├── sectioning.py
│   ├── tables.py
│   ├── figures.py
│   └── chunking.py
├── providers/
│   ├── llm_router.py          # L1/L2/L3 选择、升级/降级策略
│   └── ocr_router.py          # OCR / vision provider
├── phase1/
│   ├── extract_claims.py
│   ├── extract_evidence.py
│   ├── extract_entities.py
│   └── dedupe_links.py
├── phase2/
│   ├── build_graph.py
│   ├── relation_resolution.py
│   └── confidence.py
├── phase3/
│   ├── cluster.py
│   ├── matrix.py
│   └── report.py
└── io/
    ├── corpus.py
    └── artifacts.py
```

### 推荐产物边界

```text
paper-assets/<paper_id>/            # 真实输入，不作为运行态主输出目录
  content/content.json
  parse/mineru/full.md
  parse/mineru/images/*

runs/<run_id>/
  manifest.json
  papers/<paper_id>/phase0/*.json
  papers/<paper_id>/phase1/*.json
  graph/phase2/*.json
  reports/phase3/*.json
  logs/<log_id>/* 或复用根 logs/
```

### 推荐配置结构（仅结构，不含明文）

- `L1_PROVIDER` / `L1_BASE_URL` / `L1_MODEL` / `L1_API_KEY`
- `L2_PROVIDER` / `L2_BASE_URL` / `L2_MODEL` / `L2_API_KEY`
- `L3_PROVIDER` / `L3_BASE_URL` / `L3_MODEL` / `L3_API_KEY`
- `OCR_PROVIDER` / `OCR_BASE_URL` / `OCR_MODEL` / `OCR_API_KEY`
- `EMBEDDING_PROVIDER` / `EMBEDDING_BASE_URL` / `EMBEDDING_MODEL` / `EMBEDDING_API_KEY`

所有密钥必须来自环境变量或本地私有配置，不进入 repo、docs/cards、artifacts。

## 11. 初步 scope（MVP）

### MVP 必做

1. 建立统一 CLI：`phase0`、`phase1`、`phase2`、`phase3`、`run-all`。
2. 建立配置层：安全读取 L1/L2/L3/OCR/embedding 配置。
3. 建立 Phase0：清洗、章节类型识别、表格结构化、caption 配对、figure chunk 生成、文本 chunk 输出。
4. 建立 Phase1：claims / evidence / entities 提取与 per-paper 输出。
5. 建立 Phase2：claim graph、跨论文关系、置信传播。
6. 建立 Phase3：cluster、矩阵、争议报告、聚合摘要。
7. 为各阶段新增 Schema，并接入 `validators.py`。
8. 接入 `logs.py`，确保 run_id / phase / paper_id / provider tier 可追踪。
9. 文档闭环：README / ENVIRONMENT / AGENTS / docs。
10. 真实命令验证入口闭环：至少能对单篇论文和多篇论文跑通真实 CLI。

### MVP 暂不承诺

- Web 服务化接口。
- 前端高亮与 PDF 精确回跳。
- 大规模并发调度 / 队列系统。
- 复杂缓存、分布式图数据库、在线交互检索。

## 12. 初步真实命令入口（供 draft 锁定，不代表当前已可执行）

```powershell
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id <run_id>
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m py_compile logs.py validators.py
```

> 当前这些业务命令还**不存在**；必须在 review 选型与 draft 锁定后才能进入 execute。

## 13. 阻塞项 / 高风险项

1. **Secrets 高风险**：需求文档含明文 key/base_url，必须在 draft 中定义安全配置迁移方案。
2. **数据入口未闭合**：PRD 要求 15 篇论文，当前仓库只有 10 份真实 paper-assets。
3. **业务入口缺失**：当前没有任何真实 CLI / orchestration / run manifest。
4. **依赖缺口明显**：当前只有 `jsonschema`，无法直接实现 OCR、LLM、嵌入、图计算。
5. **Schema 缺口明显**：缺少 Phase0~3 及 run/corpus/graph 聚合数据合同。
6. **现有 claims 产物能力不足**：现有 `paper-assets/*/claims/claims.json` 仍是 rule-based 早期产物，无法替代目标系统。
7. **语料范围待确认**：当前真实样本主题并不完全受控，review 阶段需确认目标论文集合与 paper selection 规则。

## 14. 结论

- 当前**不能直接 execute**。
- 下一步必须先进入 **`feature_arch_review`**，由主 agent / 用户审核 scan 结论并选定架构方案。
- 只有 review 产出 `architecture-review-vN.md`、明确 `selected_option` 后，才能进入 **`feature_plan_draft`** 锁定正式 card。

## 15. 检查点

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已读文件包含 README.md / ENVIRONMENT.md / AGENTS.md
- [x] 已明确当前 mode=scan
- [x] 已完成全仓扫描结果
- [x] 已完成函数与入口扫描
- [x] 已覆盖 docs / Schema / 代码 / 输入资产 / 工作流资产
- [x] 已输出依赖关系表
- [x] 已输出变更触点影响表
- [x] 已输出至少两个架构候选与推荐方案
- [x] 已写入 `architecture-scan-v1.md`
- [x] 已写入 `artifacts/repo-map.json`
- [x] 已写入 `artifacts/dependency-map.json`
- [x] 已写入 `artifacts/affected-files.json`
- [x] 已初始化轻壳 `card-v1.md`
