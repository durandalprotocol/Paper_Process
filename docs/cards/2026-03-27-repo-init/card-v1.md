# Repo Init Card v1

## 基本信息

- 主题：`repo-init`
- 日期：`2026-03-27`
- 类型：仓库初始化基线更新
- PLAN_LOCKED=false

## 功能目标

- 在不修改业务逻辑代码的前提下，补齐 Python 单仓库模板的 docs-first / card-first 初始化基线。
- 以 README.md 与 ENVIRONMENT.md 为 P0 文档入口，明确仓库职责、环境边界与真实命令测试入口。
- 建立 `docs/cards/2026-03-27-repo-init/` 基线卡片与初始化报告，供后续 feature / debug 工作流衔接。

## 初始化范围确认

- 项目目标与范围：当前仓库是 Python 单仓库模板，不承载具体业务功能，本次仅做文档基线与真实命令测试基线更新。
- 环境拓扑与关键变量：本地 Windows PowerShell + Python + bun + OpenCode 项目级 `.opencode/` 目录；关键配置来源为 `requirements.txt`、`opencode.json`、`.opencode/package.json`、`.opencode/runtime/current-phase.json`。
- Card 主题命名：`docs/cards/2026-03-27-repo-init/`。
- 真实测试入口命令：围绕 `logs.py`、`validators.py`、`opencode.json`、`.opencode/runtime/current-phase.json` 与 `.opencode/plugins/*` 的真实命令验证。

## 触点文件 / 函数

- `README.md`
- `ENVIRONMENT.md`
- `docs/cards/2026-03-27-repo-init/card-v1.md`
- `docs/cards/2026-03-27-repo-init/init-report-v1.md`

## 行为变化

- 补充并统一 README / ENVIRONMENT 中的真实命令测试入口。
- 将 README 的文档职责表与当前 `docs/` 实际文件对齐。
- 在 card 目录中记录初始化范围、执行命令与验收基线。

## 日志接入点

- 不改动 `logs.py`；仅将其作为语法检查对象与模板级日志基础设施入口。

## Schema 影响

- 不修改 `schemas/*.json`。
- 关键流程验证会读取 `validators.list_schemas()` 以确认 Schema 目录可被真实入口识别。

## 环境影响

- 不写入 provider、密钥或机器私有配置。
- 文档中显式确认 `.venv/`、`.opencode/node_modules/`、`bun.lock`、`runs/`、`paper-assets/` 的基线角色。

## 执行命令

```powershell
Get-Location
Get-ChildItem -Force
Get-ChildItem README.md,ENVIRONMENT.md -ErrorAction SilentlyContinue
```

## 真实命令测试命令

```powershell
.venv\Scripts\python.exe -m py_compile logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -c "import validators; validators.load_schema('missing_schema')"
.venv\Scripts\python.exe -c "import json, pathlib; json.loads(pathlib.Path('opencode.json').read_text(encoding='utf-8')); print('ok')"
.venv\Scripts\python.exe -c "import json, pathlib; print(json.loads(pathlib.Path('.opencode/runtime/current-phase.json').read_text(encoding='utf-8'))['phase'])"
Push-Location .opencode; bun -e "await import('./plugins/phase-guard.ts'); await import('./plugins/compaction.ts'); console.log('ok')"; Pop-Location
```

## 验收标准

- README.md 覆盖项目目标、范围边界、仓库结构、多文档职责、card 工作流、主 / 子 agent 职责与真实命令测试入口。
- ENVIRONMENT.md 覆盖环境拓扑、变量清单、配置来源、前置检查命令、真实命令测试入口与排障入口。
- `docs/cards/2026-03-27-repo-init/card-v1.md` 与初始化报告创建完成。
- 真实命令验证至少覆盖最小可运行、关键流程、异常输入，且明确结果。

## Replay Build 输入与预期回归路径

- 本卡为初始化基线卡，不进入 replay build。
- 后续若进入 feature / debug 工作流，应以本卡确认的 README / ENVIRONMENT / card 规范作为基线。
