# Test Report v1 — Paper Claim Graph

## 0. 测试元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| 当前 phase | `testing` |
| card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` |
| selected_option | `Artifact-First Batch Pipeline` |
| PLAN_LOCKED | `true` |
| replay_locked | `true` |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` |
| replay 参考 | `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` |
| execute 参考 | `docs/cards/2026-03-27-paper-claim-graph/execute-report-v1.md` |

## 1. Card 校验

- [x] `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` 存在
- [x] 当前目录最新 card 为 `card-v2.md`
- [x] `PLAN_LOCKED=true`
- [x] `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` 存在
- [x] 已先读取 `.opencode/runtime/current-phase.json`

结论：card 校验通过，允许进入 formal testing。

## 2. phase / 执行报告确认

### 2.1 当前 phase

- `workflow=feature_change`
- `phase=testing`
- `card_dir=docs/cards/2026-03-27-paper-claim-graph`
- `card_path=docs/cards/2026-03-27-paper-claim-graph/card-v2.md`

### 2.2 execute-report 确认

- 修改文件类型：README / ENVIRONMENT / docs / `schemas/*.schema.json` / `paper_claim_graph/*`
- 关键函数与模块：`paper_claim_graph/cli.py`、`config.py`、`run_manifest.py`、`phase0~3/*`、provider router
- 日志接入：`logs.py` 约定 `flow.log` / `data.log` / `index.json`
- Schema 校验接入：`validators.py` + `schemas/*.schema.json`
- execute 已声明 run-scoped outputs 与日志路径

## 3. 虚拟环境确认

已执行：

```powershell
Get-Location
if (Test-Path .venv\Scripts\python.exe) { Get-Item .venv\Scripts\python.exe } else { '未找到虚拟环境 Python' }
python --version
```

结果：工作目录正确；`.venv\Scripts\python.exe` 存在；`python --version` 输出 `Python 3.11.14`。

## 4. 数据来源策略

### 4.1 本次 formal test 使用的非 replay 真实数据

| 类别 | 实际来源 | 用途 |
|------|----------|------|
| 当前控制面 | `.opencode/runtime/current-phase.json` | phase / card / gate 校验 |
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` | 测试目标与边界 |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` | 真实测试命令与验收点 |
| execute 产物说明 | `docs/cards/2026-03-27-paper-claim-graph/execute-report-v1.md` | 修改文件 / 函数 / 日志 / Schema 接入确认 |
| 真实输入 | `paper-assets/*` | 非 replay 论文输入 |
| 本次测试新生成 runs | `runs/57b8251d-377a-4969-ae1d-f82bc59b14a5`、`runs/c8e26aae-56eb-402a-8abf-a593278eec55`、`runs/31029ab9-ef72-4f6d-a1a3-72fe72f82cc9` | formal test 运行输出 |

### 4.2 明确排除项

- `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/*`
- replay build 阶段的 `paper-assets inventory`、`representative subset`、`pending-run-snapshots`
- replay 结果本身的 pass/fail 结论

## 5. replay 边界确认

1. replay 结果仅作为 execute 高频反馈参考。
2. 本报告的 CLI 结论只基于本次重新执行的**非 replay 真实命令**与新生成 runs。
3. `replay-report-v1.md` 中的来源登记与覆盖边界只做背景参考，不直接继承为 formal test 结论。

## 6. 真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|------|------|----------|----------|
| 结构快检 | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | README / ENVIRONMENT / validation-targets | 编译通过 |
| Schema 列举 | `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | README / ENVIRONMENT / validation-targets | 输出非空 schema 列表 |
| 最小可运行 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | README / ENVIRONMENT / card | 成功生成单篇 phase0 run |
| 分阶段主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 57b8251d-377a-4969-ae1d-f82bc59b14a5` | README / api-spec | Phase1 成功 |
| 分阶段主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id 57b8251d-377a-4969-ae1d-f82bc59b14a5` | README / api-spec | Phase2 成功 |
| 分阶段主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id 57b8251d-377a-4969-ae1d-f82bc59b14a5` | README / api-spec | Phase3 成功 |
| 代表集主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3` | README / ENVIRONMENT / validation-targets | 3 篇端到端成功 |
| MVP 主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10` | README / ENVIRONMENT / validation-targets | 10 篇端到端成功 |
| 异常输入 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id does-not-exist` | docs/api-spec.md 错误语义 | 非零退出并可定位缺失 run |

## 7. 真实命令测试结果

| 命令 | 退出码 | 结果摘要 | 关键产物 / 备注 |
|------|--------|----------|-----------------|
| compileall + schema list | `0` | 通过；输出 18 个 schema 名称 | 结构入口存在 |
| `phase0 --paper-limit 1` | `0` | 通过；生成单篇 run | `run_id=57b8251d-377a-4969-ae1d-f82bc59b14a5` |
| `phase1 --run-id 57b8251d-377a-4969-ae1d-f82bc59b14a5` | `0` | 通过；单篇 `claim_count=6`，`degraded=True` | 生成 `phase1/*.json` |
| `phase2 --run-id 57b8251d-377a-4969-ae1d-f82bc59b14a5` | `0` | 通过；`node_count=25`，`edge_count=45` | 生成 `graph/phase2/*.json` |
| `phase3 --run-id 57b8251d-377a-4969-ae1d-f82bc59b14a5` | `0` | 通过；`cluster_count=1`，`controversy_count=1` | 生成 `reports/phase3/*.json` |
| `run-all --paper-limit 3` | `0` | 通过；3 篇端到端完成 | `run_id=c8e26aae-56eb-402a-8abf-a593278eec55` |
| `run-all --paper-limit 10` | `0` | 通过；10 篇 MVP 端到端完成 | `run_id=31029ab9-ef72-4f6d-a1a3-72fe72f82cc9` |
| `phase1 --run-id does-not-exist` | `1` | 按预期失败；报 `FileNotFoundError: runs\\does-not-exist\\manifest.json` | 错误可定位，但仍为原始 traceback |

## 8. Schema 校验结果

| 校验对象 | 实际命令 / 方法 | 结果 |
|----------|------------------|------|
| schema 定义可加载 | `validators.list_schemas()` | 通过；列出 18 个 schema |
| 单篇分阶段 run | `.venv\Scripts\python.exe -c ...` 调用 `validators.validate_file(..., strict=True)` | 通过；`VALIDATED=15` |
| 10 篇 MVP run | `.venv\Scripts\python.exe -c ...` 调用 `validators.validate_file(..., strict=True)` | 通过；`VALIDATED=78` |
| full run 状态 | 读取 `runs/31029ab9-ef72-4f6d-a1a3-72fe72f82cc9/manifest.json` | `PAPER_COUNT=10`、`PHASE2_STATUS=completed`、`PHASE3_STATUS=completed` |

结论：本次 formal test 生成的 schema 定义与运行输出文件在已检查范围内有效。

## 9. 日志验证结果

| 检查项 | 结果 | 说明 |
|--------|------|------|
| `runs/<run_id>` 目录完整性 | 通过 | `manifest.json`、`paper-manifest.json`、`papers/`、`graph/`、`reports/`、`logs/` 均存在 |
| `logs/flow.log` 存在且非空 | 通过 | 有 `run_id`、`phase`、`paper_id`、`degraded` 摘要 |
| `logs/data.log` 存在且非空 | 通过 | 有 per-paper 与 phase 摘要，但缺少 `run_id` |
| `logs/index.json` 存在 | 通过 | 文件存在，但内容为 `[]` |
| `provider_tier` 字段是否在日志中出现 | **未通过** | flow/data log 未出现 `provider_tier` |
| `artifact_path` 字段是否明确出现 | **部分通过** | flow/data log 有 `artifacts=[...]` 摘要，但不是文档声明的 `artifact_path` 字段 |
| 错误场景可定位 | 通过 | `phase1 --run-id does-not-exist` 返回非零并指向缺失 `runs/.../manifest.json` |

结论：日志目录与文件产出完整，但**日志字段契约未完全满足 `docs/logging.md`**；该问题不属于本阶段允许的语法/导入/参数级即时修复。

## 10. 文档回写表

| 文件 | 检查结果 | 是否修改 | 说明 |
|------|----------|----------|------|
| `README.md` | 入口命令与实际一致 | 否 | `phase0`、`phase1~3`、`run-all` 均可执行 |
| `AGENTS.md` | phase / replay / test 边界与实际一致 | 否 | 继续保持“test 不得把 replay 当最终结论” |
| `ENVIRONMENT.md` | 真实命令入口与实际一致 | 否 | `paper-assets` / `runs` 边界成立 |
| `docs/validation.md` | formal test / non-replay 边界与实际一致 | 否 | 本次已使用非 replay 真实数据 |
| `docs/api-spec.md` | CLI 输入输出与错误语义基本一致 | 否 | 异常输入为非零退出，但仍是原始 traceback |
| `docs/logging.md` | **与实际不完全一致** | 否 | 文档要求 `run_id` / `provider_tier` / `artifact_path` 最小字段；实际日志未完全满足 |
| `docs/workflows.md` | testing 阶段要求与实际一致 | 否 | 本次已回写 `test-report-v1.md` |

## 11. test-report 回写

- 已写入：`docs/cards/2026-03-27-paper-claim-graph/test-report-v1.md`

## 12. 测试结论

### 12.1 replay 结果与 formal test 结论区分

- replay 文档只作为测试前背景参考。
- 本结论基于本次新执行的非 replay 真实 runs：
  - `57b8251d-377a-4969-ae1d-f82bc59b14a5`
  - `c8e26aae-56eb-402a-8abf-a593278eec55`
  - `31029ab9-ef72-4f6d-a1a3-72fe72f82cc9`

### 12.2 formal test 结论

1. CLI 最小可运行、分阶段入口、3 篇代表集与 10 篇 MVP `run-all` 均能在非 replay 真实输入上跑通。
2. 运行输出目录与主要 artifacts 已生成，且在已检查范围内通过 Schema 校验。
3. 文档中的测试入口与实际 CLI 基本一致。
4. **阻塞项**：日志字段契约与 `docs/logging.md` 不完全一致，`provider_tier` 未进入日志，`data.log` 缺少 `run_id`，`artifact_path` 仅为摘要式 `artifacts=[...]`，不满足文档声明的最小字段标准。
5. **未覆盖项**：当前环境 `provider_summary.configured_groups=[]`，Phase0/Phase1 均为 degraded 路径；因此 live provider / OCR 连通性、真实质量、真实 secrets failure mode 仍未被本次 non-replay 环境覆盖。

### 12.3 总结

- 当前 testing 结论：**部分通过**。
- 是否可推进下一阶段：**否，建议回退 execute 修正日志契约后再重测**。

## 13. 检查清单

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 执行报告确认章节存在
- [x] replay 边界确认章节存在
- [x] 真实测试命令表存在
- [x] 真实命令测试结果表存在
- [x] Schema 校验结果表存在
- [x] 日志验证结果表存在
- [x] 文档回写表存在
- [x] test-report 回写章节存在
- [x] 测试总结存在
