# Execute Report v11 — 860 JSON-first quality cleanup pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v12.md`
- 计划意图类型：feature execute / JSON-first 860 quality loop
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v12.md`、`execute-report-v11.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/phase1/extract_entities.py`
- 日志要求：复核 `degraded`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`、`invalid_run`、`gate_failures`
- 校验要求：compile smoke + `8600173d...` real single-paper phase0/phase1 proof + exact non-replay three-paper rerun
- 预期提交分组与关键回退点：单组 `Group Y`；回退到本次 commit 前一提交

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v11.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v10.md`
- `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- direct evidence files for `8600173d...`:
  - `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/.../phase1/extraction.json`
  - `runs/0c340d57-9026-4845-97d8-bd101d7690c5/.../phase1/extraction.json`
  - `runs/f167d06c-5729-4c18-aae9-71f893792ff7/.../phase1/extraction.json`
  - `runs/0eaea930-1c5b-469e-8760-84f883e2d5f3/.../phase1/extraction.json`
  - latest proof run phase0/phase1 outputs under `runs/2a1265a3-ff78-4781-aa0e-2ff7f1da2f72/...`
  - current raw source files under `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74/*`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- 本次只做 860 单纸 JSON-first quality loop，不扩大到 broader Phase1 redesign
- replay 资产只作 execute 边界参考；正式证明使用 non-replay real reruns

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次不修改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v12.md`、`execute-report-v11.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | 仅 860 相关 degraded-claim rejection / sentence handling / entity normalization 覆盖 |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 `phase1-extraction`、`run-manifest` 等契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group Y — 860 JSON-first quality cleanup

- 修改文件：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/extract_entities.py`
- 目的：
  1. 阻止 `8600173d...` 中 MMAS instrument description / inclusion-flow / baseline-balance / follow-up-future boilerplate 被接受为 claims；
  2. 修复 degraded sentence splitting，减少数值碎片和 spillover acceptance；
  3. 提升 `genital fungal infections`、`MMAS-8`、`medication beliefs`、`medication concerns`、`external genital cleaning`、`dapagliflozin` 的实体质量；
  4. 保留真实结果型 adherence / infection / medication-belief findings，并不扩到非目标功能面。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- real single-paper proof：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 2a1265a3-ff78-4781-aa0e-2ff7f1da2f72 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120`
- exact requested rerun after proof improvement：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- single-paper proof run `2a1265a3-ff78-4781-aa0e-2ff7f1da2f72` (`8600173d...`)：
  - `claim_count=8`
  - `entity_count=8`
  - removed MMAS / future-study / inclusion-flow / baseline-section junk
  - entities now include `genital fungal infections` / `MMAS-8` / `external genital cleaning` / normalized `dapagliflozin`
- exact three-paper rerun `06ecd34e-410a-4a35-9751-0e2846d11977` (`8600173d...`)：
  - `claim_count=8` (from `11` in `f167...`, `15` in `2e99...`)
  - `entity_count=8` (from `3` in `f167...`, `4` in `2e99...`)
  - no misspelled `dapaglifozin` entity duplicate remains
  - retained adherence / infection / medication-concern result-bearing claims under degraded path
- exact three-paper rerun whole-run：
  - `invalid_run=false`
  - `gate_failures=[]`

## 步骤 8：接入日志

本次未新增日志代码，但复核了以下 telemetry 仍可见：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `phase1/extraction.json.route.telemetry.retry_count_total`
- `phase1/extraction.json.route.telemetry.timeout_error_count`
- `phase1/extraction.json.route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- `phase1-extraction` 与 `run-manifest` 既有契约继续被 proof run / exact rerun 产物满足。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v12.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v11.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v12.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v11.md`

### 关键 evidence

- `8600173d...` 已去掉 MMAS instrument-description / follow-up boilerplate / baseline-characteristics / inclusion-flow 类 accepted claims。
- `8600173d...` entities 从 `3-4` 提升到 `8`，新增 `genital fungal infections`、`MMAS-8`、`medication beliefs`、`medication concerns`、`external genital cleaning`，并修复 `dapagliflozin` 规范化。
- exact rerun 中 `9e4e43f4...` 维持 `claim_count=8 / entity_count=14`，`d9d50700...` 维持 `claim_count=9 / entity_count=10`，未见 860-scope widening 回退。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖本次 Phase1 代码修复与当前 execute artifacts。

### 当前 blockers / 未完成项

1. `8600173d...` 在 provider-failure-heavy degraded path 下仍保留少量不够优雅的 result sentence formatting；若要继续收敛，需要下一轮 execute 专注 degraded sentence cleanup。
2. 当前 head 仍更适合继续处于 `executing`，而不是直接推进 formal-test 结论。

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
