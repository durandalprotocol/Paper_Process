# Execute Report v8 — Phase1 P1-G06 Blocker Execute Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- 计划意图类型：feature execute / blocker-focused manual pass
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v9.md`、`execute-report-v8.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py`
- 日志要求：复核 blocker run 与 rerun 的 `invalid_run`、`gate_failures`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`
- 校验要求：compile + blocker single-paper proof + non-replay three-paper rerun
- 预期提交分组与关键回退点：单组 V；提交后可回退到本次 code/docs commit 前一提交

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v8.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v7.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/test-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- 本次只修复 non-replay formal test 暴露的 `9e4e43f4-9eb4-4a00-b531-bce32dac7826` Phase1 `P1-G06` blocker
- replay 资产仍只作 execute 边界参考，本次验证使用非 replay 真实数据

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 pass 不改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v9.md`、`execute-report-v8.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | 仅 Phase1 blocker 所需最小代码修复 |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 `phase1-extraction`、`run-manifest` 等契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group V — non-replay `P1-G06` blocker fix

- 修改文件：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/cli.py`
- 目的：
  1. 把协议/设计型论文中的低价值背景筛除继续保留为诊断信息，而不是一律作为 `P1-G06` 的硬失败分母；
  2. 让 formal non-replay 阻塞纸 `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 先在单篇 real run 上清除 `P1-G06`；
  3. 再用同一批 non-replay 三篇输入重跑 `run-all` 验证整条链路是否转绿。

最小相关验证：

- `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- blocker single-paper proof:
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 030dbfb2-3706-4491-a5a3-94a16b1fbdb9 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120`
- blocker three-paper rerun:
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file "docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json" --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- blocker single-paper run `030dbfb2-3706-4491-a5a3-94a16b1fbdb9`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `claim_count=10`
  - `entity_count=4`
  - `rejected_count=18`
  - `retry_count_total=0`
  - `timeout_error_count=0`
- blocker three-paper rerun `0eaea930-1c5b-469e-8760-84f883e2d5f3`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `phase1.papers_failed_gate=0`
  - `relation_count=3`
  - `cluster_count=2`
  - `llm_stats.retried=0`
  - `llm_stats.failed=0`

## 步骤 8：接入日志

本次未新增日志代码，但修复复核了以下 telemetry 仍可见：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `phase1/extraction.json::route.telemetry.retry_count_total`
- `phase1/extraction.json::route.telemetry.timeout_error_count`
- `phase1/extraction.json::route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- 既有 `phase1-extraction` 与 `run-manifest` 契约继续被真实 rerun 产物满足。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v9.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/cli.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`

### 关键 evidence

- formal non-replay blocker paper `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 在 `030dbfb2-3706-4491-a5a3-94a16b1fbdb9` 上清除 `P1-G06`
- 同一批 non-replay 三篇输入在 `0eaea930-1c5b-469e-8760-84f883e2d5f3` 上转绿：`invalid_run=false`、`gate_failures=[]`
- 本次 blocker 仍是内容/门禁语义问题，不涉及 runtime retry/timeout； rerun telemetry 为 `retries=0`、`timeouts=0`

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖 blocker-fix 代码、既有 test artifacts、以及新的 execute artifacts

### 当前 blockers / 未完成项

1. execute blocker 已清除，下一步应回到 `testing` 做正式 non-replay test 复核。
2. phase 不在本文件内推进，由主 agent 负责。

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
