# Environment 基线

## 环境拓扑

当前模板默认假设：
- 本地 Windows PowerShell 开发环境
- Python 3.11+
- bun 可用（用于本地插件依赖安装与手动插件导入验证）
- OpenCode provider 由全局配置提供
- 项目级 `.opencode/agents` / `.opencode/plugins` / `.opencode/runtime` 生效
- 当前仓库已包含 `.venv/`、`.opencode/node_modules/` 与 `bun.lock`，可直接做本地基线验证
- 单仓库结构
- `config/` 存放静态配置
- `paper-assets/` / `runs/` 保留真实资料与运行痕迹目录
- `schemas/` 存放 JSON Schema
- `openapi/` 存放 OpenAPI 合同草案

## 变量与配置来源

| 项目 | 类型 | 位置 | 必填 | 说明 |
|------|------|------|------|------|
| Python 解释器 | 环境 | `.venv/Scripts/python.exe` | 否 | 统一执行入口；若模板初始化后尚未创建 `.venv`，需在实际项目中补齐 |
| Python 依赖 | 文件 | `requirements.txt` | 是 | 进入仓库后先执行 `python -m pip install -r requirements.txt` |
| bun | 环境 | `bun` | 是 | 用于安装 `.opencode/package.json` 依赖并执行插件导入检查 |
| OpenCode Provider | 全局配置 | `~/.config/opencode/opencode.json` | 是 | 只要求全局可用 provider；项目不内置 provider |
| OpenCode 项目配置 | 文件 | `opencode.json` | 是 | 项目级默认 agent、compaction 与内置 agent 开关 |
| OpenCode 项目 Agents | 目录 | `.opencode/agents/*` | 是 | 项目内主 / 子 agent 定义 |
| OpenCode 项目 Plugins | 目录 | `.opencode/plugins/*` | 是 | phase 门禁与 compact 恢复插件 |
| OpenCode 插件依赖 | 文件 | `.opencode/package.json` | 是 | 手动验证插件前需在 `.opencode/` 执行 `bun install` |
| OpenCode 插件安装结果 | 目录 | `.opencode/node_modules/*` | 是 | 手动导入插件前应确认依赖已安装 |
| OpenCode 运行态 | 文件 | `.opencode/runtime/current-phase.json` | 是 | 轻量 phase / 恢复指针 |
| OpenCode 项目 Skills | 目录 | `.opencode/skills/*` | 是 | 项目内 workflow skills |
| 配置文件 | 文件 | `config/*` | 视项目而定 | 业务配置来源 |
| 运行痕迹目录 | 目录 | `runs/*` | 否 | 运行记录与日志留存位置 |
| 资料目录 | 目录 | `paper-assets/*` | 否 | 外部资料与证据素材 |
| OpenAPI 合同 | 文件 | `openapi/openapi.yaml` | 是 | 外部接口说明基线 |
| Schema 合同 | 文件 | `schemas/*.json` | 是 | 数据结构约束基线 |

## Bootstrap

```powershell
python -m pip install -r requirements.txt
if (Get-Command bun -ErrorAction SilentlyContinue) { 'bun ready' } else { 'missing bun' }
Push-Location .opencode
bun install
Pop-Location
```

说明：
- Python 校验链路依赖 `requirements.txt`
- 本地 TS 插件导入校验依赖 `bun` 与 `.opencode/package.json`
- 若仓库内已有 `.venv\Scripts\python.exe`，真实命令验证优先使用该解释器

## 运行前检查命令

```powershell
Get-Location
python --version
python -m pip show jsonschema
if (Get-Command bun -ErrorAction SilentlyContinue) { 'bun ready' } else { 'missing bun' }
if (Test-Path .venv\Scripts\python.exe) { '.venv ready' } else { 'missing .venv' }
if (Test-Path opencode.json) { 'opencode.json ready' } else { 'missing opencode.json' }
if (Test-Path .opencode\agents) { 'project agents ready' } else { 'missing .opencode/agents' }
if (Test-Path .opencode\plugins) { 'project plugins ready' } else { 'missing .opencode/plugins' }
if (Test-Path .opencode\node_modules) { 'plugin deps ready' } else { 'missing .opencode/node_modules' }
if (Test-Path .opencode\runtime\current-phase.json) { 'phase runtime ready' } else { 'missing current-phase.json' }
Get-ChildItem config,docs,openapi,paper-assets,runs,schemas,.opencode -ErrorAction SilentlyContinue
```

## 真实命令测试入口

| 场景 | 命令 | 期望结果 |
|------|------|----------|
| 最小可运行 | `.venv\Scripts\python.exe -m py_compile logs.py validators.py` | 语法通过 |
| 关键流程（Schema 列举） | `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | 输出非空 schema 列表，包含 `error`、`health_response`、`meta` |
| 异常输入（缺失 Schema） | `.venv\Scripts\python.exe -c "import validators; validators.load_schema('missing_schema')"` | 抛出 `FileNotFoundError`，错误信息包含 `Schema 不存在` |
| phase 运行态有效性 | `.venv\Scripts\python.exe -c "import json, pathlib; print(json.loads(pathlib.Path('.opencode/runtime/current-phase.json').read_text(encoding='utf-8'))['phase'])"` | 输出合法 phase 值 |
| OpenCode 配置存在性 | `.venv\Scripts\python.exe -c "import json, pathlib; print('default_agent' in json.loads(pathlib.Path('opencode.json').read_text(encoding='utf-8')))"` | 输出 `True` |
| 插件可导入 | `Push-Location .opencode; bun -e "await import('./plugins/phase-guard.ts'); await import('./plugins/compaction.ts'); console.log('ok')"; Pop-Location` | 输出 `ok`（前提：已安装 bun 且已执行 `bun install`） |

## docs/cards 规则

- 路径固定：`docs/cards/YYYY-MM-DD-[topic]/`
- 同主题增量规划时必须升级版本号
- execute / test 只认最新 `card-vN.md`
- 最新 `card-vN.md` 必须包含 `PLAN_LOCKED=true` 才可执行
- 进入 execute / test 前必须存在 `artifacts/validation-targets.json`
- scan / review / ask / replay / execute / test 的业务产物必须落在所属 card 目录

## 排障入口

```powershell
rg -n "PLAN_LOCKED|replay_locked|feature_arch_scan|feature_plan_draft|replay_build|selected_option|validation-targets|debug_plan|executing|testing|replay_card_path|regression_profile_path" README.md ENVIRONMENT.md AGENTS.md docs .opencode
Get-Content .opencode\runtime\current-phase.json
Get-ChildItem docs/cards -Recurse -File -ErrorAction SilentlyContinue
```

## 运行约束

- 项目不写入 provider / apiKey / baseURL 等机器私有配置
- 进入项目时优先使用项目级 `python` 主 agent 与 `python-*` 子 agent
- feature workflow 必须通过 `.opencode/runtime/current-phase.json` 维护轻量状态
- scan / draft / replay_build 的 delegation 由主 agent 显式发起，不依赖插件内部会话编排
- replay 只允许来源于真实 db / runs / api / ui 证据，不允许无来源说明的伪造 mock
- 所有进入 execute / test 的计划都必须先产出 `artifacts/validation-targets.json`
- execute 允许使用 replay 做高频回归，但 test 必须使用非 replay 真实数据
- compact 后恢复时，优先重新读取当前 card 目录产物，而不是复述历史聊天
- 必须优先维护 README / ENVIRONMENT / docs / AGENTS.md
- 禁止把 pytest 当作主测试路径
- 禁止跳过 `PLAN_LOCKED=true` 进入 replay_build / execute / test
- 禁止在 `replay_locked!=true` 时进入 execute
