# Execute Report v4 — PRD Refactor Fresh Stability Evidence Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v5.md`
- 计划意图类型：feature execute / fresh no-code stability-evidence pass / bookkeeping closure pass
- 文档更新项：仅回写当前 `card_dir` 执行产物 `git-management-v5.md`、`execute-report-v4.md`
- Schema 更新项：无新增 schema；沿用既有 canonical contracts
- 代码修改项：无
- 日志要求：验证 `manifest.json` / `phase1/extraction.json` 中的 `invalid_run`、`gate_failures`、`llm_stats.retried`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`
- 校验要求：保留 green 10-paper phase0 path，并用精确参数完成 3 次真实 multi-paper run-all
- 预期提交分组与关键回退点：本次仅有 Group K docs/artifact writeback；历史 blocker code 回退点仍为 `fe39baf` / `e297f47`

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已重新读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v4.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v3.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/replay/input-corpus.json`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`

结论：

- card 校验通过，且 `PLAN_LOCKED=true`
- git-management 已定义全仓 commit、提交模板、回退点
- replay 资产只用于 execute 高频回归，不替代 formal test
- 本次 fresh pass 只做账务闭环修正与真实 multi-paper stability evidence 采集

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 fresh pass 不改动 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` / `docs/*` authority 正文
- 本次文档落地仅限当前 card 目录执行产物：`git-management-v5.md`、`execute-report-v4.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改；现行 authority 文档仍与 locked card 一致 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改；执行纪律不变 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改；显式 timeout / concurrency 规则保持有效 |
| docs/* 更新 | P0 | 完成 | 本次仅回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 仅复用既有 schema 契约 |
| 代码修改 | P1 | 完成（本次无修改） | 本次没有直接相关代码改动需求 |

## 步骤 6：Schema 更新

- 本次 fresh pass **没有新增 schema 文件**。
- 继续使用既有 `phase0-text` / `phase0-visuals` / `phase1-extraction` / `run-manifest` 契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group K — no-code stability evidence + bookkeeping closure

- 修改：
  - `docs/cards/2026-03-28-prd-refactor/git-management-v5.md`
  - `docs/cards/2026-03-28-prd-refactor/execute-report-v4.md`
- 目的：
  1. 关闭 `git-management-v4.md` / `execute-report-v3.md` 中对已存在 commit `e297f47` 的 stale pending-writeback wording；
  2. 记录本次 exact-args 真实稳定性证据；
  3. 保留 fresh green 10-paper phase0 path 证据。
- 最小相关真实回归：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
  - `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:\Users\21983\AppData\Local\Temp\prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`
  - 同一 `run-all` 命令重复执行 3 次
- 结果：
  - compile / schema / provider-summary 全部 pass；
  - 10-paper phase0 run `550630e7-e532-4d85-921c-bf74e7446f5c` 继续 `invalid_run=false`、`gate_failures=[]`、`papers_completed=10`；
  - 三次 multi-paper real run ids：`333dc87e-f564-480d-a305-bd4891c44395`、`9df2ad95-fba7-4870-8ce8-0a1b5c81e1a2`、`add2ad5a-be15-491a-bc90-cc6410f13b5e`；
  - 三次运行均 `invalid_run=false`、`gate_failures=[]`、`skipped_chunk_ids=[]`，且都有 phase2 / phase3 artifacts；
  - 第 2 / 3 次运行在 paper `017e...` 上出现 `retry_count_total=7` 与 `timeout_error_count=7`，但最终成功落盘，没有 skipped chunks。

## 步骤 8：接入日志

本次未新增日志代码，但 fresh runs 已继续验证以下 telemetry 触点仍可见：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `manifest.json::llm_stats.retried`
- `papers/*/phase1/extraction.json::route.telemetry.retry_count_total`
- `papers/*/phase1/extraction.json::route.telemetry.timeout_error_count`
- `papers/*/phase1/extraction.json::route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- `compileall` 通过，说明导入面保持闭环
- `validators.list_schemas()` 通过，说明 schema registry 仍可枚举
- fresh manifests / extraction artifacts 仍按既有 schema-contract 落盘并可读取

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v5.md`
- 已记录：旧 stale pending-writeback wording 的闭环修正、exact-args 真实回归命令、run_ids、retry/timeout/skipped evidence、green 10-paper phase0 preservation

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v4.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `docs/cards/2026-03-28-prd-refactor/git-management-v5.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v4.md`

### fresh pass 的关键证据

- stale pending-writeback wording 已被显式关闭：此前 blocker-pass writeback 已由 `e297f47` 完成；
- fresh 10-paper phase0 path 继续绿色：run `550630e7-e532-4d85-921c-bf74e7446f5c` 为 `invalid_run=false`、`gate_failures=[]`；
- exact-args three-paper path 三次真实重复运行的 run ids 为 `333dc87e-f564-480d-a305-bd4891c44395`、`9df2ad95-fba7-4870-8ce8-0a1b5c81e1a2`、`add2ad5a-be15-491a-bc90-cc6410f13b5e`；
- 三次运行均无 skipped chunks、无 gate failures，并落盘 phase2 / phase3 artifacts；
- 第 2 / 3 次运行在 `017e...` 上出现 7 次 timeout-retry，说明 exact requested settings 下仍有真实波动。

### 高频全仓 commit 摘要

- 历史 code commit：`fe39baf` — `fix(prd-refactor): capture blocker evidence and cleaner phase1 structure`
- 历史 docs closure commit：`e297f47` — `docs(prd-refactor): record fresh blocker execute pass`
- 本次仅新增 docs/artifact writeback；无代码提交

### 当前 blockers / 未完成项

1. 本次 pass 只采集证据，不改代码；因此 exact requested settings 下的 timeout-retry 波动仍保留给 primary-agent 判断。
2. 本次 execute 不推进 phase；是否进入 testing 仍由 primary-agent 决定。

## 检查点

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 收到的计划确认章节存在
- [x] 计划锁定状态确认章节存在且 `PLAN_LOCKED=true`
- [x] replay 资产确认章节存在
- [x] git 管理卡确认章节存在
- [x] regression profile 确认章节存在
- [x] 虚拟环境确认章节存在
- [x] 文档优先级执行表存在
- [x] Schema 更新章节存在（本次明确无需新增）
- [x] README / AGENTS / ENVIRONMENT / docs 更新章节存在
- [x] 小步修改与最小相关回归章节存在
- [x] 高频全仓 commit 章节存在
- [x] git-management 回写章节存在
- [x] execute-report 回写章节存在
- [x] 执行检查清单存在
