# Execute Report v5 — Phase0 Cleaning Quality Focused Execute Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v6.md`
- 计划意图类型：feature execute / focused Phase0 cleaning quality pass / target paper iterative proof + exact-args 3-paper rerun
- 文档更新项：仅回写当前 `card_dir` 执行产物 `git-management-v6.md`、`execute-report-v5.md`
- Schema 更新项：无新增 schema；沿用既有 canonical contracts
- 代码修改项：仅 `phase0/sectioning.py`、`phase0/tables.py`、`cli.py::_build_prepared_markdown`
- 日志要求：核对 `manifest.json` / `phase1/extraction.json` 中的 `invalid_run`、`gate_failures`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`
- 校验要求：用目标论文反复验证 cleaned-vs-baseline；确认 3-paper exact-args path 连续 3 次仍可完成
- 预期提交分组与关键回退点：本次代码提交为 `3b2b3da`; 当前 writeback artifacts 需作为本 pass 文档提交落盘

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已重新读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/git-management-v5.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v4.md`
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
- 本次 fresh pass 只做 Phase0 cleaning quality 修复与直接相关验证

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 focused pass **不改动** `README.md` / `AGENTS.md` / `ENVIRONMENT.md` / `docs/*` authority 正文
- 本次文档落地仅限当前 `card_dir` 执行产物：`git-management-v6.md`、`execute-report-v5.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改；现行 authority 文档仍与 locked card 一致 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改；执行纪律不变 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改；显式 timeout / concurrency 规则保持有效 |
| docs/* 更新 | P0 | 完成 | 本次仅回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 仅复用既有 schema 契约 |
| 代码修改 | P1 | 完成 | 只做 Phase0 cleaning / section routing / prepared assembly 相关最小改动 |

## 步骤 6：Schema 更新

- 本次 pass **没有新增 schema 文件**。
- 继续使用既有 `phase0-text` / `phase0-visuals` / `phase1-extraction` / `run-manifest` 契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group L/M/N — Phase0 cleaning / section routing / prepared assembly tightening

- 修改文件：
  - `paper_claim_graph/phase0/sectioning.py`
  - `paper_claim_graph/phase0/tables.py`
  - `paper_claim_graph/cli.py`
- 目的：
  1. 把 `Summary of findings`、`Results of the search`、appendix/study-characteristics/notes 类噪声路由出 canonical prepared flow；
  2. 去掉 section text 中残留的 raw `<table>` HTML 与 image placeholders；
  3. 让 `prepared.md` 聚焦真正结果叙事，而不是 duplicated table markup / study-characteristics appendix。
- 真实最小回归：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
  - `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"`
  - 目标论文 Phase0 迭代回归：`72c21ff8-7ec6-49c3-ba43-3acded51cef6`、`f9cebd57-2508-4a24-b871-eae0174ac1d2`、`202740a5-d2a0-4afb-a5c2-961525af2230`、`444a787e-0674-44c2-88da-99978dcd45e1`
  - 目标论文 Phase1 相关验证：`f9cebd57-2508-4a24-b871-eae0174ac1d2`（最好观察值），`444a787e-0674-44c2-88da-99978dcd45e1`（更干净 prepared，但有运行波动）
- 代码提交：
  - `3b2b3da` — `fix(prd-refactor): suppress phase0 study-characteristics noise`

### Group O/P — exact-args 3-paper repeated validation

- 真实入口验证：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file C:/Users/21983/AppData/Local/Temp/prd_refactor_three_papers.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`
  - 重复 3 次，run ids：`3f70cea9-e3bb-48b9-b870-b6e052ed64cc`、`7c04fcb3-d3fd-43c4-8ff5-1687e99dd027`、`059605c5-e5e3-4f1b-a624-22c90d17a16b`
- 结果：
  - 三次都 `invalid_run=false`、`gate_failures=[]`
  - 三次 manifest 均保留 `relation_count=3`、`cluster_count=2`、`controversy_count=0`
  - `017e...` 在 repeat 2 出现 `retry_count_total=5` / `timeout_error_count=5`，但无 skipped chunks；repeat 1 与 repeat 3 为零重试零超时
  - 误用 `C:\...` paper-ids 路径的第一次 `run-all` 命令失败且未产出 run；已立即改为 `C:/Users/...`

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

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v6.md`
- 已记录：card 校验、代码提交 `3b2b3da`、目标论文 cleaned-vs-baseline 证据、3 次 exact-args 3-paper run ids 与 retry/timeout 证据

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v5.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase0/tables.py`
- `paper_claim_graph/cli.py::_build_prepared_markdown`
- `docs/cards/2026-03-28-prd-refactor/git-management-v6.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v5.md`

### 单篇目标论文的关键 cleaned-vs-baseline 证据

- baseline `383a3aa7-...` 的 `prepared.md` 为 `278700` chars、`147` sections、`49` 个 raw HTML `<table><tr>` 泄漏、`47` 个 rendered table blocks、`6` 个 image placeholders；
- best current-head `444a787e-...` 的 `prepared.md` 为 `36113` chars、`25` sections、`0` raw HTML tables、`0` rendered table blocks、`0` image placeholders；
- `Summary of findings` / `Results of the search` / objective/outcome-definition / appendix-notes / study-characteristics 噪声不再主导 canonical prepared flow；
- best observed related downstream run `f9cebd57-...` 的 Phase1 在当前代码迭代中达到 `claim_count=27`、`timeout_error_count=0`、`retry_count_total=0`；更激进 cleaner prepared 的 `444a787e-...` Phase1 token 负载下降到 `prompt_tokens=60741`，但运行时波动仍存在。

### 高频全仓 commit 摘要

- 本次代码提交：`3b2b3da` — `fix(prd-refactor): suppress phase0 study-characteristics noise`

### 当前 blockers / 未完成项

1. 单篇 Phase0 cleaned output 已显著优于 baseline，但 `017e...` 的 Phase1 在 exact requested settings 下仍有间歇性 timeout-retry 波动；这仍需新的 fresh execute pass 继续压实。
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
