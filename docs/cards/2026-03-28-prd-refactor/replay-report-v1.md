# Replay Build Report v1 — PRD Refactor

## 步骤 1：pwd

```bash
pwd
```

结果：`/e/Workspace/LLM_process`

## 步骤 2：检测 Python 虚拟环境

```bash
if [ -d .venv ]; then echo '.venv 已找到'; else echo '未找到 .venv'; fi
if [ -f .venv/Scripts/python.exe ]; then echo '.venv\\Scripts\\python.exe 已找到'; else echo '未找到虚拟环境 Python'; fi
printf 'VIRTUAL_ENV=%s\n' "$VIRTUAL_ENV"
```

结果：

- `.venv` 已找到
- `.venv\Scripts\python.exe` 已找到
- `VIRTUAL_ENV=`（未预激活；真实命令仍需显式使用 `.venv\Scripts\python.exe`）

## 步骤 3：读取 `.opencode/runtime/current-phase.json`

已读取：`.opencode/runtime/current-phase.json`

| 字段 | 结果 |
|------|------|
| `workflow` | `feature_change` |
| `phase` | `replay_build` |
| `card_dir` | `docs/cards/2026-03-28-prd-refactor` |
| `card_path` | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| `plan_locked` | `true` |
| `replay_locked` | `false` |
| `selected_option` | `Option B — PRD-aligned clean-slate refactor on top of current infra` |
| `allowed_next_agents` | `python`, `python-replay-build` |

判定：当前 phase 合法，且 `phase=replay_build`、`plan_locked=true`，允许继续执行 replay build。

## 步骤 4：读取当前锁定 card / execute 相关验证目标

已读取文件：

- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/architecture-scan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/architecture-review-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v1.md`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`

提取结果：

| 项目 | 结论 |
|------|------|
| execute 目标 | 对齐 Group A-F：docs → runtime → phase0 → phase1 → phase2/3 → schema/logging/gates |
| 高频回归需求 | compile/schema、provider-summary、单篇 phase0、单篇 phase1、三篇 run-all |
| 适合 replay 的验证 | 结构闭环、artifact 路径、source binding、manifest/log telemetry、invalid-run 语义 |
| 必须留给 formal test 的验证 | 质量阈值、3-run consistency、医学重点样本、release gate、非 replay 真实数据结论 |
| 涉及入口面 | 主要是 CLI + 文件契约 + runs/manifests/logs；当前不涉及 UI / db |

## 步骤 5：识别真实数据来源

已识别的真实来源家族：

1. **真实输入 paper-assets**：
   - `paper-assets/<paper_id>/content/content.json`
   - `paper-assets/<paper_id>/parse/mineru/full.md`
   - `paper-assets/<paper_id>/parse/mineru/layout.json`
   - `paper-assets/<paper_id>/parse/mineru/images/*`
   - `paper-assets/<paper_id>/parse/parse-artifact-manifest.json`
2. **真实 historical runs / manifests / logs**：
   - `runs/0d52e858-37e8-46ca-966a-a3757d6601b9/*`
   - `runs/bf503d9a-d102-446d-8297-83fe4fa5e399/*`
   - `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/*`
   - `runs/e5aebae5-c803-4535-a878-0d7bbbfb1c77/*`
   - `runs/63aba991-68de-444c-ba3e-fdf0fa74671a/*`
3. **真实 repo authority sources**：
   - locked card / validation targets / git management
   - product authority / quality authority

判定：未使用 fake mock；未把 legacy `claims/claims.json` 当 replay authority。

## 步骤 6：生成 replay 来源登记表

详细登记已写入：`docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`

摘要表：

| replay 资产 | 来源类型 | 真实来源位置 | 裁剪/录制方式 | 绑定的业务对象 | 覆盖范围 | 不覆盖项 |
|-------------|----------|--------------|---------------|----------------|----------|----------|
| `input-corpus.json` | `paper-assets + runs` | `paper-assets/6b096...`、`paper-assets/{017e...,047d...,421d...}`、`runs/0d52...`、`runs/e5ae...` | 仅登记真实 paper ids / 路径 / DOI / 绑定 run，不复制伪造内容 | 单篇 smoke、三篇 multi-paper、五篇 phase0 batch | execute 高频 CLI 回归语料选择 | 不作 formal acceptance |
| `historical-runs.json` | `runs` | `runs/0d52...`、`bf503...`、`9f94...`、`e5ae...`、`63aba...` | 提取 phase 覆盖、metrics、artifact/log/manifest 路径 | telemetry、结构回归、invalid-run 参考 | fast regression 参考 | 旧输出不可作新 goldens |
| `telemetry-contract.json` | `repo-source + runs` | locked card、validation-targets、真实 runs | 抽取必须保留/补齐的字段 contract | manifest/log/validator contract | timeout/retry/concurrency/invalid-run replay 目标 | 不代表这些指标已正式达标 |
| `coverage-matrix.json` | `repo-source` | card / validation / git plan | 固化 Group A-F 对应 replay checks | execute 节奏 | 供 primary-agent 审核 replay 完整性 | 不替代 execute-report |

## 步骤 7：设计 replay 回归方案与覆盖边界

### 7.1 Replay 目标

1. Group A/B：尽早发现 docs/runtime/route 的结构回退。
2. Group C/D：尽早发现新 `text.json + visuals.json -> prepared.md` 以及 `claims/evidences/entities` 闭环回退。
3. Group E/F：尽早发现 phase2/3 artifact、manifest/log、invalid-run contract 回退。

### 7.2 高频回归路径

| lane | 真实入口 | 回归对象 |
|------|----------|----------|
| 单篇 smoke | `6b096...` + `phase0/phase1` 命令 | canonical assembly、single-paper extraction、manifest source binding |
| 三篇 structural | `017e... + 047d... + 421d...` + `run-all --paper-limit 3` | graph/report structural integrity、multi-paper path |
| 五篇 phase0 baseline | `017e... + 047d... + 421d... + 43f... + 6b...` + phase0 batch | 图表/并发/visual-heavy path |
| invalid-run reference | `runs/63aba...` | `invalid_run` / `blocked_after_phase` / `gate_failures[]` contract |

### 7.3 不适合 replay、必须留给 formal test 的内容

- `human_input_doc/20260328-quality_/20260328-quality.md` 中的全部量化阈值
- 3-run consistency
- 医学重点样本专项集
- live provider readiness / SLA / retry success / fatal failure 统计
- non-replay real-data acceptance

## 步骤 8：生成 regression profile

已写入：`docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`

摘要：

| 字段 | 结果 |
|------|------|
| `mcp_required` | `false` |
| `fast_checks` | compile/schema/provider-summary 三类 |
| `replay_checks` | 单篇 phase0、单篇 phase1、三篇 run-all、telemetry contract |
| `real_test_required` | 全部 quality thresholds、3-run consistency、medical hard samples、release gate |
| `non_replay_acceptance` | formal test 必须用非 replay 真实数据 |

## 步骤 9：写入 replay 产物

已写入当前 `card_dir`：

- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/replay/input-corpus.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/replay/historical-runs.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/replay/telemetry-contract.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/replay/coverage-matrix.json`

## 步骤 10：完整 replay 构建结论

### 10.1 工作目录 / 虚拟环境 / phase

- 工作目录：`/e/Workspace/LLM_process`
- `.venv`：已找到
- 当前 phase：`replay_build`
- `PLAN_LOCKED`：`true`

### 10.2 已具备的 replay 覆盖

1. 真实语料选择明确
2. execute 分组与 replay checks 明确
3. invalid-run / telemetry contract 有真实 run 参考
4. formal-test-only 边界明确

### 10.3 当前已知限制

1. 历史 runs 仍基于旧架构，不能当新 canonical outputs golden。
2. 历史 live runs 中 timeout / retry 字段并未完整显式落盘；这正是 execute/F 组需要补齐并由 replay contract 追踪的内容。
3. 当前 CLI 若没有 deterministic paper allowlist 能力，execute 需补 replay 选纸能力以稳定复现本卡语料。

### 10.4 是否具备进入 `replay_locked` 的条件

**具备。**

理由：

1. 所需 card / validation / git inputs 已读取。
2. 真实来源登记表已完成。
3. replay 覆盖范围与不覆盖项已明确。
4. regression profile 已写入。
5. replay 资产已落到当前 card 目录。

> 后续只需主 agent 复核这些产物，即可决定是否推进到 `replay_locked`。

## 检查点

- [x] 已输出当前目录
- [x] 已输出虚拟环境检测
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 已确认当前 phase=`replay_build`
- [x] 已读取最新且锁定的 `card-vN.md`
- [x] 已输出真实数据来源登记表
- [x] 已输出 replay 覆盖范围 / 不覆盖项
- [x] 已输出 `regression-profile.json`
- [x] 已写入 replay 相关产物到当前 card 目录
