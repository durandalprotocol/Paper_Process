# Execute Report v9 — JSON-First Phase1 Quality Remediation Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v10.md`
- 计划意图类型：feature execute / JSON-first extraction-quality remediation
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v10.md`、`execute-report-v9.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/phase1/extract_entities.py`
- 日志要求：复核 single-paper 与 3-paper rerun 的 `retry_count_total`、`successful_live_calls`、`skipped_chunk_ids`、`invalid_run`、`gate_failures`
- 校验要求：compile smoke + `9e4e43f4...` 单篇 proof + non-replay 三篇 formal rerun
- 预期提交分组与关键回退点：单组 W；提交后如需回退，回退到本次 commit 前一提交

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`
- `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- 本次只做 Phase1 JSON 质量修复，不做 broad refactor
- replay 资产仍只作 execute 边界参考；本次最终 rerun 使用 non-replay 真实数据

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 pass 不改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v10.md`、`execute-report-v9.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | 仅 Phase1 JSON-first 质量修复所需最小修改 |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 `phase1-extraction`、`run-manifest` 等契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group W — JSON-first Phase1 quality remediation

- 修改文件：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/extract_entities.py`
- 目的：
  1. 去掉 design/protocol/objective/threshold boilerplate 在 `9e4e43f4...` 中被接受为 claim 的路径；
  2. 清理 fragment garbage，并让 heuristic fallback 只保留 high-value sentences；
  3. 为 `LV-GLS` / `LVMi` / `6MWT` / `HFpEF` / `CKD` / `kidney failure` / `KCCQ-12` / `dapagliflozin` 等关键实体补上规范化；
  4. 顺带消除 `8600173d...` 中 `dapaglifozin` 作为独立 entity 的拼写泄漏。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- single-paper proof：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 3e73ed05-d6a1-42be-a0fe-1551cf5f8927 --chunk-concurrency-limit-per-paper 1 --global-llm-call-limit 1 --phase1-timeout-sec 120`
- meaningful-improvement rerun：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- target proof run `3e73ed05-d6a1-42be-a0fe-1551cf5f8927`：
  - `claim_count=8`
  - `degraded_count=2`
  - `no_stats_count=8`
  - accepted objective/endpoint garbage removed (`garbage_count=0`)
  - `entity_count=14`
  - useful retained/added entities include `LV-GLS` / `LVMi` / `6MWT` / `HFpEF` / `CKD` / `kidney failure` / `KCCQ-12` / `dapagliflozin`
- non-replay three-paper rerun `0c340d57-9026-4845-97d8-bd101d7690c5`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `phase1.papers_failed_gate=0`
  - `run_phases.phase2.gate.passed=true`
  - `run_phases.phase3.gate.passed=true`
  - 但 `llm_stats.failed=23` / `retried=23`，secondary papers remained unstable

## 步骤 8：接入日志

本次未新增日志代码，但复核了以下 telemetry 仍可见：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `phase1/extraction.json.route.telemetry.retry_count_total`
- `phase1/extraction.json.route.telemetry.timeout_error_count`
- `phase1/extraction.json.route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- `phase1-extraction` 与 `run-manifest` 既有契约继续被 proof run 与 three-paper rerun 产物满足。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v10.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v9.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v10.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v9.md`

### 关键 evidence

- `9e4e43f4...` 的 accepted protocol/objective garbage 已从 proof extraction 中移除；fragment threshold garbage 也已移除。
- `9e4e43f4...` 的 key entities 从 baseline `5` 个提升到 proof `14` 个。
- `8600173d...` 的 `dapaglifozin` spelling leak 在 three-paper rerun 中不再以独立 entity 出现。
- 但 three-paper rerun 暴露 secondary instability：`8600173d...` / `d9d50700...` 在 provider-failure-heavy path 下质量未稳定，因此当前 head 仍不宜离开 `executing`。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖本次 Phase1 代码修复、现有 `test-report-v2.md`、以及新的 execute artifacts。

### 当前 blockers / 未完成项

1. Priority-1 paper JSON quality已实质改善。
2. 但 non-replay 三篇 rerun 仍显示 provider instability 与 secondary-paper质量漂移；需要下一轮 execute 再收敛，暂不建议交 primary-agent review 作为可退出 executing 的 head。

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
