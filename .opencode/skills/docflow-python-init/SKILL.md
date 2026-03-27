---
name: docflow-python-init
description: "为当前 Python 单仓库项目建立 docs-first、card-first 初始化基线。"
---

# 初始化 Agent Skill

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: pwd + 检查目录状态
步骤 2: 检查 README.md / ENVIRONMENT.md / docs/cards
步骤 3: 确认初始化范围（缺信息先提问，不允许猜）
步骤 4: 初始化或更新 README.md（文档优先）
步骤 5: 初始化或更新 ENVIRONMENT.md（文档优先）
步骤 6: 填写文档优先级表（必须）
步骤 7: 初始化 docs/cards/YYYY-MM-DD-[topic]/card-v1.md
步骤 8: 初始化真实命令测试基线（禁止 pytest）
步骤 9: 输出完整初始化报告
```

**检查点**：
- [ ] 当前目录已输出
- [ ] 现状检查包含 README / ENVIRONMENT / docs/cards
- [ ] 初始化范围确认已填写
- [ ] 文档优先级表已填写
- [ ] Card 初始化章节存在
- [ ] 真实命令测试基线章节存在

---

## ⛔ 硬性约束

- ✅ 只允许做初始化相关改动
- ✅ README / ENVIRONMENT 为 P0
- ✅ 必须建立或确认 `docs/cards/YYYY-MM-DD-[topic]/card-v1.md`
- ✅ 真实测试入口必须是程序真实命令
- ❌ 禁止创建 `tests/`、`pytest.ini`、引入 pytest 作为主测试路径
- ❌ 禁止擅自修改业务逻辑代码
- ❌ 禁止擅自修改 `logs.py` / `validators.py`

---

## 步骤 1：获取工作目录

```powershell
Get-Location
Get-ChildItem -Force
```

## 步骤 2：检查现状

```powershell
Get-ChildItem README.md,ENVIRONMENT.md -ErrorAction SilentlyContinue
rg --files docs/cards 2>$null
```

## 步骤 3：确认初始化范围

必须确认：
- 项目目标与范围
- 环境拓扑与关键变量
- card 主题命名
- 真实测试入口命令

任一未明确：必须停止并提问。

## 步骤 4：初始化 README.md

README 必须覆盖：
- 项目目标
- 范围边界
- 项目结构
- 多文档职责
- card 工作流
- 主 / 子 agent 职责
- 真实命令测试入口

## 步骤 5：初始化 ENVIRONMENT.md

ENVIRONMENT 必须覆盖：
- 环境拓扑
- 变量清单
- 配置来源
- 前置检查命令
- 真实命令测试入口
- 排障入口

## 步骤 6：文档优先级表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新 | P0 | [待处理/完成] | 不完成不得继续 |
| ENVIRONMENT.md 更新 | P0 | [待处理/完成] | 不完成不得继续 |
| Card 初始化 | P1 | [待处理/完成] | 记录实现触点与命令 |
| 真实命令测试基线 | P1 | [待处理/完成] | 禁止 pytest |

## 步骤 7：初始化 Card 基线

创建：
`docs/cards/YYYY-MM-DD-[topic]/card-v1.md`

Card 必填：
- 功能目标
- 触点文件 / 函数
- 行为变化
- 日志接入点
- Schema 影响
- 环境影响
- 执行命令
- 真实命令测试命令
- 验收标准
- `PLAN_LOCKED=false`

## 步骤 8：初始化真实命令测试基线

必须在 README 或 ENVIRONMENT 中明确：

| 场景 | 命令 | 期望结果 |
|------|------|----------|
| 最小可运行 | `[真实入口命令]` | 程序成功启动或输出结果 |
| 关键流程 | `[真实入口命令 + 参数]` | 关键流程完成 |
| 异常输入 | `[真实入口命令 + 异常参数]` | 程序报错可定位 |

## 步骤 9：输出完整初始化报告

必须输出：
- 当前目录
- 现状检查
- 初始化范围确认
- README 初始化
- ENVIRONMENT 初始化
- 文档优先级表
- Card 初始化
- 真实命令测试基线
- 初始化检查清单
