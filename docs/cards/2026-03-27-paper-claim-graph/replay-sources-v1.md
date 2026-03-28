# Replay Sources v1 — Paper Claim Graph

## 0. 来源登记上下文

| 项目 | 值 |
|------|----|
| card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` |
| architecture | `Artifact-First Batch Pipeline` |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` |
| mcp_required | `false` |

## 1. 当前确认的真实来源

### 1.1 合格真实来源

| replay 资产 | 来源类型 | 真实来源位置 | 裁剪/录制方式 | 绑定的业务对象 | 覆盖范围 | 不覆盖项 |
|-------------|----------|--------------|---------------|----------------|----------|----------|
| `artifacts/replay/paper-assets/corpus-inventory.json` | `paper_assets/filesystem` | `paper-assets/*/content/content.json`、`paper-assets/*/parse/parse-artifact-manifest.json`、`paper-assets/*/parse/mineru/full.md`、`paper-assets/*/parse/mineru/images/*`、`paper-assets/*/parse/mineru/layout.json` | 仅做路径登记、文件存在性检查、图片数统计，不复制正文/图片 | `phase0` CLI 输入、paper manifest 边界 | 10 篇真实论文输入 inventory、immutable input 边界 | 任何 execute 产物与 Phase0 输出正确性 |
| `artifacts/replay/paper-assets/representative-subset.json` | `paper_assets/filesystem` | 同上，从 10 篇中选 3 篇 | 只裁剪 `paper_id`、文件路径、复杂度理由；不复制全文 | `run-all --paper-limit 3` 的代表性子集 | execute 早期 3 篇真实输入回归 | 10 篇全量结论、Phase1/2/3 正确性 |
| `artifacts/replay/config/provider-config-structure.json` | `config_structure` | `L1_*`、`L2_*`、`L3_*`、`OCR_*`、`EMBEDDING_*` | 只保留变量名与脱敏结构，不保留真实值 | `config.py`、provider router、degraded 标记 | secret 边界、配置结构回归 | live provider / OCR 联通性 |
| `artifacts/replay/runs/pending-run-snapshots.json` | `runs/pending` | 未来 `runs/<run_id>/manifest.json`、`runs/<run_id>/papers/<paper_id>/phase0/*.json`、`phase1/*.json`、`graph/phase2/*.json`、`reports/phase3/*.json` | 当前只能登记待补清单；等 execute 首次真实 run 后再录制 | `phase1`、`phase2`、`phase3`、`run-all` 输出 | 为后续 run-snapshot replay 设边界 | 当前阶段无法直接 replay Phase1→Phase3 |

### 1.2 当前发现但**不作为本阶段合格 run-snapshot replay 来源**的候选

| 来源候选 | 现状 | 不纳入原因 | 结论 |
|----------|------|------------|------|
| `paper-assets/*/claims/claims.json` | 10 篇均存在真实 rule-based claims | `card-v2.md` 已明确它们只能做对照样本，不能当目标系统 canonical 输出 | 仅可做参考，不进入正式 run-snapshot replay |
| `runs/8eb0a5e8-7538-4aa4-9130-2d9e880e33f2/` | 存在真实 evidence-run workspace，含 `manifest.json`、`papers/*/source.json`、`extraction.json` | 该 run 不是本 feature execute 生成的 `phase0~phase3` typed artifact run；缺少 `papers/<paper_id>/phase0/*.json`、`phase1/*.json`、`graph/phase2/*.json`、`reports/phase3/*.json` 结构 | 记为“现有非合格 run 候选”，不得冒充 execute run snapshot |

## 2. 真实来源登记摘要

1. **当前阶段真正可锁定的 replay 来源是 `paper-assets/*` 与脱敏 config 结构**。
2. **当前不存在本 feature execute 产生的合格 `runs/<run_id>` snapshot**；因此 Phase1→Phase3 replay 资产只能登记为待补。
3. **任何来源裁剪都只允许保留路径、统计、subset 选择与脱敏结构**，不得把明文 key / 私有 endpoint 写入 replay 产物。

## 3. 覆盖范围 / 不覆盖项

### 3.1 已覆盖

- 10 篇真实 paper-assets 的输入源登记。
- 代表性 3 篇子集的裁剪依据。
- execute 前 CLI / 文件路径回归所需的来源清单。
- execute 首次真实 run 后的 replay 补采规则。

### 3.2 未覆盖

- 真实 Phase0/1/2/3 产物级 snapshot。
- live provider / OCR 的真实环境行为。
- 10 篇全量正式结论。
- 非 replay 正式 test 所需的新鲜真实数据结论。

## 4. 结论

- 当前 replay 来源登记满足 execute 前的真实来源约束。
- 当前无合格 execute run snapshot 的事实已登记，不使用无来源 mock 补位。
- formal test 仍必须基于非 replay 真实数据重新给结论。

## 5. 检查清单

- [x] 已逐项登记真实来源
- [x] 已写明裁剪方式
- [x] 已写明覆盖范围与不覆盖项
- [x] 已写明现阶段无 execute run snapshot 的边界
- [x] 已写明 formal test 不能复用 replay 结论
