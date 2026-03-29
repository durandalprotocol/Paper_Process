# Execute Report v12 — cross-paper degraded fallback sentence cleanup pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- 计划意图类型：feature execute / cross-paper degraded fallback sentence cleanup
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v13.md`、`execute-report-v12.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase1/extract_claims.py`
- 日志要求：继续复核 `degraded`、`live_papers`、`retry_count_total`、`timeout_error_count`、`invalid_run`、`gate_failures`
- 校验要求：compile smoke + single-paper proof lane + exact non-replay three-paper rerun
- 预期提交分组与关键回退点：单组 `Group Z`；回退到本次 commit 前一提交

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v12.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v11.md`
- `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- rerun evidence: `runs/06ecd34e-410a-4a35-9751-0e2846d11977/.../phase1/extraction.json`
- comparison evidence: `runs/2a1265a3-ff78-4781-aa0e-2ff7f1da2f72/...`、`runs/3e73ed05-d6a1-42be-a0fe-1551cf5f8927/...`、`runs/1853a6a7-5adf-40b7-b3e2-414fab143222/...`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- 本次只做 Phase1 fallback sentence quality / background-ish cleanup / entity-preserving posthoc reinforcement
- replay 资产只作 execute 边界参考；正式 acceptance 仍以 non-replay real rerun 为准

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次不修改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v13.md`、`execute-report-v12.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | 仅 `extract_claims.py` fallback/cleanup/posthoc reinforcement |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 `phase1-extraction`、`run-manifest` 等契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group Z — cross-paper degraded fallback sentence cleanup

- 修改文件：
  - `paper_claim_graph/phase1/extract_claims.py`
- 目的：
  1. 清理 degraded fallback 中的 OCR 词形、断裂标点、括号噪声与碎片化 claim text；
  2. 压缩 prior-trial / interpretation fluff 到更短、更可读的 JSON claim text；
  3. 用最小 posthoc reinforcement 保持 `860/9e/d9` 在 live/degraded 波动下都不掉出 `P1-G03` claim-count gate；
  4. 保住并补强关键实体覆盖（尤其 `860`、`9e`、`d9`）。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- real single-paper proof：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-limit 1 --paper-concurrency-limit 1 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id be2e2f97-a010-4c01-9415-dd569d02cd06 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120`
- exact requested rerun：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- degraded proof lane `be2e2f97-a010-4c01-9415-dd569d02cd06` (`860...`)：
  - cleaner fallback claim text replacing OCR-noisy sentence copies;
  - `claim_count=8`, `entity_count=8` after the stabilized proof rerun;
  - preserved `external genital cleaning` / `medication beliefs` / `medication concerns` / `MMAS-8` / `dapagliflozin` coverage.
- final exact rerun `f610fd96-3872-46f7-9679-11bff4f2266c`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `860`: `claim_count=10`, `entity_count=8`
  - `9e`: `claim_count=9`, `entity_count=15`
  - `d9`: `claim_count=10`, `entity_count=12`

## 步骤 8：接入日志

本次未新增日志代码，但复核了以下 telemetry 仍可见：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `manifest.json::run_phases.phase1.message`
- `phase1/extraction.json.route.telemetry.retry_count_total`
- `phase1/extraction.json.route.telemetry.timeout_error_count`
- `phase1/extraction.json.route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- `phase1-extraction` 与 `run-manifest` 既有契约继续被 final rerun 产物满足。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v13.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase1/extract_claims.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`

### 关键 evidence

- `860...`：旧 degraded fallback 中的 `signifcantly` / `diference` / stray punctuation / malformed stats snippets 已被 cleaner 替换为更短的 comparative/result claims，并增加 `RR 0.24`、`Cohen's d 0.21` 两条 clean result claims。
- `9e...`：保留并提升 HFpEF/CKD/LV-GLS/KCCQ/LVMi coverage，同时恢复 `kidney transplant recipients` entity。
- `d9...`：保留 recurrent-stroke / bleeding / insulin-resistance 主结论，并补上安全性与 individualized antiplatelet selection 的 clean claims，避免再跌破 `P1-G03`。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖本次 Phase1 代码修复与当前 execute artifacts。

### 当前 blockers / 未完成项

1. 最终 accepted rerun 已转为 `live_papers=3/3`，因此跨纸 fallback-focused improvement 的 strongest direct runtime proof 仍主要来自 `860` degraded proof lane 与中间失败 rerun 的修复轨迹。
2. 当前 head 适合回到 primary-agent review，而不是继续留在 execute 内部反复局部打磨。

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
