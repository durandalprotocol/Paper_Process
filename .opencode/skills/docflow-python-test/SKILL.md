---
name: docflow-python-test
description: "按已锁定 card 对 Python 单仓库项目做真实命令验证，并回写 test-report。"
---

# 测试 Agent Skill

## ⛔⛔⛔ Card 校验规则（不可跳过）⛔⛔⛔

测试前必须检查：
1. card 是否存在
2. card 是否为最新版本
3. card 是否包含 `PLAN_LOCKED=true`
4. 当前 card 目录是否存在 `artifacts/validation-targets.json`
5. 当前 card 目录是否存在 `artifacts/prd-audit-result.json`

任一不满足：立即停止并输出失败报告。

---

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: 确认收到的执行报告、phase、card 与 git 管理卡
步骤 2: 确认虚拟环境
步骤 3: 读取 PRD / validation-targets / git-management / PRD 审核产物并识别真实数据来源
步骤 4: 生成真实程序测试命令（必须来自项目入口）
步骤 5: 执行真实程序命令测试（禁止 pytest）
步骤 6: Schema 校验测试（静态）
步骤 7: 日志验证
步骤 8: 显式执行“对齐 PRD + 当前阶段最优实现”自我审查
步骤 9: 文档回写（README / AGENTS / ENVIRONMENT / docs）
步骤 10: 回写 test-report 到当前 card 目录
步骤 11: 输出完整测试报告
```

**检查点**：
- [ ] 已输出 card 校验通过
- [ ] 已读取 `.opencode/runtime/current-phase.json`
- [ ] 执行报告确认章节存在
- [ ] git 管理卡确认章节存在
- [ ] PRD 确认章节存在
- [ ] PRD 审核产物确认章节存在
- [ ] replay 边界确认章节存在
- [ ] 真实测试命令表存在
- [ ] 真实命令测试结果表存在
- [ ] Schema 校验结果表存在
- [ ] 日志验证结果表存在
- [ ] 对齐 PRD 与最优实现自我审查章节存在
- [ ] 文档回写表存在
- [ ] test-report 回写章节存在
- [ ] 测试总结存在

---

## ⛔ 硬性约束

- ✅ 测试命令必须来自 README / AGENTS / ENVIRONMENT / card / 执行报告中的真实入口
- ✅ 必须优先读取 `.opencode/runtime/current-phase.json`
- ✅ 必须显式读取 PRD，并把“对齐 PRD”作为测试结论的正式主约束
- ✅ 必须把测试结果回写到当前 card 目录
- ✅ 必须明确 replay 结果只用于 execute 高频反馈，不得作为最终测试结论
- ✅ 正式测试必须使用非 replay 真实数据
- ✅ 必须显式判断当前结果是否达到了当前阶段应有的最优实现
- ✅ 必须先完成模型自我审查，再决定 `pass / conditional_pass / fail / needs_human_review`
- ✅ 必须复核最新 `artifacts/prd-audit-result.json`
- ✅ 必须直接读取关键原始产物本体，不能只看 execute-report / test-report / gate
- ✅ 若 audit 仍阻断，必须继续补做真实验证、继续修正判断并再次 audit，直到 audit 不再阻断；不是等待人类确认是否继续
- ✅ 允许即时修复简单业务 BUG 后重测
- ❌ 禁止 pytest
- ❌ 禁止用 tests 目录代替真实命令
- ❌ 禁止修改真实数据文件
- ❌ 禁止修改 `logs.py` / `validators.py`

---

## 🔧 即时修复规则

允许即时修复：
- 语法 / 拼写错误
- 导入错误
- 简单类型错误
- 配置格式问题
- 调用参数适配问题

必须回到 feature/debug：
- 基础设施问题
- 复杂逻辑错误
- 需要修改 Schema 定义本身
- 一处改动引发多处连锁错误

---

## 步骤 1：确认收到的执行报告、phase、card 与 git 管理卡
必须复述：
- 当前 phase
- PRD 路径与版本/来源
- 修改文件
- 修改函数
- 日志接入
- Schema 校验接入
- card 路径与版本
- git-management 路径与版本
- execute 阶段的提交分组与关键回退点

## 步骤 2：确认虚拟环境
```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
python --version
```

## 步骤 3：识别真实数据来源
识别：
- PRD
- 当前 card 目录中的 `artifacts/validation-targets.json`
- 当前 card 目录中的 `git-management-vN.md`
- 当前 card 目录中的 `artifacts/prd-audit-result.json`
- 最新 `prd-alignment-review-vN.md`
- 最新 `optimality-review-vN.md`
- `config/*`
- `data/*`（如有）
- `runs/*`（如有）
- `logs/*`（如有）
- 当前 card 目录中的 `execute-report-vN.md`

并明确排除：
- execute 阶段的 replay 资产
- 仅供高频反馈的 replay checks 结果

## 步骤 4 前补充：确认 replay 边界
必须确认：
- replay 结果不作为最终测试结论
- 当前正式测试使用的是非 replay 真实数据
- 若 execute 阶段有 replay 失败/通过记录，测试阶段只可参考，不可直接继承结论

## 步骤 4：生成真实测试命令表
| 场景 | 命令 | 输入来源 | 期望结果 |
|------|------|----------|----------|
| 最小可运行 | [真实入口命令] | [README/AGENTS/ENVIRONMENT/card] | 程序成功启动 |
| 主流程验证 | [真实入口命令 + 参数] | [README/AGENTS/ENVIRONMENT/card] | 关键流程完成 |
| 异常输入 | [真实入口命令 + 异常参数] | [README/AGENTS/ENVIRONMENT/card] | 输出可定位错误 |

## 步骤 5：执行真实程序命令测试
逐条执行并记录退出码、关键输出、产物路径。

## 步骤 6：Schema 校验测试
验证：
- Schema 定义文件有效性
- 运行输出 / 历史数据是否符合 Schema（如可用）

## 步骤 7：日志验证
验证：
- 日志目录是否产生
- 关键日志字段是否完整
- 错误场景是否可定位

## 步骤 8：显式执行“对齐 PRD + 当前阶段最优实现”自我审查
必须明确输出：
- 当前结果如何对齐 PRD
- 当前结果是否满足 contract / validation-targets
- 当前结果是否达到了当前阶段应有的最优实现
- 是否存在“命令通过但结果未达标”的情况
- 最终建议状态：`pass` / `conditional_pass` / `fail` / `needs_human_review`

## 步骤 9：文档回写
至少检查并回写：
- README 里的测试入口与结果基线
- AGENTS 里的 phase / 恢复规则
- ENVIRONMENT 里的环境前提与故障定位
- docs/troubleshooting.md 或 docs/workflows.md 中的验证结论

## 步骤 10：回写 test-report
必须写入当前 `card_dir`：
- `test-report-vN.md`

至少包含：
- card 校验通过
- 当前 phase
- 真实测试命令表
- 真实命令测试结果
- Schema 校验结果
- 日志验证结果
- 对齐 PRD 与最优实现自我审查
- 文档回写表
- 测试结论

## 步骤 11：输出完整测试报告
必须输出：
- card 校验通过
- phase 确认
- 执行报告确认
- git 管理卡确认
- PRD 确认
- PRD 审核产物确认
- replay 边界确认
- 数据来源策略
- 真实测试命令表
- 真实命令测试结果
- Schema 校验结果
- 日志验证结果
- 对齐 PRD 与最优实现自我审查
- 文档回写表
- test-report 回写
- 测试总结
