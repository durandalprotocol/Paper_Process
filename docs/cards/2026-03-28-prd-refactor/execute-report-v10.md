# Execute Report v10 — d9 degraded-fallback cleanup pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v11.md`
- 计划意图类型：feature execute / JSON-first degraded-fallback cleanup
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v11.md`、`execute-report-v10.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/phase1/extract_entities.py`
- 日志要求：复核 `successful_live_calls`、`failed_live_calls`、`skipped_chunk_ids`、`retry_count_total`、`invalid_run`、`gate_failures`
- 校验要求：compile smoke + `d9d50700...` degraded single-paper proof + exact non-replay three-paper rerun
- 预期提交分组与关键回退点：单组 `Group X`；回退到本次 commit 前一提交

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v10.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v9.md`
- `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- direct evidence files for `d9d50700...`:
  - `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/.../phase1/extraction.json`
  - `runs/0c340d57-9026-4845-97d8-bd101d7690c5/.../phase1/extraction.json`
  - `runs/0eaea930-1c5b-469e-8760-84f883e2d5f3/.../phase1/extraction.json`
  - `runs/6f31fcbe-f57c-4cc4-ae7c-4e2f345b1492/.../phase1/extraction.json`
  - `runs/0c340d57-9026-4845-97d8-bd101d7690c5/.../phase0/text.json`
  - `runs/0c340d57-9026-4845-97d8-bd101d7690c5/.../phase0/prepared.md`
  - `paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/parse/mineru/full.md`
  - `paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/content/content.json`
  - `paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/parse/mineru/layout.json`
  - `paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/parse/parse-artifact-manifest.json`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- 本次仅做 degraded fallback 清理，不扩到 broader Phase1 refactor
- replay 资产只作 execute 边界参考；正式证明使用 non-replay 真实 rerun

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次不修改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v11.md`、`execute-report-v10.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | 仅 degraded fallback 过滤/分句/实体补强所需最小修改 |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 `phase1-extraction`、`run-manifest` 等契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group X — d9 degraded-fallback cleanup

- 修改文件：
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/extract_entities.py`
- 目的：
  1. 阻止 table-note / caption / methods / aims / registration / formula-definition / spillover fragment 被 degraded fallback 接受为 claims；
  2. 保留 `d9d50700...` 的结果型比较 claim（low insulin resistance stroke reduction / interaction / ticagrelor-ASA vs clopidogrel-ASA）；
  3. 为 `insulin resistance`、`eGDR`、`TIA`、`CYP2C19 loss-of-function`、`recurrent stroke`、`bleeding events` 做安全实体补强；
  4. 不扩大到非目标 paper 的 schema/runtime redesign。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- degraded single-paper proof：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id d9d50700-a37f-4efe-857a-06d0ef06ca1c --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 1853a6a7-5adf-40b7-b3e2-414fab143222 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120`
- exact requested rerun after proof improvement：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- degraded proof run `1853a6a7-5adf-40b7-b3e2-414fab143222`：
  - `claim_count=13`
  - `degraded_count=13`
  - `no_stats_count=8`
  - table-note / aim / methods / definition junk no longer accepted
  - `entity_count=11`
- exact three-paper rerun `f167d06c-5729-4c18-aae9-71f893792ff7` (`d9d50700...`)：
  - `claim_count=10` (from `15`)
  - `degraded_count=10` (from `15`)
  - `no_stats_count=6` (from `8`)
  - `entity_count=11` (from `4`)
  - retained useful results for recurrent stroke reduction, insulin-resistance interaction, and low-insulin-resistance ticagrelor-ASA benefit
  - removed accepted table-note / aim / Schoenfeld / eGDR-definition / malformed spillover garbage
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

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v11.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v10.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v11.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v10.md`

### 关键 evidence

- `d9d50700...` 的 degraded fallback 已去掉 table-note / aim / methods / formula-definition / spillover garbage 接受路径。
- exact rerun 中 `d9d50700...` 从 `claim_count=15 / entity_count=4` 收敛到 `claim_count=10 / entity_count=11`。
- `9e4e43f4...` 在 exact rerun 中 `claim_count=8 / entity_count=14` 保持不变。
- `8600173d...` 在 exact rerun 中仅 `claim_count` 小幅收缩 `12 -> 11`，未见 scope-widen regression signal。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖本次 Phase1 代码修复与当前 execute artifacts。

### 当前 blockers / 未完成项

1. `d9d50700...` 的 degraded fallback 仍保留少量 discussion/background-ish claims（如 post hoc interpretation / exclusion-note类）。
2. exact rerun 虽绿色，但当前 head 仍更适合继续处于 `executing`，而不是直接推进 formal test 结论。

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
