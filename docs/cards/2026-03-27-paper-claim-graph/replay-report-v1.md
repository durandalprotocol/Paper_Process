# Replay Report v1 — Paper Claim Graph

## 0. 执行元信息

| 项目 | 结果 |
|------|------|
| 工作目录 | `C:/Users/21983/Desktop/evidence-run-8eb0a5e8-7538-4aa4-9130-2d9e880e33f2-bundle` |
| 虚拟环境 | `.venv` 已找到；`.venv/Scripts/python.exe` 已找到 |
| 当前 workflow | `feature_change` |
| 当前 phase | `replay_build` |
| card_dir | `docs/cards/2026-03-27-paper-claim-graph` |
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` |
| selected_option | `Artifact-First Batch Pipeline` |
| mcp_required | `false` |

## 1. 已读文件

1. `.opencode/runtime/current-phase.json`
2. `docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
3. `docs/cards/2026-03-27-paper-claim-graph/architecture-scan-v1.md`
4. `docs/cards/2026-03-27-paper-claim-graph/architecture-review-v1.md`
5. `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json`
6. `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/content/content.json`
7. `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/parse/parse-artifact-manifest.json`
8. `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/parse/mineru/layout.json`
9. `paper-assets/017e8499-ef4b-4594-a8b9-41f53cb4e00a/claims/claims.json`
10. `runs/8eb0a5e8-7538-4aa4-9130-2d9e880e33f2/manifest.json`
11. `runs/8eb0a5e8-7538-4aa4-9130-2d9e880e33f2/papers/017e8499-ef4b-4594-a8b9-41f53cb4e00a/extraction.json`

## 2. 强制执行顺序回写

### 步骤 1：工作目录

- 已确认当前目录为 `C:/Users/21983/Desktop/evidence-run-8eb0a5e8-7538-4aa4-9130-2d9e880e33f2-bundle`。

### 步骤 2：Python 虚拟环境

- `.venv` 已存在。
- `.venv/Scripts/python.exe` 已存在。

### 步骤 3：读取 current-phase

- `workflow=feature_change`
- `phase=replay_build`
- `card_dir=docs/cards/2026-03-27-paper-claim-graph`
- `card_path=docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- `plan_locked=true`
- `replay_locked=false`
- `selected_option=Artifact-First Batch Pipeline`
- `allowed_next_agents=[python, python-replay-build]`

### 步骤 4：读取锁定 card / validation targets

- execute 目标：单篇 `phase0`、单 run 的 `phase1→phase3`、以及 10 篇 `run-all`。
- 高频回归需求：优先单篇与 3 篇代表集，再到 10 篇全量。
- 适合 replay：CLI / 文件路径、paper-assets inventory、未来真实 run snapshots。
- 必须留给 test：live provider / OCR、10 篇全量正式质量、15+ 扩展真实性、未录制新输入结论。
- 验证类型：当前以 CLI / 文件 / runs 为主；不需要 UI / MCP。

### 步骤 5：识别真实数据来源

1. `paper-assets/*`：当前唯一可直接锁定的真实输入源。
2. `L1_*`/`L2_*`/`L3_*`/`OCR_*`/`EMBEDDING_*`：仅允许脱敏结构进入 replay 资产。
3. `runs/<run_id>`：当前仓库存在 `runs/8eb0a5e8-7538-4aa4-9130-2d9e880e33f2/`，但它是 evidence-run workspace，不是本 feature execute 产生的 Phase0~3 typed artifact run，不能当作正式 run-snapshot replay 来源。

### 步骤 6：生成 replay 来源登记表

- 已写入 `replay-sources-v1.md`。
- 已把当前可用来源、待补来源、非合格候选来源分别登记。

### 步骤 7：设计 replay 回归方案与覆盖边界

- 已写入 `replay-plan-v1.md`。
- 当前方案聚焦 CLI / 文件路径回归，`mcp_required=false`。
- 已明确“现在能做什么”和“必须等首次 execute real run 后补什么”。

### 步骤 8：生成 regression profile

- 已写入 `artifacts/regression-profile.json`。
- 内容包含 `fast_checks`、`replay_checks`、`real_test_required`、`non_replay_acceptance`，并标明 `run_snapshot_ready=false`、`mcp_required=false`。

### 步骤 9：写入 replay 产物

已写入：

1. `docs/cards/2026-03-27-paper-claim-graph/replay-plan-v1.md`
2. `docs/cards/2026-03-27-paper-claim-graph/replay-sources-v1.md`
3. `docs/cards/2026-03-27-paper-claim-graph/replay-report-v1.md`
4. `docs/cards/2026-03-27-paper-claim-graph/artifacts/regression-profile.json`
5. `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/paper-assets/corpus-inventory.json`
6. `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/paper-assets/representative-subset.json`
7. `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/config/provider-config-structure.json`
8. `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/runs/pending-run-snapshots.json`

## 3. 真实数据来源登记表

| replay 资产 | 来源类型 | 真实来源位置 | 裁剪方式 | 覆盖范围 | 不覆盖项 |
|-------------|----------|--------------|----------|----------|----------|
| `corpus-inventory.json` | `paper_assets/filesystem` | `paper-assets/*` | 路径和统计登记 | execute 前真实输入回归 | run outputs |
| `representative-subset.json` | `paper_assets/filesystem` | 10 篇中的 3 篇真实 paper | 只保留 paper_id / 路径 / 选择理由 | 3 篇快速回归 | 10 篇全量结论 |
| `provider-config-structure.json` | `config_structure` | env var 结构 | 仅变量名脱敏结构 | secret 边界 | live provider 行为 |
| `pending-run-snapshots.json` | `runs/pending` | 未来 execute `runs/<run_id>` | 先登记后补采 | execute 后 snapshot replay 规划 | 当前阶段 Phase1→Phase3 replay |

## 4. 覆盖范围 / 不覆盖项

### 4.1 当前已覆盖

- 10 篇 paper-assets inventory。
- 3 篇代表集裁剪。
- CLI / 文件路径优先的回归基线。
- execute 首次真实 run 后的 snapshot 补齐规则。

### 4.2 当前未覆盖

- execute 真实 `runs/<run_id>/papers/<paper_id>/phase0/*.json`。
- execute 真实 `phase1/*.json`、`graph/phase2/*.json`、`reports/phase3/*.json`。
- live provider / OCR、10 篇全量正式结论、15+ 扩展真实性。

## 5. Regression Profile 摘要

- `mcp_required=false`
- `run_snapshot_ready=false`
- `fast_checks`：结构快检、单篇 Phase0、3 篇代表集
- `replay_checks`：当前 paper-assets 回归 + execute 后 snapshot 回归
- `real_test_required`：formal test 必须重新使用非 replay 真实数据

## 6. 结论

- 已完成本 card 目录下 replay 规划、来源登记、报告和 regression profile 写入。
- 已如实登记：**当前没有本 feature execute 产生的合格 run snapshot**。
- 已明确：现阶段可从 `paper-assets/*` 直接构建输入侧 replay 素材；run-snapshot 类资产必须等 execute 首次真实 run 后补齐。
- 在当前边界已清晰、后续补齐规则已落盘的前提下，**具备推进到 `replay_locked` 的文档条件**。

## 7. 检查清单

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已确认当前 `phase=replay_build`
- [x] 已读取最新且锁定的 `card-v2.md`
- [x] 已读取 `architecture-scan-v1.md`
- [x] 已读取 `architecture-review-v1.md`
- [x] 已读取 `artifacts/validation-targets.json`
- [x] 已输出真实数据来源登记表
- [x] 已输出 replay 覆盖范围 / 不覆盖项
- [x] 已输出 `artifacts/regression-profile.json`
- [x] 已写入 replay 相关产物到当前 card 目录
