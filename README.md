# Python 单仓库模板

## 项目定位

这是一个 **docs-first、card-first、Python-only** 的单仓库模板。

它的目标不是提供某个固定业务，而是提供一套可复用的工程骨架，让后续项目在以下方面保持高一致性：
- 文档先行
- 多文档职责清晰
- 计划先锁定后执行
- 主 / 子 agent 分工明确
- phase 负责流程控制，card 目录负责业务产物沉淀
- 真实命令测试优先
- Schema / 日志 / 校验闭环

## 核心原则

1. **文档优先**：README / ENVIRONMENT / docs/* / AGENTS.md 为一等资产
2. **Card 优先**：Feature / Debug 都必须沉淀到 `docs/cards/YYYY-MM-DD-[topic]/` 下的版本化产物
3. **锁定后执行**：只有 `PLAN_LOCKED=true` 的最新 `card-vN.md` 才能进入 execute / test
4. **主 / 子 agent 分工**：主 agent 负责 phase 流转、审查和决策；子 agent 负责正式产物
5. **原生委派可见**：scan / draft / replay_build 由主 agent 显式委派给子 agent，不再隐藏在插件内部
6. **真实命令测试**：禁止用 pytest 代替主验证路径
7. **Compact 可恢复**：compact 后优先依赖 phase 指针与 card 目录产物恢复主线，而不是依赖长对话记忆
8. **Replay 真实来源**：execute 允许基于真实来源 replay 做高频回归；test 必须使用非 replay 真实数据做正式验收

## Bootstrap

首次进入仓库后，先补齐本地依赖，再运行基线检查：

```powershell
python -m pip install -r requirements.txt
if (Get-Command bun -ErrorAction SilentlyContinue) { 'bun ready' } else { 'missing bun' }
Push-Location .opencode
bun install
Pop-Location
```

说明：
- `requirements.txt` 负责 Python 侧依赖（如 `jsonschema`）
- `.opencode/package.json` 负责本地 OpenCode 插件依赖
- 手动运行插件导入检查前，必须先满足 `bun` 可用且 `.opencode` 依赖已安装
- 若仓库内存在 `.venv\Scripts\python.exe`，真实命令验证优先使用该解释器，避免 PATH 上其他 Python 环境缺少依赖

## 仓库结构

```text
.
├── AGENTS.md
├── .opencode/
│   ├── agents/
│   ├── plugins/
│   ├── runtime/
│   ├── skills/
│   └── package.json
├── README.md
├── ENVIRONMENT.md
├── opencode.json
├── config/
├── docs/
│   ├── cards/
│   └── *.md
├── openapi/
├── paper-assets/
├── runs/
├── schemas/
├── logs.py
├── validators.py
└── requirements.txt
```

## 多文档职责

| 文档 | 职责 |
|------|------|
| README.md | 项目目标、范围边界、结构、主流程、真实命令入口 |
| AGENTS.md | 项目级 agent / phase / plugin 约束与恢复规则 |
| ENVIRONMENT.md | 环境拓扑、变量、配置来源、前置检查、排障入口 |
| docs/index.md | 文档索引与阅读顺序 |
| docs/workflows.md | init / feature-plan / debug_plan / execute / test 工作流 |
| docs/contracts.md | phase / card / docs / Schema / OpenAPI / 代码之间的契约关系 |
| docs/module-dependencies.md | 模块与依赖关系说明 |
| docs/domain-models.md | 领域对象与数据模型约定 |
| docs/openapi.md / docs/api-spec.md | OpenAPI 合同与接口说明 |
| docs/json-schema.md | Schema 约束与命名规则 |
| docs/error-semantics.md | 错误语义与失败约定 |
| docs/logging.md | 日志策略与关键字段 |
| docs/validation.md | 输入 / 输出 / 文件级校验策略 |
| docs/troubleshooting.md | 常见故障与定位手册 |
| docs/cards/README.md | card 目录结构、产物类型与锁定规则 |

## Card 规则

计划卡统一放在：
- `docs/cards/YYYY-MM-DD-[topic]/`

目录下至少允许出现：
- `card-vN.md`
- `architecture-scan-vN.md`
- `architecture-review-vN.md`
- `ask-notes-vN.md`
- `replay-plan-vN.md`
- `replay-sources-vN.md`
- `replay-report-vN.md`
- `execute-report-vN.md`
- `test-report-vN.md`
- `artifacts/*.json`

规则：
- 同主题规划必须升级版本号
- card 目录是唯一业务产物归档中心
- execute / test 开始前必须检查最新 `card-vN.md` 存在且 `PLAN_LOCKED=true`
- feature / debug 计划锁定前必须写出 `artifacts/validation-targets.json`
- replay 相关产物必须和当前 card 目录绑定，不允许散落在 phase 或临时目录
- `phase` 只保存轻量恢复指针，不保存业务正文

## Agent 分工

| Agent | 职责 |
|-------|------|
| python | 接收用户意图、维护 phase、原生委派子 agent、审查结果、决定下一步 |
| python-ask | 只读回答事实问题；仅在显式允许时提供仓库外补充分析 |
| python-init | 初始化文档、cards 与真实命令基线 |
| python-feature-plan | 分别承接 feature 的 scan / draft 两次原生委派，并延续同一 card 工作流 |
| python-replay-build | 基于真实来源构建 replay 环境、数据来源卡与 regression profile |
| python-debug-plan | 先复现再输出 debug 计划并写入 card |
| python-execute | 基于 locked card + replay 资产小步修改、小步回归，并回写 execute-report |
| python-test | 按锁定 card 做非 replay 真实验证，并回写 test-report |

## Feature 默认路径

```text
feature_intake
  -> feature_arch_scan
  -> feature_arch_review
  -> feature_plan_draft
  -> plan_locked
  -> replay_build
  -> replay_locked
  -> executing
  -> testing
  -> mcp_review
  -> done
```

约束：
- `feature_arch_scan` 是 feature 阶段唯一允许全仓扫描的阶段
- `feature_arch_scan` / `feature_plan_draft` 由主 agent 显式原生委派给 `python-feature-plan`
- `feature_plan_draft` 禁止 repo-wide rescan，连续性依赖当前 card 目录产物
- `feature_plan_draft` 锁定前必须写出 `artifacts/validation-targets.json`
- `plan_locked` 后必须先做 replay build，再进入 execute
- `replay_build` 由主 agent 显式原生委派给 `python-replay-build`
- execute 每完成一组强相关改动，必须立即做最小相关真实回归
- 若涉及 UI / 交互 / CLI 可见行为，必须立刻做对应真实入口验证；MCP 只是其中一种手段
- test 不能把 replay 结果当最终结论
- ask 默认不走，只有用户明确要求、scan 后仍无法定夺、或需要仓库外最佳实践时才允许

## OpenCode 项目级配置

- 项目根 `opencode.json` 只保留**可移植**配置，不绑定任何机器私有 provider
- 默认 agent 固定为 `python`
- 项目内 `.opencode/agents/` 提供 `python` 主 agent 与 `python-*` 子 agent
- 项目内 `.opencode/skills/` 是唯一权威 workflow skill 目录
- 项目内 `.opencode/plugins/` 提供 `phase-guard.ts` 与 `compaction.ts`
- `phase-guard.ts` 只负责 phase guard 与 phase_update，不再负责子会话编排
- Provider 由使用者机器的全局 OpenCode 配置提供
- MCP 属于可选增强，不作为项目可运行的前置条件
- 外部动态裁剪插件当前配置为 `@tarquinen/opencode-dcp@latest`

## 真实命令测试入口基线

| 场景 | 命令 | 期望结果 |
|------|------|----------|
| 最小可运行 | `.venv\Scripts\python.exe -m py_compile logs.py validators.py` | 基础设施文件可通过语法检查 |
| 关键流程（Schema 列举） | `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | 输出非空 schema 列表，包含 `error`、`health_response`、`meta` |
| 异常输入（缺失 Schema） | `.venv\Scripts\python.exe -c "import validators; validators.load_schema('missing_schema')"` | 抛出 `FileNotFoundError`，错误信息包含 `Schema 不存在` |
| 配置结构检查 | `.venv\Scripts\python.exe -c "import json, pathlib; json.loads(pathlib.Path('opencode.json').read_text(encoding='utf-8')); print('ok')"` | 输出 `ok` |
| phase 运行态检查 | `.venv\Scripts\python.exe -c "import json, pathlib; print(json.loads(pathlib.Path('.opencode/runtime/current-phase.json').read_text(encoding='utf-8'))['phase'])"` | 输出合法 phase 值（初始化前默认 `idle`） |
| 插件语法检查 | `Push-Location .opencode; bun -e "await import('./plugins/phase-guard.ts'); await import('./plugins/compaction.ts'); console.log('ok')"; Pop-Location` | 输出 `ok`（前提：已安装 bun 且已执行 `bun install`） |

## 工作流入口

- 初始化：`python-init`
- 新功能：`python -> python-feature-plan(scan) -> feature_arch_review -> python-feature-plan(draft) -> python-replay-build -> python-execute -> python-test`
- 排障：`python-debug-plan -> python-execute -> python-test`
- 查询：`python-ask`
