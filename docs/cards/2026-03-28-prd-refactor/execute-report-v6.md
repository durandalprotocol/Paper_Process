# Execute Report v6 — Phase0 Residue Cleanup Execute Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v7.md`
- 计划意图类型：feature execute / fresh focused Phase0 residue cleanup pass
- 文档更新项：仅回写当前 `card_dir` 执行产物 `git-management-v7.md`、`execute-report-v6.md`
- Schema 更新项：无新增 schema
- 代码修改项：`paper_claim_graph/phase0/sectioning.py`、`paper_claim_graph/cli.py`
- 日志要求：核对 `manifest.json` / `phase1/extraction.json` 中 `invalid_run`、`gate_failures`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`
- 校验要求：目标论文单篇实跑 + exact-args 3-paper 重复验证
- 预期提交分组与关键回退点：代码提交 `b479a2b`；当前 writeback artifacts 需作为本 pass 文档提交落盘

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已重新读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v6.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v5.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- `human_input_doc/20260328-quality_/phase1_human_review.md`

结论：

- card 校验通过，且 `PLAN_LOCKED=true`
- git-management 已定义全仓 commit、提交模板、回退点
- replay 资产只用于 execute 高频回归，不替代 formal test
- 本次 fresh pass 只做 Phase0 residue cleanup 与直接相关验证

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 focused pass **不改动** `README.md` / `AGENTS.md` / `ENVIRONMENT.md` / `docs/*` authority 正文
- 本次文档落地仅限当前 `card_dir` 执行产物：`git-management-v7.md`、`execute-report-v6.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 本次仅回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 仅复用既有 schema 契约 |
| 代码修改 | P1 | 完成 | 仅做 Phase0 section routing / residue suppression / coverage accounting 最小改动 |

## 步骤 6：Schema 更新

- 本次 pass **没有新增 schema 文件**。
- 继续使用既有 `phase0-text` / `phase0-visuals` / `phase1-extraction` / `run-manifest` 契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group Q/R — Phase0 residue routing + coverage accounting

- 修改文件：
  - `paper_claim_graph/phase0/sectioning.py`
  - `paper_claim_graph/cli.py`
- 目的：
  1. 把 plain-language duplicate `Main results` / duplicate discussion-summary heading 路由出 priority canonical flow；
  2. 把空容器 heading 从 priority residue 中剔除；
  3. 让 merged short sections 在 phase0 gate metrics 中被正确计为 covered。
- 真实最小回归：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
  - `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"`
  - 目标论文单篇 phase0：`3b8eaed0-f40f-4393-951c-3ab3d886238a`、`db643ba7-6c8f-464f-b96f-bc0bb97e8732`
  - 目标论文单篇 phase1（8/32 settings）：`3b8eaed0-f40f-4393-951c-3ab3d886238a`、`db643ba7-6c8f-464f-b96f-bc0bb97e8732`
- 代码提交：
  - `b479a2b` — `fix(prd-refactor): demote phase0 duplicate summary residue`

### Group S/T — exact-args 3-paper repeated validation

- 真实入口验证：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:/Users/21983/AppData/Local/Temp/prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128``
  - 重复 3 次，run ids：`7afd813b-2fb7-4070-8f82-18ae12db5edb`、`5994da25-2e5f-4f6d-a09b-36a502ee1282`、`ccf033ad-47ed-4e4d-82b1-037c8abe70aa`
- 结果：
  - 三次都 `invalid_run=false`、`gate_failures=[]`
  - `017e...` 三次均为 `retry_count_total=0`、`timeout_error_count=0`、`skipped_chunk_ids=[]`
  - `017e...` claim counts 分别为 `28 / 25 / 26`
  - 新 current head 已去掉前一版 exact-args repeats 中出现的 `5` 次 retry / `5` 次 timeout 波动

## 步骤 8：接入日志

本次未新增日志代码，但 fresh runs 已验证以下 telemetry 触点仍可见：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `manifest.json::telemetry.llm_stats.retried`
- `papers/*/phase1/extraction.json::route.telemetry.retry_count_total`
- `papers/*/phase1/extraction.json::route.telemetry.timeout_error_count`
- `papers/*/phase1/extraction.json::route.skipped_chunk_ids`

## 步骤 9：接入 Schema 校验

- `compileall` 通过，说明导入面保持闭环
- `validators.list_schemas()` 通过，说明 schema registry 仍可枚举
- fresh `text.json` / `visuals.json` / `prepared.md` / `extraction.json` / `manifest.json` 仍按既有 schema-contract 落盘并可读取

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v7.md`
- 已记录：card 校验、代码提交 `b479a2b`、目标论文 residue diagnosis、单篇 proof run ids、3 次 exact-args 3-paper run ids 与 zero-retry evidence

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v6.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/cli.py::_phase0_coverage_metrics`
- `docs/cards/2026-03-28-prd-refactor/git-management-v7.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v6.md`

### 关键 evidence

- `017e...` 的 `prepared.md` 从 `36113` chars 降到 `29308` chars
- phase0 priority headings 从 `33` 降到 `24`，且 `uncovered_priority_headings` 从 `7` 降到 `[]`
- phase1 top-12 priority chunk selection 不再包含 plain-language duplicate `Main results` 与 duplicate `Summary of main results`
- 单篇 best current-head run `db643ba7-...` 在目标 8/32 settings 下达到 `claim_count=27`、`retry_count_total=0`、`timeout_error_count=0`
- exact-args 3-paper repeats `7afd813b-...` / `5994da25-...` / `ccf033ad-...` 全部保持 `invalid_run=false`、`gate_failures=[]`、`retry_count_total=0`、`timeout_error_count=0`

### 高频全仓 commit 摘要

- 本次代码提交：`b479a2b` — `fix(prd-refactor): demote phase0 duplicate summary residue`

### 当前 blockers / 未完成项

1. 017e exact-args 3-paper retry/timeout 波动已被本 pass 清零，但 claim_count 仍在 `25-28` 范围内波动，formal judgement 仍需 primary-agent 复核。
2. 本次 execute 不推进 phase；是否继续 fresh pass 或转 primary-agent review 仍由主 agent 决定。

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
