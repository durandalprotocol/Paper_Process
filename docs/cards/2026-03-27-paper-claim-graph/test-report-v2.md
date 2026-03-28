# Test Report v2 — Paper Claim Graph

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
| execute 参考 | `execute-report-v1.md` / `execute-report-v2.md` / `execute-report-v3.md` |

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

- 修改文件：`README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/logging.md`、`docs/validation.md`、`docs/api-spec.md`、`docs/openapi.md`、`schemas/*.schema.json`、`paper_claim_graph/*`
- 关键函数：`paper_claim_graph/cli.py`、`paper_claim_graph/config.py`、`paper_claim_graph/run_manifest.py`、`paper_claim_graph/phase0~3/*`
- 日志接入：`logs.py` + `paper_claim_graph/cli.py`，实际目标字段为 `run_id`、`phase`、`paper_id`（per-paper）、`provider_tier`、`degraded`、`artifact_path`，且 `index.json` 不得为空数组
- Schema 校验接入：`validators.py` + `schemas/*.schema.json`
- card 路径与版本：`docs/cards/2026-03-27-paper-claim-graph/card-v2.md`
- 本轮重点：验证 `execute-report-v3.md` 中声明的日志契约修复是否已解除 testing 阻塞

## 3. 虚拟环境确认

已执行：

```bash
pwd
if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '%s\n' '未找到虚拟环境 Python'; fi
python --version
```

结果：工作目录正确；`.venv/Scripts/python.exe` 存在；`python --version` 输出 `Python 3.11.14`。

## 4. 数据来源策略

### 4.1 本次 formal test 使用的非 replay 真实数据

| 类别 | 实际来源 | 用途 |
|------|----------|------|
| 当前控制面 | `.opencode/runtime/current-phase.json` | phase / card / gate 校验 |
| locked card | `docs/cards/2026-03-27-paper-claim-graph/card-v2.md` | 测试目标与边界 |
| validation targets | `docs/cards/2026-03-27-paper-claim-graph/artifacts/validation-targets.json` | 真实测试命令与验收点 |
| replay 参考 | `replay-plan-v1.md`、`replay-sources-v1.md`、`replay-report-v1.md`、`artifacts/regression-profile.json` | 仅做边界参考 |
| execute 参考 | `execute-report-v1.md`、`execute-report-v2.md`、`execute-report-v3.md` | 修改文件 / 函数 / 日志 / Schema 接入确认 |
| 真实输入 | `paper-assets/*`（当前 10 篇 paper） | 非 replay 输入 |
| config 现实状态 | `manifest.json -> provider_summary.configured_groups=[]` | 判定当前环境未覆盖 live provider / OCR |
| 本次测试新生成 runs | `runs/f1e68aee-3bec-42c8-88bd-f828aaf69b61`、`runs/f21f59ad-b3b2-4514-8163-b4228ac0d133`、`runs/59f2334b-3250-4510-a0ea-fc83ddf0a654` | formal test 运行输出 |

### 4.2 明确排除项

- `docs/cards/2026-03-27-paper-claim-graph/artifacts/replay/*`
- replay build 阶段生成的 inventory / subset / pending snapshot 结论
- replay pass/fail 结果本身

## 5. replay 边界确认

1. replay 结果仅作为 execute 高频反馈参考。
2. 本报告全部 CLI 结论基于本次重新执行的**非 replay 真实命令**与新生成 runs。
3. `replay-report-v1.md` 的覆盖范围 / 不覆盖项只做背景参考，不直接继承为 formal test 结论。

## 6. 真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|------|------|----------|----------|
| 结构快检 | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | README / ENVIRONMENT / validation-targets | 编译通过 |
| Schema 列举 | `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | README / ENVIRONMENT / validation-targets | 输出非空 schema 列表 |
| 最小可运行 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1` | README / ENVIRONMENT / card | 成功生成单篇 phase0 run |
| 分阶段主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id f1e68aee-3bec-42c8-88bd-f828aaf69b61` | README / docs/api-spec.md | Phase1 成功 |
| 分阶段主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id f1e68aee-3bec-42c8-88bd-f828aaf69b61` | README / docs/api-spec.md | Phase2 成功 |
| 分阶段主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id f1e68aee-3bec-42c8-88bd-f828aaf69b61` | README / docs/api-spec.md | Phase3 成功 |
| 代表集主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3` | README / ENVIRONMENT / validation-targets | 3 篇端到端成功 |
| MVP 主流程验证 | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 10` | README / ENVIRONMENT / validation-targets | 10 篇端到端成功 |
| 异常输入 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id does-not-exist` | docs/api-spec.md 错误语义 | 非零退出并可定位缺失 run |

## 7. 真实命令测试结果

| 命令 | 退出码 | 结果摘要 | 关键产物 / 备注 |
|------|--------|----------|-----------------|
| compileall + schema list | `0` | 通过；输出 18 个 schema 名称 | 结构入口存在 |
| `phase0 --paper-limit 1` | `0` | 通过；单篇真实输入 run 成功 | `run_id=f1e68aee-3bec-42c8-88bd-f828aaf69b61` |
| `phase1 --run-id f1e68aee-3bec-42c8-88bd-f828aaf69b61` | `0` | 通过；`claim_count=6`，`degraded=True` | 生成 `phase1/*.json` |
| `phase2 --run-id f1e68aee-3bec-42c8-88bd-f828aaf69b61` | `0` | 通过；`node_count=25`，`edge_count=45` | 生成 `graph/phase2/*.json` |
| `phase3 --run-id f1e68aee-3bec-42c8-88bd-f828aaf69b61` | `0` | 通过；`cluster_count=1`，`controversy_count=1` | 生成 `reports/phase3/*.json` |
| `run-all --paper-limit 3` | `0` | 通过；3 篇代表集端到端完成 | `run_id=f21f59ad-b3b2-4514-8163-b4228ac0d133` |
| `run-all --paper-limit 10` | `0` | 通过；10 篇 MVP 端到端完成 | `run_id=59f2334b-3250-4510-a0ea-fc83ddf0a654` |
| `phase1 --run-id does-not-exist` | `1` | 按预期失败；定位到 `runs\\does-not-exist\\manifest.json` 缺失 | 当前仍输出原始 traceback |

## 8. Schema 校验结果

| 校验对象 | 实际命令 / 方法 | 结果 |
|----------|------------------|------|
| schema 定义可加载 | 逐个执行 `validators.load_schema(name)` | 通过；`SCHEMA_LOAD_COUNT=18` |
| 单篇分阶段 run | 对 `runs/f1e68aee-3bec-42c8-88bd-f828aaf69b61` 的 15 个 JSON 逐个执行 `validators.validate_file(..., schema_name, strict=True)` | 通过；`SINGLE_VALIDATED=15` |
| 3 篇代表集 run | 对 `runs/f21f59ad-b3b2-4514-8163-b4228ac0d133` 的 29 个 JSON 逐个执行 `validators.validate_file(..., schema_name, strict=True)` | 通过；`REPRESENTATIVE_VALIDATED=29` |
| 10 篇 MVP run | 对 `runs/59f2334b-3250-4510-a0ea-fc83ddf0a654` 的 78 个 JSON 逐个执行 `validators.validate_file(..., schema_name, strict=True)` | 通过；`FULL_VALIDATED=78` |
| full run 状态 | 读取 `runs/59f2334b-3250-4510-a0ea-fc83ddf0a654/manifest.json` | 通过；10 篇 paper 的 `run_phases.phase0~phase3.status` 均为 `completed` |

结论：本次 formal test 生成的 schema 定义与运行输出文件在已检查范围内有效。

## 9. 日志验证结果

| 检查项 | 结果 | 说明 |
|--------|------|------|
| `runs/<run_id>` 目录完整性 | 通过 | 单篇 / 3 篇 / 10 篇 run 均存在 `manifest.json`、`paper-manifest.json`、`papers/`、`graph/`、`reports/`、`logs/` |
| `flow.log` 字段契约 | 通过 | `SINGLE_FLOW_HAS_ALL=True`、`FULL_FLOW_HAS_ALL=True` |
| `data.log` 字段契约 | 通过 | `SINGLE_DATA_HAS_ALL=True`、`FULL_DATA_HAS_ALL=True` |
| `paper_id`（per-paper） | 通过 | `SINGLE_PAPER_ID_PRESENT=True`、`FULL_PAPER_ID_PRESENT=True` |
| `provider_tier` / `degraded` | 通过 | OCR / heuristic / aggregated 路径均进入文本日志与 `index.json` |
| `artifact_path` | 通过 | per-artifact 与聚合摘要日志都出现明确 `artifact_path=` |
| `index.json` 非空 | 通过 | 单篇 `INDEX_COUNT=31`；10 篇 `INDEX_COUNT=112` |
| `index.json` 结构化字段 | 通过 | `INDEX_HAS_ARTIFACT=True`、`INDEX_HAS_PROVIDER=True`、`INDEX_HAS_PAPER=True` |
| 错误场景可定位 | 通过 | 异常输入返回 `EXIT_CODE=1` 并指向缺失 manifest |

结论：`test-report-v1.md` 中阻塞的日志字段契约问题已在本轮非 replay 真实测试中复测通过；`docs/logging.md` 与当前实现已对齐。

## 10. 文档回写表

| 文件 | 检查结果 | 是否修改 | 说明 |
|------|----------|----------|------|
| `README.md` | 入口命令与实际一致 | 否 | `phase0`、`phase1~3`、`run-all` 与实际执行一致 |
| `AGENTS.md` | phase / replay / test 边界与实际一致 | 否 | 本次保持“test 不得把 replay 当最终结论” |
| `ENVIRONMENT.md` | 环境前提、非 replay 边界与实际一致 | 否 | 当前环境未配置 live provider / OCR，故为 degraded 路径 |
| `docs/validation.md` | formal test / non-replay 边界与实际一致 | 否 | 本次全部结论基于非 replay 新 run |
| `docs/api-spec.md` | CLI 入口与错误语义基本一致 | 否 | 异常输入满足非零退出与定位，但仍为 traceback 形式 |
| `docs/logging.md` | 与实际一致 | 否 | `run_id`、`phase`、`paper_id`、`provider_tier`、`degraded`、`artifact_path`、`index.json` 均满足 |
| `docs/workflows.md` | testing 阶段要求与实际一致 | 否 | 本次已回写 `test-report-v2.md` |

## 11. test-report 回写

- 已写入：`docs/cards/2026-03-27-paper-claim-graph/test-report-v2.md`

## 12. 测试结论

### 12.1 replay 结果与 formal test 结论区分

- replay 文档只作为测试前背景参考。
- 本结论基于本次新执行的非 replay 真实 runs：
  - `f1e68aee-3bec-42c8-88bd-f828aaf69b61`
  - `f21f59ad-b3b2-4514-8163-b4228ac0d133`
  - `59f2334b-3250-4510-a0ea-fc83ddf0a654`

### 12.2 formal test 结论

1. CLI 最小可运行、分阶段入口、3 篇代表集与 10 篇 MVP `run-all` 均已在非 replay 真实输入上重新跑通。
2. 运行输出目录与主要 artifacts 已生成，并在已检查范围内通过 Schema 校验。
3. 日志契约阻塞项已解除：`run_id`、`phase`、`paper_id`（per-paper）、`provider_tier`、`degraded`、`artifact_path` 已进入文本日志，且 `index.json` 为非空结构化数组。
4. 文档中的测试入口与当前实际 CLI 保持一致。
5. 当前环境仍未覆盖 live provider / OCR 真实连通性与质量；`provider_summary.configured_groups=[]`，因此本轮结论仅覆盖 degraded / 非 live 路径。

### 12.3 总结

- 当前 testing 结论：**部分通过**。
- 对“日志契约修复后是否已满足继续推进条件”这一轮 gate：**是，已满足，不需要回退 execute**。
- 对“live provider / OCR 已完成 formal coverage”这一点：**否，当前环境未覆盖**。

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
