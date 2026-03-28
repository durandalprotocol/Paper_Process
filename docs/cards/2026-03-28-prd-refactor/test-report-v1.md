# Test Report v1 — Non-Replay Real-Data Verification Pass

## 步骤 1：确认收到的执行报告、phase、card 与 git 管理卡

- 当前 phase：`testing`
- 当前 control-plane：`workflow=feature_change`、`phase=testing`、`plan_locked=true`、`replay_locked=true`
- card 路径与版本：`docs/cards/2026-03-28-prd-refactor/card-v2.md`（latest card，`PLAN_LOCKED=true`）
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v8.md`
- execute-report 路径与版本：`docs/cards/2026-03-28-prd-refactor/execute-report-v7.md`
- 最新 execute 已接受代码/文档闭环：`b479a2b`（residue cleanup code）+ `2f06e2b`（docs writeback）；`execute-report-v7.md` 当前 pass 本身无业务代码改动
- execute 阶段提交分组与关键回退点：正式分组仍以 locked card 的 Group A-F 为主；`git-management-v8.md` 额外闭合 Group U（docs-only closure）；当前 accepted execute evidence 关键回退锚点为 `b479a2b` / `2f06e2b`
- 修改文件（latest execute pass）：`docs/cards/2026-03-28-prd-refactor/git-management-v8.md`、`docs/cards/2026-03-28-prd-refactor/execute-report-v7.md`
- 修改函数（latest execute pass）：无；业务代码未在 v7 pass 中变更
- 日志接入确认：`manifest.json` / `logs/*/index.json` / `phase1/extraction.json.route.telemetry` 中可见 `invalid_run`、`gate_failures`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`
- Schema 校验接入确认：`validators.list_schemas()` 可枚举当前 schema；`validators.validate_file()` 可校验 run artifacts

### card 校验结果

| 校验项 | 结果 | 说明 |
|---|---|---|
| card 存在 | pass | `card-v2.md` 存在 |
| card 为最新版本 | pass | `card-v2.md` 是当前 card 目录最新版本 |
| `PLAN_LOCKED=true` | pass | card §12-13 |
| `artifacts/validation-targets.json` 存在 | pass | 已读取并可用 |

## 步骤 2：确认虚拟环境

```bash
pwd && if [ -f .venv/Scripts/python.exe ]; then ls -l .venv/Scripts/python.exe; else printf '未找到虚拟环境 Python\n'; fi && python --version
```

结果：

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe`：存在
- `Python 3.11.14`

## 步骤 3：读取 validation-targets / git-management 并识别真实数据来源

已读取并确认：

- `.opencode/runtime/current-phase.json`
- locked card：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- latest git-management：`docs/cards/2026-03-28-prd-refactor/git-management-v8.md`
- latest execute-report：`docs/cards/2026-03-28-prd-refactor/execute-report-v7.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- replay 边界文件：`replay-plan-v1.md`、`replay-sources-v1.md`、`replay-report-v1.md`、`artifacts/regression-profile.json`
- authority docs：`human_input_doc/architecturePRD.md`、`human_input_doc/20260328-quality_/20260328-quality.md`、`human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- 文档入口：`README.md`、`AGENTS.md`、`ENVIRONMENT.md`、`docs/validation.md`、`docs/troubleshooting.md`、`docs/workflows.md`

### 数据来源策略

| 类别 | 本次测试采用 | 说明 |
|---|---|---|
| 非 replay 真实输入 | `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74`、`paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826`、`paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c` | 均不在 replay-plan 已登记语料集合中 |
| 配置来源 | repo `credentials/credentials.json` + 环境解析 | `provider-summary` 显示 L1/L2/OCR/EMBEDDING live_ready=true |
| 运行输出 | `runs/af651ec8-b4b8-4089-8f89-69f93a48e065/*`、`runs/6f31fcbe-f57c-4cc4-ae7c-4e2f345b1492/*` | 本次 formal test 新产生 |
| 明确排除 | replay assets / historical replay runs / legacy `claims.json` 作为最终证据 | 仅作边界参考，不作正式结论 |

## 步骤 4 前补充：确认 replay 边界

1. replay 结果不作为最终测试结论。
2. 本次正式测试使用的是 **非 replay** 真实 `paper-assets`：`8600173d...`、`9e4e43f4...`、`d9d50700...`。
3. accepted replay / execute evidence（如 `7afd...` / `5994...` / `ccf0...`）仅用于背景对比，不继承其 pass 结论。

## 步骤 4：生成真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|---|---|---|---|
| 最小可运行 | `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | locked card / README / ENVIRONMENT | 编译 smoke 通过 |
| Schema 枚举 | `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | locked card / docs/validation.md | schema registry 可枚举 |
| Provider surface | `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary` | locked card / README / ENVIRONMENT | L1/L2/OCR/EMBEDDING 摘要可见且脱敏 |
| 单篇 non-replay Phase0 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128` | 非 replay 真实 paper-assets | 产出 `text.json` / `visuals.json` / `prepared.md` |
| 单篇 non-replay Phase1 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id af651ec8-b4b8-4089-8f89-69f93a48e065 --phase1-timeout-sec 120` | 上一步真实 run | 产出 `extraction.json`，无 retry/timeout/skipped |
| 单篇 non-replay Phase2 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase2 --run-id af651ec8-b4b8-4089-8f89-69f93a48e065 --relation-timeout-sec 90 --feedback-timeout-sec 90` | 上一步真实 run | 产出 phase2 artifacts |
| 单篇 non-replay Phase3 | `.venv\Scripts\python.exe -m paper_claim_graph.cli phase3 --run-id af651ec8-b4b8-4089-8f89-69f93a48e065 --report-timeout-sec 90` | 上一步真实 run | 产出 phase3 artifacts |
| 三篇 non-replay run-all | `.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | 非 replay 真实 3-paper corpus | 复现实测 multi-paper path；若 gate fail，必须 `invalid_run=true` + `blocked_after_phase` + `gate_failures[]` |
| 异常/阻断验证 | 读取 blocked run `manifest.json` 并做 schema validation | 上述 3-paper real run | 错误可定位，manifest 合法 |

## 步骤 5：执行真实程序命令测试

### 5.1 真实命令测试结果表

| 命令 | 结果 | run_id | 关键输出 / 结论 |
|---|---|---|---|
| `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py` | pass | - | 编译 smoke 通过 |
| `.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"` | pass | - | 输出 21 个 schema 名称 |
| `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary` | pass | - | `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| `phase0 --paper-id 8600173d...` | pass | `af651ec8-b4b8-4089-8f89-69f93a48e065` | 生成 `text.json` / `visuals.json` / `prepared.md`；phase0 gate pass |
| `phase1 --run-id af651ec8... --phase1-timeout-sec 120` | pass | `af651ec8-b4b8-4089-8f89-69f93a48e065` | `claim_count=16`、`evidence_count=16`、`entity_count=3`、`retry_count_total=0`、`timeout_error_count=0`、`skipped_chunk_ids=[]` |
| `phase2 --run-id af651ec8... --relation-timeout-sec 90 --feedback-timeout-sec 90` | pass | `af651ec8-b4b8-4089-8f89-69f93a48e065` | 产出 `graph.json` / `relations.json` / `confidence.json`；`degraded=true`、`provider_tier=heuristic`、`relation_count=0` |
| `phase3 --run-id af651ec8... --report-timeout-sec 90`（与 phase2 并行的第一次） | fail | `af651ec8-b4b8-4089-8f89-69f93a48e065` | 因 phase2 尚未落盘导致 `FileNotFoundError`；属命令串行化问题，不是业务代码修改 |
| `phase3 --run-id af651ec8... --report-timeout-sec 90`（phase2 完成后重跑） | pass | `af651ec8-b4b8-4089-8f89-69f93a48e065` | 生成 `clusters.json` / `matrix.json` / `controversy-report.json`；gate pass |
| `run-all --paper-ids-file non-replay-three-paper-test-input-v1.json ...` | fail | `6f31fcbe-f57c-4cc4-ae7c-4e2f345b1492` | phase0/phase1 实跑完成，但 `invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=['P1-G06']`，Phase2 被正确阻断 |

### 5.2 阻断 run 细化结论

| paper_id | claim_count | rejected_count | rejected_ratio | reference_loop_closed | retry/timeout/skipped | 结论 |
|---|---:|---:|---:|---|---|---|
| `8600173d-3f5a-454b-8a18-1616e2f83a74` | 16 | 0 | `0.0000` | `true` | `0 / 0 / []` | 绿色 |
| `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | 15 | 31 | `0.6739` | `true` | `0 / 0 / []` | 命中 `P1-G06`，导致整次 3-paper run invalid |
| `d9d50700-a37f-4efe-857a-06d0ef06ca1c` | 15 | 13 | `0.4643` | `true` | `0 / 0 / []` | 未单独触发 gate |

## 步骤 6：Schema 校验测试

| 校验对象 | 命令 / 方法 | 结果 | 说明 |
|---|---|---|---|
| schema registry | `validators.list_schemas()` | pass | 可枚举 `run-manifest`、`phase0-text`、`phase0-visuals`、`phase1-extraction`、`phase2-*`、`phase3-*` 等 |
| 成功单篇 run artifacts | `validators.validate_file(...)` + `validate_prepared_markdown(...)` | pass | `run-manifest`、`phase0-text`、`phase0-visuals`、`prepared.md`、`phase1-extraction`、`phase2-*`、`phase3-*` 全部为 `true` |
| blocked 3-paper run manifest | `validators.validate_file(...)` | pass | `invalid_run=true` 的 blocked manifest 仍 schema-valid |
| blocked paper extraction | `validators.validate_file(...)` | pass | `9e4e43f4.../phase1/extraction.json` schema-valid；说明失败是 quality gate，而非 schema 损坏 |

## 步骤 7：日志验证

| 校验项 | 结果 | 证据 |
|---|---|---|
| 日志目录已产生 | pass | `runs/af651ec8.../logs/af651ec8.../`、`runs/6f31fcbe.../logs/6f31fcbe.../` |
| 关键日志字段完整 | pass | `index.json` 中存在 `run_id`、`phase`、`paper_id`、`provider_tier`、`degraded`、`timeout_sec`、`artifact_path` |
| 关键阶段事件存在 | pass | `phase0:paragraph_clean`、`phase0:visual_extract`、`phase0:assemble_prepared`、`phase1:paper_extract`、`phase2:relation_check`、`phase2:feedback_retry`、`phase3:controversy` 均可定位 |
| 错误场景可定位 | pass | blocked run `manifest.json` 明确 `invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=['P1-G06']`；phase3 首次失败也在命令 stderr 中可追溯 |

## 步骤 8：文档回写

| 文档 | 检查结果 | 是否修改 | 说明 |
|---|---|---|---|
| `README.md` | 已检查 | 否 | CLI contract、formal-test boundary 与本次结论一致，无需更新 |
| `AGENTS.md` | 已检查 | 否 | testing 必须非 replay 真实数据，与本次执行一致 |
| `ENVIRONMENT.md` | 已检查 | 否 | timeout / concurrency / provider boundary 与本次实跑一致 |
| `docs/validation.md` | 已检查 | 否 | schema / invalid-run 语义与本次 blocked run 一致 |
| `docs/troubleshooting.md` | 已检查 | 否 | “execute 把 replay 当最终结论”边界与本次做法一致 |
| `docs/workflows.md` | 已检查 | 否 | `testing` 阶段要求 non-replay real-data，与本次一致 |

> 本次文档回写仅新增当前正式测试产物，不修改 authority 文档正文。

## 步骤 9：回写 test-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/test-report-v1.md`
- 附带写入测试输入登记：`docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json`

## 步骤 10：输出完整测试报告 / 测试结论

### 10.1 已证明通过的内容

1. card / phase / git-management / execute-report / validation-targets / replay 边界前置条件全部成立。
2. compile / schema registry / provider-summary 均通过。
3. 单篇 non-replay 真实论文 `8600173d...` 的 `phase0 -> phase1 -> phase2 -> phase3` 命令面可跑通。
4. 单篇 run `af651ec8...` 的 schema、日志、artifact 路径、`reference_loop_closed=true`、`retry_count_total=0`、`timeout_error_count=0`、`skipped_chunk_ids=[]` 均成立。
5. 三篇 non-replay 真实 run `6f31fcbe...` 正确在 Phase1 hard gate 失败时阻断到 `phase1`，并把 `invalid_run=true` / `blocked_after_phase=phase1` / `gate_failures=['P1-G06']` 写回 manifest。

### 10.2 当前失败 / 风险项

1. 三篇 non-replay multi-paper 正式命令 **未通过**：`run_id=6f31fcbe-f57c-4cc4-ae7c-4e2f345b1492` 被 `P1-G06` 阻断。
2. 触发点为论文 `9e4e43f4-9eb4-4a00-b531-bce32dac7826`：`rejected_count=31`、`kept_count=15`、`rejected_ratio=0.6739 > 0.5`。
3. 单篇 run 的 `phase2` 为 `provider_tier=heuristic`、`degraded=true` 且 `relation_count=0`；这不足以证明 multi-paper Phase2/3 release-gate 能力。
4. 第一次并行触发 `phase3` 的失败是命令时序问题；重跑后通过，不计作业务缺陷，但保留为真实测试记录。

### 10.3 当前仍未被正式证明的 release-gate 范围

- `20260328-quality.md` 的全部量化阈值（Phase0/Phase1/Phase2/3）
- non-replay 3-run consistency `>=95%`
- medical hard-sample acceptance `>=95%`
- SLA / latency / retry success / fatal failure 统计
- multi-paper non-replay Phase2/3 绿色通过（当前被 `P1-G06` 阻断，未进入 Phase2）

### 10.4 是否足以离开 testing

**否。必须留在 `testing`。**

理由：当前已有非 replay 单篇真实 run 证明命令面可工作，但 multi-paper non-replay 正式命令 `run-all` 仍产生 `invalid_run=true` 且 `gate_failures=['P1-G06']`，不满足“足以离开 testing 并推进”的最低条件。

## 检查点

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 执行报告确认章节存在
- [x] git 管理卡确认章节存在
- [x] replay 边界确认章节存在
- [x] 真实测试命令表存在
- [x] 真实命令测试结果表存在
- [x] Schema 校验结果表存在
- [x] 日志验证结果表存在
- [x] 文档回写表存在
- [x] test-report 回写章节存在
- [x] 测试总结存在
