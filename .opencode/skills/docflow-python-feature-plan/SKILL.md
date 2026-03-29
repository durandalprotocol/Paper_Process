---
name: docflow-python-feature-plan
description: "为当前 Python 单仓库项目输出完整 Feature 规划，并写入版本化 card；支持 scan / draft 双模式。"
---

# Feature 规划 Agent Skill

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: pwd
步骤 2: 检测 Python 虚拟环境
步骤 3: 读取 `.opencode/runtime/current-phase.json`（必须）
步骤 4: 读取 README.md / ENVIRONMENT.md / AGENTS.md（必须）
步骤 5: 判定当前 mode=scan 或 mode=draft（必须）
步骤 6A: mode=scan 时执行全仓扫描（必须）
步骤 7A: mode=scan 时执行全仓函数与入口扫描（必须）
步骤 8A: mode=scan 时读取相关 Schema / 代码 / 日志 / docs
步骤 9A: mode=scan 时构建依赖关系表与影响表（必须）
步骤 10A: mode=scan 时输出架构候选与推荐方案（必须）
步骤 11A: mode=scan 时写入 architecture-scan / artifacts / 轻壳 card
步骤 12A: mode=scan 时输出完整 scan 报告
步骤 6B: mode=draft 时读取当前 card 目录已有产物（必须）
步骤 7B: mode=draft 时确认已选架构与范围边界（必须）
步骤 8B: mode=draft 时填写文档优先级表（必须）
步骤 9B: mode=draft 时补全或升级正式 card
步骤 10B: mode=draft 时写入 PRD 对齐 / 最优实现监督产物
步骤 11B: mode=draft 时执行 PLAN_LOCKED 锁定校验
步骤 12B: mode=draft 时按完整格式输出计划
```

**检查点**：
- [ ] 已输出当前目录
- [ ] 已输出虚拟环境检测
- [ ] 已读取 `.opencode/runtime/current-phase.json`
- [ ] 已读文件包含 README.md / ENVIRONMENT.md / AGENTS.md
- [ ] 已明确当前 mode
- [ ] mode=scan 时已完成全仓扫描结果
- [ ] mode=scan 时已输出依赖关系表与变更触点影响表
- [ ] mode=scan 时已写入 `architecture-scan-vN.md` 与 `artifacts/*.json`
- [ ] mode=draft 时已读取当前 card 目录既有产物
- [ ] mode=draft 时已填写文档优先级表，且 P0 完整
- [ ] mode=draft 时已创建或升级正式 card
- [ ] mode=draft 时已写入 `artifacts/validation-targets.json`
- [ ] mode=draft 时已写入 `git-management-vN.md`
- [ ] mode=draft 时已写入 `prd-alignment-review-vN.md`
- [ ] mode=draft 时已写入 `optimality-review-vN.md`
- [ ] mode=draft 时已写入 `artifacts/prd-audit-result.json`
- [ ] mode=draft 时已输出计划锁定状态（PLAN_LOCKED）

---

## ⛔ 硬性约束

- ✅ 先读取 phase，再决定当前 mode
- ✅ `mode=scan` 是 feature 阶段唯一允许全仓扫描的阶段
- ✅ `mode=draft` 禁止 repo-wide rescan
- ✅ 文档（README / ENVIRONMENT / AGENTS / docs）优先级为 P0
- ✅ 必须显式读取 PRD，并把“对齐 PRD”作为正式规划主约束
- ✅ 必须默认追求当前阶段约束下的最优实现，并在正式计划中论证为什么当前方案是最优实现
- ✅ 所有测试命令必须是程序真实命令
- ✅ 规划产物必须写入当前 card 目录
- ✅ 正式计划必须写入 `docs/cards/YYYY-MM-DD-[topic]/card-vN.md`
- ✅ `mode=draft` 必须写出或升级 `git-management-vN.md`
- ✅ 若同主题已有 card，必须升级到下一个版本号
- ✅ 输出给用户的计划正文必须与 card 中计划正文一致
- ✅ 若 audit 仍阻断，必须继续补强方案、补齐证据并再次审查，直到 audit 不再阻断；不是等待人类确认是否继续
- ❌ 禁止直接改业务代码
- ❌ 禁止把 chat 摘要当作 card 正文
- ❌ 禁止用 pytest 或 tests 脚本替代真实命令

---

## 步骤 1：获取工作目录
```powershell
Get-Location
```

## 步骤 2：检测 Python 虚拟环境
```powershell
if (Test-Path .venv) { '.venv 已找到' } else { '未找到 .venv' }
if (Test-Path .venv\Scripts\python.exe) { '.venv\Scripts\python.exe 已找到' } else { '未找到虚拟环境 Python' }
Write-Output "VIRTUAL_ENV=$env:VIRTUAL_ENV"
```

## 步骤 3：读取 `.opencode/runtime/current-phase.json`
必须读取：
- `.opencode/runtime/current-phase.json`

必须提取：
- workflow
- phase
- card_dir
- card_path
- architecture_selected
- selected_option
- ask_allowed
- feature_plan_session_id

若文件不存在、字段缺失、或当前 phase 不是 `feature_arch_scan` / `feature_plan_draft`：立即停止。

## 步骤 4：读取 README.md / ENVIRONMENT.md / AGENTS.md
必须读取：
- README.md
- ENVIRONMENT.md（如存在）
- AGENTS.md（如存在）

提取：
- 项目目标
- phase / card 边界
- 文档职责
- 当前 workflow 约束
- 当前 PRD 约束

## 步骤 5：判定 mode
- 若 `phase=feature_arch_scan` → `mode=scan`
- 若 `phase=feature_plan_draft` → `mode=draft`
- 否则：立即停止并输出失败原因

---

# mode=scan

## 步骤 6A：全仓扫描
```powershell
rg --files
rg --files -g "*.py"
rg --files -g "*.json"
rg --files -g "*.md"
```
按目录整理为：代码、Schema/配置、文档、运行产物、工作流资产。

## 步骤 7A：全仓函数与入口扫描
```powershell
rg -n "if __name__|def main|def run_" -g "*.py"
rg -n "def " -g "*.py"
rg -n "validate_input|validate_output|validate_file|setup_loggers|log_step|log_data|log_warning|@trace" -g "*.py"
```

## 步骤 8A：读取相关 Schema / 代码 / 日志 / docs
至少覆盖：
- `docs/index.md`
- `docs/workflows.md`
- `docs/module-dependencies.md`
- 相关 `schemas/*.json`
- 相关 `*.py`
- `logs/*` 最新记录（如存在）

## 步骤 9A：构建依赖关系表
至少输出两张表：
1. 模块 / 函数依赖关系表
2. 变更触点影响表

## 步骤 10A：输出架构候选与推荐方案
必须输出：
- 功能目标（一句话）
- 约束条件
- 架构候选（至少 2 个）
- 推荐方案
- 风险
- 初步 scope

## 步骤 11A：写入 scan 产物
必须写入当前 `card_dir`：
- `architecture-scan-vN.md`
- `artifacts/repo-map.json`
- `artifacts/dependency-map.json`
- `artifacts/affected-files.json`
- 如当前还没有 `card-vN.md`，允许初始化轻壳 `card-vN.md`

## 步骤 12A：输出完整 scan 报告
必须输出：
- 工作目录
- 虚拟环境
- 当前 phase 与 mode
- 全仓扫描结果
- 已读文件
- 依赖关系表
- 变更触点影响表
- 架构候选与推荐方案
- 产物写入路径

---

# mode=draft

## 步骤 6B：读取当前 card 目录已有产物
必须读取当前 `card_dir` 中已存在的：
- 最新 `architecture-scan-vN.md`
- 最新 `architecture-review-vN.md`
- 最新 `ask-notes-vN.md`（如存在）
- 最新 `card-vN.md`（如存在）
- 最新 `git-management-vN.md`（如存在）
- `artifacts/*.json`

## 步骤 7B：确认已选架构与范围边界
必须确认：
- `architecture_selected=true`
- `selected_option` 已存在
- 当前 card 目录中已有 review 结论

若任一不满足：立即停止，禁止进入 draft。

## 步骤 8B：文档优先级表
| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新计划 | P0 | [已完成/待补充] | 未完成不得锁定 |
| AGENTS.md 更新计划 | P0 | [已完成/待补充] | phase / plugin 规则必须闭环 |
| ENVIRONMENT.md 更新计划 | P0 | [已完成/待补充] | 环境与排障闭环 |
| docs/* 更新计划 | P0 | [已完成/待补充] | 多文档职责必须闭环 |
| Schema 更新计划 | P1 | [已完成/待补充] | 与文档一致 |
| 代码修改计划 | P1 | [已完成/待补充] | 与文档一致 |
| 真实命令测试计划 | P1 | [已完成/待补充] | 禁止 pytest |
| Replay 构建输入计划 | P1 | [已完成/待补充] | execute 前的 replay 来源、覆盖范围、回归路径 |

## 步骤 9B：补全或升级正式 card
路径固定：
`docs/cards/YYYY-MM-DD-[topic]/card-vN.md`

正式 card 必须包含：
- 标题与主题
- 当前版本与上一版本关系
- 计划正文
- 显式的 PRD 对齐说明
- 显式的最优实现说明
- 触点文件 / 函数
- 文档更新项
- Schema / 日志 / 校验计划
- 执行命令
- replay 构建输入
- 真实命令测试命令
- 验收标准
- `PLAN_LOCKED=true` 或 `PLAN_LOCKED=false`

并且必须写入：
- `artifacts/validation-targets.json`
- `git-management-vN.md`
- `prd-alignment-review-vN.md`
- `optimality-review-vN.md`
- `artifacts/prd-audit-result.json`

`artifacts/validation-targets.json` 至少要覆盖：
- 执行目标
- 关键验证点
- 最小真实回归入口
- 哪些结论必须留给非 replay 正式 test

`git-management-vN.md` 至少要覆盖：
- 预期改动分组
- 每组改动完成后的最小相关回归要求
- 每次提交必须覆盖整个仓库当前工作区的规则
- 提交消息模板
- 关键回退点说明

## 步骤 10B：写入 PRD 对齐 / 最优实现监督产物
必须写清：
- 当前计划如何对齐 PRD
- 为什么当前方案属于当前阶段约束下的最优实现
- 明确拒绝的次优方案 / 临时方案 / 低标准方案
- 当前阻断项、缺失证据、是否允许推进到 plan_locked

在 scan 完成后，必须显式调用 `python-prd-audit`；若 audit 阻断，继续修正 scan 产物后再审。
在 draft 完成后，必须再次显式调用 `python-prd-audit`；若 audit 阻断，继续修正 draft 产物后再审。

## 步骤 11B：PLAN_LOCKED 锁定校验
仅当以下全部满足时可设为 `true`：
- [ ] `mode=scan` 已完成并存在 scan 产物
- [ ] 依赖关系表与变更触点影响表完成
- [ ] 架构已选定且 review 已完成
- [ ] 功能目标与范围边界明确
- [ ] README / AGENTS / ENVIRONMENT / docs 更新计划明确
- [ ] Schema / 日志 / 校验计划明确
- [ ] `artifacts/validation-targets.json` 已写入且与正式 card 一致
- [ ] `git-management-vN.md` 已写入且与正式 card 中的提交策略一致
- [ ] `prd-alignment-review-vN.md` 已写入且与正式 card 一致
- [ ] `optimality-review-vN.md` 已写入且与正式 card 一致
- [ ] `artifacts/prd-audit-result.json` 已写入且结论允许推进
- [ ] replay 构建输入、真实来源要求、回归路径明确
- [ ] 执行命令与真实测试命令明确
- [ ] 文档优先级表中 P0 已完成
- [ ] 未决策项为 0

否则：`PLAN_LOCKED=false`，禁止进入 execute。

## 步骤 12B：输出完整计划
必须输出：
- 工作目录
- 虚拟环境
- 当前 phase 与 mode
- 已读文件
- 当前 card 目录读取结果
- Feature 目标与范围
- PRD 对齐说明
- 最优实现说明
- 文档优先级表
- 显式执行计划
- 计划锁定状态（PLAN_LOCKED）
- card 路径
