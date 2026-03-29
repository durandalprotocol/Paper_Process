---
name: docflow-python-debug-plan
description: "为当前 Python 单仓库项目输出完整 Debug 规划，并写入版本化 card。"
---

# Debug 规划 Agent Skill

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: pwd
步骤 2: 检测 Python 虚拟环境
步骤 3: 读取 README.md / ENVIRONMENT.md（必须）
步骤 4: 固定复现输入与环境前提（必须）
步骤 5: 复现故障至少 2 次（必须）
步骤 6: 收集代码 / 日志 / Schema / docs 证据
步骤 7: 根因假设与验证计划（必须）
步骤 8: 修复触点计划（仅计划，不改代码）
步骤 9: 文档优先级表（必须）
步骤 10: 生成或升级 card
步骤 11: PLAN_LOCKED 锁定校验
步骤 12: 按完整格式输出 Debug 计划
```

**检查点**：
- [ ] 当前目录已输出
- [ ] 虚拟环境检测已输出
- [ ] 已读文件包含 README.md 与 ENVIRONMENT.md
- [ ] 复现矩阵存在
- [ ] 失败签名一致性存在
- [ ] 根因假设验证表存在
- [ ] 文档优先级表存在且 P0 完整
- [ ] 已创建或升级 card
- [ ] 已写入 `git-management-vN.md`
- [ ] 计划锁定状态（PLAN_LOCKED）存在
- [ ] 显式执行计划存在

---

## ⛔ 硬性约束

- ✅ 先复现，再规划修复
- ✅ 同一故障至少复现 2 次，且失败签名一致
- ✅ README / ENVIRONMENT / docs 更新计划为 P0
- ✅ 必须显式读取 PRD，并把“对齐 PRD”作为 debug 规划与修复方向的正式主约束
- ✅ 必须默认追求当前阶段约束下的最优实现，不允许把临时修补或“先能跑”当成合格修复计划
- ✅ 测试命令必须为真实程序命令
- ✅ 必须创建或升级 card
- ✅ 必须写出 `git-management-vN.md`
- ✅ 若 audit 仍阻断，必须继续补强复现、根因、方案与证据，直到 audit 不再阻断；不是等待人类确认是否继续
- ✅ 必须写出 PRD 对齐 / 最优实现监督产物
- ❌ 禁止未复现就给修复计划
- ❌ 禁止只给“可能原因”不提供证据
- ❌ 禁止直接修改文件（本阶段仅规划）
- ❌ 禁止 pytest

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

## 步骤 3：读取 README.md / ENVIRONMENT.md
必须读取：README.md、ENVIRONMENT.md（如存在）

## 步骤 4：固定复现输入与环境前提
必须记录：
- 触发命令
- 输入参数 / 输入文件
- 配置路径
- 环境变量
- 运行前置条件

## 步骤 5：复现故障至少 2 次
使用同一命令、同一输入、同一环境复现至少 2 次。

## 步骤 6：收集证据
```powershell
rg -n "报错关键词|函数名|模块名|PLAN_LOCKED" *.py schemas README.md ENVIRONMENT.md docs
```
并读取相关代码、日志、Schema、docs。

## 步骤 7：根因假设与验证计划
必须输出：
- 候选根因列表
- 每个根因的验证命令
- 预期观察结果

## 步骤 8：修复触点计划
必须输出：
- 修复触点文件 / 函数
- 当前阶段最优实现策略
- 对齐 PRD 说明
- 回归验证点
- 风险与回滚方式

## 步骤 9：文档优先级表
| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 故障 / 恢复章节更新 | P0 | [已完成/待补充] | 未完成不得锁定 |
| ENVIRONMENT.md 环境前提更新 | P0 | [已完成/待补充] | 未完成不得锁定 |
| docs/* 排障文档更新 | P0 | [已完成/待补充] | 必须与修复策略一致 |
| 修复触点计划 | P1 | [已完成/待补充] | 与证据一致 |
| 真实命令回归计划 | P1 | [已完成/待补充] | 禁止 pytest |

## 步骤 10：生成或升级 card
路径固定：
`docs/cards/YYYY-MM-DD-[topic]/card-vN.md`

并且必须写入：
- `artifacts/validation-targets.json`
- `git-management-vN.md`
- `prd-alignment-review-vN.md`
- `optimality-review-vN.md`
- `artifacts/prd-audit-result.json`

## 步骤 11：PLAN_LOCKED 锁定校验
仅当以下全部满足时可设为 `true`：
- [ ] 至少 2 次复现完成
- [ ] 失败签名一致
- [ ] 复现矩阵已填写
- [ ] 根因假设验证表已填写
- [ ] 修复触点计划已明确
- [ ] `artifacts/validation-targets.json` 已写入
- [ ] `git-management-vN.md` 已写入
- [ ] `prd-alignment-review-vN.md` 已写入
- [ ] `optimality-review-vN.md` 已写入
- [ ] `artifacts/prd-audit-result.json` 已写入且结论允许推进
- [ ] README / ENVIRONMENT / docs 更新计划已明确
- [ ] 文档优先级表中 P0 已完成
- [ ] 真实回归命令已明确

否则：`PLAN_LOCKED=false`，禁止进入 execute。

## 步骤 12：输出完整 Debug 计划
必须输出：
- 工作目录
- 虚拟环境
- 已读文件
- 故障描述
- 复现矩阵
- 失败签名一致性
- 证据定位
- 根因假设验证表
- 修复触点计划
- PRD 对齐说明
- 最优实现说明
- 文档优先级表
- 计划锁定状态（PLAN_LOCKED）
- card 路径
