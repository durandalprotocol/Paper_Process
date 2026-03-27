---
name: docflow-python-replay-build
description: "为当前 Python 单仓库项目基于真实来源构建 replay 环境与 regression profile，并写入当前 card 目录。"
---

# Replay 构建 Agent Skill

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: pwd
步骤 2: 检测 Python 虚拟环境
步骤 3: 读取 `.opencode/runtime/current-phase.json`（必须）
步骤 4: 读取当前锁定 card / execute 相关验证目标（必须）
步骤 5: 识别真实数据来源（必须）
步骤 6: 生成 replay 来源登记表（必须）
步骤 7: 设计 replay 回归方案与覆盖边界（必须）
步骤 8: 生成 regression profile（必须）
步骤 9: 写入 replay-plan / replay-sources / replay-report / artifacts
步骤 10: 输出完整 replay 构建报告
```

**检查点**：
- [ ] 已输出当前目录
- [ ] 已输出虚拟环境检测
- [ ] 已读取 `.opencode/runtime/current-phase.json`
- [ ] 已确认当前 phase=`replay_build`
- [ ] 已读取最新且锁定的 `card-vN.md`
- [ ] 已输出真实数据来源登记表
- [ ] 已输出 replay 覆盖范围 / 不覆盖项
- [ ] 已输出 `regression-profile.json`
- [ ] 已写入 replay 相关产物到当前 card 目录

---

## ⛔ 硬性约束

- ✅ 只允许基于真实来源构建 replay
- ✅ 必须明确每份 replay 资产对应的真实来源、裁剪方式、覆盖边界
- ✅ replay 只服务 execute 高频反馈，不得作为最终验收结论
- ✅ 必须把 replay 产物写入当前 card 目录
- ✅ 必须为 execute 输出可执行的 `regression-profile.json`
- ❌ 禁止用无来源说明的 mock 代替关键业务数据
- ❌ 禁止把 replay 结果写成“正式测试通过”
- ❌ 禁止跳过来源说明直接生成 replay 资产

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
- plan_locked
- replay_locked
- selected_option
- allowed_next_agents

若当前 `phase` 不是 `replay_build`：立即停止。
若 `plan_locked!=true`：立即停止。

## 步骤 4：读取当前锁定 card / execute 相关验证目标
至少读取：
- 最新 `card-vN.md`
- 最新 `architecture-scan-vN.md`
- 最新 `architecture-review-vN.md`
- `artifacts/validation-targets.json`
- 当前 card 目录中的其他 execute / test 前置产物（如存在）

必须提取：
- execute 目标
- 高频回归需求
- 哪些验证适合 replay
- 哪些验证必须留给 test
- 是否涉及 UI / CLI / API / db / runs

## 步骤 5：识别真实数据来源
真实来源只允许来自：
- 真实 db 裁剪
- 真实 runs 快照
- 真实请求 / 响应录制
- 真实 UI 状态与最小交互路径

必须按来源类型逐项列出：
- 来源位置
- 采集方式
- 裁剪方式
- 对应业务接口 / 表 / 页面 / runs
- 覆盖哪些 execute 场景
- 哪些场景不覆盖

## 步骤 6：生成 replay 来源登记表
必须输出登记表：

| replay 资产 | 来源类型 | 真实来源位置 | 裁剪/录制方式 | 绑定的业务对象 | 覆盖范围 | 不覆盖项 |
|-------------|----------|--------------|---------------|----------------|----------|----------|
| [资产名] | [db/runs/api/ui] | [路径/接口/页面] | [说明] | [表/接口/页面/命令] | [说明] | [说明] |

并将该登记写入：
- `replay-sources-vN.md`

## 步骤 7：设计 replay 回归方案与覆盖边界
必须输出：
- replay 目标
- 高频回归路径
- 每条 replay check 对应的真实入口
- 是否需要 MCP / CLI / UI / API 验证
- 不适合 replay、必须留给 test 的内容

## 步骤 8：生成 regression profile
必须生成：
- `artifacts/regression-profile.json`

至少包含：
- `fast_checks`
- `replay_checks`
- `real_test_required`
- `non_replay_acceptance`

若涉及 UI / 交互，必须明确：
- `mcp_required=true|false`
- 入口命令
- 最小真实交互路径

## 步骤 9：写入 replay 产物
必须写入当前 `card_dir`：
- `replay-plan-vN.md`
- `replay-sources-vN.md`
- `replay-report-vN.md`
- `artifacts/regression-profile.json`
- `artifacts/replay/`

`artifacts/replay/` 下允许按类型分目录：
- `db/`
- `runs/`
- `api/`
- `ui/`

## 步骤 10：输出完整 replay 构建报告
必须输出：
- 工作目录
- 虚拟环境
- 当前 phase
- 已读文件
- 真实数据来源登记表
- replay 覆盖范围 / 不覆盖项
- regression profile 摘要
- 产物写入路径
- 是否具备进入 `replay_locked` 的条件
