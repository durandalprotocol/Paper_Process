# Replay Plan v1 — Paper Claim Graph

## 0. Replay Build Context

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| phase | `replay_build` |
| card_dir | `docs/cards/2026-03-27-paper-claim-graph` |
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` |
| selected_option | `Artifact-First Batch Pipeline` |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` |
| mcp_required | `false` |

## 1. 强制执行顺序

1. 先基于 `paper-assets/*` 建立**真实输入 inventory**，不复制大体量正文与图片，只登记路径、数量与代表集。
2. 先把 execute 前即可使用的**CLI / 文件路径回归素材**锁定到 `artifacts/replay/`。
3. execute 首次真实 run 产生后，再补齐 `runs/<run_id>/manifest.json`、`papers/<paper_id>/phase0/*.json`、`phase1/*.json`、`graph/phase2/*.json`、`reports/phase3/*.json` 类型的 run-snapshot replay 资产。
4. execute 阶段高频回归仅可引用本目录中的 replay 资产与后续真实 run snapshot；formal test 仍必须使用非 replay 真实数据重新给结论。

## 2. 当前阶段 replay 目标

- 为 execute 提供**输入侧高频回归基线**：真实 corpus inventory、代表性 3 篇子集、脱敏 provider 配置结构。
- 为 execute 提供**首次真实 run 后的补齐规则**：一旦出现符合本 feature 合同的 `runs/<run_id>/`，即可登记并回接到 Phase1→Phase3 replay。
- 明确当前阶段**不引入 UI 假设**，优先围绕 CLI 与文件产物路径设计回归。

## 3. 当前可直接构建 vs 需 execute 后补齐

### 3.1 当前可直接构建的 replay / 回归素材

| 资产 | 来源 | 构建方式 | 绑定入口 | 覆盖范围 | 不覆盖项 |
|------|------|----------|----------|----------|----------|
| `artifacts/replay/paper-assets/corpus-inventory.json` | 真实 `paper-assets/*` | 仅登记 10 篇论文的路径、文件存在性、图片数、legacy claims 参考路径 | `phase0 --input-root paper-assets --paper-limit 1`、`run-all --input-root paper-assets --paper-limit 3/10` | Phase0 输入完整性、immutable input 边界、代表集挑选依据 | 任何 `runs/<run_id>` 生成物、schema-valid phase 输出 |
| `artifacts/replay/paper-assets/representative-subset.json` | 真实 `paper-assets/*` | 从 10 篇中裁剪 3 篇代表集，只保留 paper_id、路径与选择理由 | `run-all --input-root paper-assets --paper-limit 3` | execute 早期 3 篇快速回归的真实输入集合 | 10 篇全量结论、Phase1/2/3 正确性 |
| `artifacts/replay/config/provider-config-structure.json` | 真实需求约束 + locked card | 只保留 `L1_*`、`L2_*`、`L3_*`、`OCR_*`、`EMBEDDING_*` 结构，不保留任何真实值 | config loader / provider router | 配置结构回归、secret 边界回归 | live provider 连通性、真实 key/endpoint 行为 |
| `artifacts/replay/runs/pending-run-snapshots.json` | 当前仓库状态 | 登记“尚无 execute 产生的合格 run snapshot”与未来必补清单 | `phase1 --run-id <run_id>`、`phase2 --run-id <run_id>`、`phase3 --run-id <run_id>` | execute 首次真实 run 之后的 replay 采集规则 | 当前无法直接 replay Phase1→Phase3 |

### 3.2 必须等待 execute 首次真实 run 后补齐的 run-snapshot 类资产

| 待补资产 | 未来真实来源 | 触发时机 | 作用 |
|----------|--------------|----------|------|
| `runs/<run_id>/manifest.json` snapshot | execute 首次真实 `phase0` 或 `run-all` | 首个 run_id 生成后 | 锁定 run 维度回归上下文 |
| `runs/<run_id>/papers/<paper_id>/phase0/*.json` snapshot | execute 真实 Phase0 输出 | 单篇或 3 篇回归跑通后 | 支撑 Phase0 artifact 级 replay |
| `runs/<run_id>/papers/<paper_id>/phase1/*.json` snapshot | execute 真实 Phase1 输出 | 首次 `phase1 --run-id <run_id>` 后 | 支撑 claims/evidences/entities replay |
| `runs/<run_id>/graph/phase2/*.json` snapshot | execute 真实 Phase2 输出 | 首次 `phase2 --run-id <run_id>` 后 | 支撑 graph/confidence replay |
| `runs/<run_id>/reports/phase3/*.json` snapshot | execute 真实 Phase3 输出 | 首次 `phase3 --run-id <run_id>` 后 | 支撑 report/clusters/matrix replay |

## 4. Replay Check 设计

| replay check | 真实入口命令 | 当前状态 | 依赖 replay 资产 | 覆盖范围 | 不覆盖项 | MCP |
|--------------|--------------|----------|------------------|----------|----------|-----|
| 结构快检 | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` + `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | 可执行 | `provider-config-structure.json` | 代码/Schema 入口存在性 | 业务产物正确性 | `false` |
| 单篇 Phase0 真实输入回归 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | 可执行 | `corpus-inventory.json` | 单篇论文真实输入读入、路径边界、Phase0 入口冒烟 | 尚未产出的 Phase0 artifact 细节 | `false` |
| 3 篇代表集 execute 快回归 | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3` | 可执行 | `representative-subset.json` | 代表集 CLI 入口与 corpus 裁剪路径 | 10 篇全量、live provider 真实性能 | `false` |
| 首次 run snapshot 采集 | execute 首次真实 `phase0/phase1/phase2/phase3/run-all` | 待 execute | `pending-run-snapshots.json` | 把真实输出转成后续 replay 来源 | 当前未产生时不能替代 |
| Phase1→Phase3 snapshot replay | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id>` / `phase2` / `phase3` | 待 execute | 首次真实 run snapshot | 高频回归 claims/graph/report | formal test 结论、未录制新输入 |

## 5. 覆盖边界

### 5.1 当前 replay 覆盖范围

1. 10 篇真实 `paper-assets/*` 的输入路径与文件完备性登记。
2. 单篇与 3 篇代表集的 execute 前 CLI / 文件路径回归基线。
3. 脱敏 provider 配置结构与 secret 边界。
4. execute 首次真实 run 后需要补采的 run-snapshot 清单与约束。

### 5.2 当前 replay 不覆盖项

1. 任何尚未真实产生的 `runs/<run_id>/papers/<paper_id>/phase0/*.json`、`phase1/*.json`、`graph/phase2/*.json`、`reports/phase3/*.json`。
2. live provider / OCR 在真实环境中的联通性、降级路径与质量表现。
3. 10 篇全量 run 的正式正确性与鲁棒性结论。
4. 15+ papers 扩展真实性结论。
5. 新鲜输入、未录制 run、未裁剪样本上的正式验收结论。

## 6. Execute 期间的补齐规则

1. 先跑单篇 `phase0`，记录首个真实 `run_id`。
2. 再跑 3 篇代表集 `run-all --paper-limit 3`，把 `manifest.json`、per-paper phase 产物、graph/report 产物登记到 `artifacts/replay/runs/`。
3. 若 provider 或 OCR 路径涉及输出摘要，只保留脱敏结构，不复制任何明文 key / 私有 endpoint。
4. 若 execute 期间未生成符合合同的 run snapshot，则不得声称 Phase1→Phase3 replay 已就绪。

## 7. 结论

- 当前 replay 方案以 **CLI / 文件路径** 为主，`mcp_required=false`。
- 当前已经具备 execute 前的 corpus / config / subset replay 素材。
- Phase1→Phase3 的 run-snapshot 类 replay 资产必须在 execute 首次真实 run 后补齐。
- replay 仅服务 execute 高频回归，**不能冒充 formal test**。

## 8. 检查清单

- [x] 已区分当前可直接构建素材与 execute 后补齐素材
- [x] 已明确 `mcp_required=false`
- [x] 已优先围绕 CLI / 文件路径设计回归
- [x] 已明确 formal test 必须使用非 replay 真实数据
- [x] 已明确无 execute 真实 run snapshot 时的覆盖边界
