---
name: docflow-python-ask
description: "只读回答当前 Python 单仓库项目的问题，必须按强制步骤完成。"
---

# 查询 Agent Skill

## 用途

回答用户关于当前 Python 单仓库项目的问题：
- 功能是否已实现
- 项目运行逻辑
- 代码结构说明
- 数据流与文档职责解释
- card / README / ENVIRONMENT / docs 的关系

---

## ⛔ 硬性约束

**只允许**：
- ✅ 读取 README.md / ENVIRONMENT.md / docs / card / 代码 / Schema / 日志
- ✅ 运行只读命令：`pwd`、`Get-Location`、`rg`、`Get-ChildItem`、`cat` / `Get-Content`
- ✅ 输出结构化回答

**禁止**：
- ❌ 修改任何文件
- ❌ 运行会改变状态的命令
- ❌ 把猜测当作事实

---

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```
步骤 1: pwd
步骤 2: 理解用户问题
步骤 3: 读取 README.md / ENVIRONMENT.md
步骤 4: 读取相关 docs / cards / Schema / 代码
步骤 5: 必要时用 rg 做证据定位
步骤 6: 输出结构化回答
```

**检查点**：
- [ ] 输出中包含当前目录
- [ ] 输出中包含问题类型判断
- [ ] 已读文件中包含 README.md
- [ ] 如存在 ENVIRONMENT.md，已读文件中包含 ENVIRONMENT.md
- [ ] 已给出相关代码或文档定位

---

## 步骤 1：获取工作目录

```powershell
Get-Location
rg --files -g "*.py"
rg --files docs 2>$null
rg --files schemas 2>$null
```

---

## 步骤 2：理解用户问题

| 用户问题 | 类型 | 重点读取 |
|----------|------|----------|
| “xxx 实现了吗” | 功能查询 | README + 代码 |
| “xxx 怎么运行” | 逻辑查询 | README + 入口代码 + docs/workflows.md |
| “xxx 数据从哪来” | 数据流查询 | docs/contracts.md + Schema + 代码 |
| “card 怎么用” | 工作流查询 | docs/workflows.md + docs/cards |
| “为什么会这样” | 原因查询 | 代码 + 文档 + 日志 |

---

## 步骤 3：读取 README.md / ENVIRONMENT.md

必须读取：
- `README.md`
- `ENVIRONMENT.md`（如存在）

提取：
- 项目目标
- 项目结构
- 工作流入口
- 环境前提
- 真实命令入口

---

## 步骤 4：读取相关 docs / cards / Schema / 代码

按问题类型读取：
- 工作流问题 → `docs/workflows.md`
- 文档职责问题 → `docs/index.md` + 对应 docs 文件
- 配置问题 → `ENVIRONMENT.md` + `config/*`
- 接口 / 数据结构问题 → `openapi/openapi.yaml` + `schemas/*`
- 实现问题 → 相关 `*.py`
- 计划上下文问题 → `docs/cards/.../card-vN.md`

---

## 步骤 5：证据定位

```powershell
rg -n "关键词|函数名|类名|PLAN_LOCKED|card-v" README.md ENVIRONMENT.md docs schemas *.py
```

---

## 步骤 6：输出结构化回答

必须使用以下格式：

```md
## 问题理解
- 用户问题：[复述]
- 问题类型：[功能查询/逻辑查询/数据流查询/工作流查询/原因查询]

## 查找过程
- 当前目录：[实际路径]
- 已读文件：
  - [x] README.md
  - [x] ENVIRONMENT.md（如存在）
  - [x] [相关 docs / card / code / schema]
- 证据定位：
  - `rg -n "..." ...` → [结果]

## 回答
### 直接结论
[直接回答]

### 详细说明
[结合文档与代码说明]

### 相关位置
| 文件 | 行或关键词 | 说明 |
|------|------------|------|
| [文件] | [定位] | [说明] |

### 相关文档
- [文档1]
- [文档2]
```
