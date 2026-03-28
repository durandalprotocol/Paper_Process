# Execute Report v3 — PRD Refactor Fresh Blocker Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v4.md`
- 计划意图类型：feature execute / fresh blocker-targeted pass / locked-scope Phase1 quality raise
- 文档更新项：无新的 P0 authority 文档正文改动；本次仅回写 execute artifacts 到当前 `card_dir`
- Schema 更新项：无新增 schema；沿用既有 canonical contracts
- 代码修改项：
  - `paper_claim_graph/phase0/sectioning.py`
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/extract_entities.py`
  - `paper_claim_graph/phase1/dedupe.py`
- 日志要求：继续依赖 `phase1:chunk_start` / `phase1:chunk_live` / `phase1:chunk` / `phase1:paper_extract` / `run:telemetry`
- 校验要求：真实 `phase0` 单篇、真实 `phase1` 单篇、真实 `phase0` 十篇、显式 timeout、全仓 commit
- 预期提交分组与关键回退点：见 `git-management-v4.md`

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv/Scripts/python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已重新读取：

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/git-management-v3.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v2.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- `human_input_doc/20260328-quality_/phase1_human_review.md`
- blocker baseline evidence under `runs/d4061fd9-...` and `runs/5e48a7a9-...`

结论：

- card 校验通过，且 `PLAN_LOCKED=true`
- git-management 已定义全仓 commit、提交模板、回退点
- replay 资产只用于 execute 高频回归，不替代 formal test
- 当前 fresh pass 只处理用户锁定的三类 Phase1 blockers

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 fresh pass 不改动 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` / `docs/*` 的 authority 正文
- 本次文档落地仅限当前 card 目录中的执行产物回写：`git-management-v4.md`、`execute-report-v3.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改；现行 authority 文档仍与 locked card 一致 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改；执行纪律不变 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改；显式 timeout / concurrency 规则保持有效 |
| docs/* 更新 | P0 | 完成 | 本次无 authority 文档变更；仅回写 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 仅复用既有 schema 契约 |
| 代码修改 | P1 | 完成 | 仅围绕三类锁定 gaps 做 Phase1/sectioning/entity/dedupe 调整 |

## 步骤 6：Schema 更新

- 本次 fresh pass **没有新增 schema 文件**。
- 继续使用既有 `phase0-text` / `phase0-visuals` / `phase1-extraction` / `run-manifest` 契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group I — Phase1 blocker-targeted code changes

- 修改：
  - `paper_claim_graph/phase0/sectioning.py`
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/extract_entities.py`
  - `paper_claim_graph/phase1/dedupe.py`
- 目的：
  1. 补 medication adherence 的细粒度统计结构化覆盖；
  2. 补 combined CVD + limitation/risk-of-bias/low-income/long-follow-up 覆盖；
  3. 清理 `usual care` / `RCT` / population / duplicate / direction / `OR` entity 问题。
- 最小相关真实回归：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id 383a3aa7-dd93-4275-a63c-fc25b1140764 --chunk-concurrency-limit-per-paper 2 --global-llm-call-limit 2 --phase1-timeout-sec 120`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -c "import json, pathlib; ... print({'claim_count': ..., 'entity_count': ..., 'has_rr_110': ..., 'has_or_037': ..., 'has_combined_rr_102': ..., 'has_low_income': ..., 'has_followup_limit': ...})"`
  - `".venv/Scripts/python.exe" -c "import json, pathlib; ... print({'old_claims': ..., 'new_claims': ..., 'old_entities': ..., 'new_entities': ..., 'new_has_med_detail_stats': ..., 'old_has_med_detail_stats': ..., 'new_has_combined_rr_102': ..., 'old_has_combined_rr_102': ..., 'new_has_low_income': ..., 'old_has_low_income': ..., 'new_has_rct_entity': ..., 'old_has_rct_entity': ..., 'new_has_usual_care_entity': ..., 'old_has_usual_care_entity': ..., 'new_has_or_metric_entity': ..., 'old_has_or_metric_entity': ...})"`
- 结果：pass；但单篇 Phase1 fresh run出现真实 timeout retry，导致 paper duration 超出 nominal `120 sec`，该项需留给 primary-agent 复审时注意。
- commit：`fe39baf` — `fix(prd-refactor): capture blocker evidence and cleaner phase1 structure`

## 步骤 8：接入日志

本次未新增日志代码，但真实运行已继续验证以下触点：

- `phase1:chunk_start`
- `phase1:chunk_live`
- `phase1:chunk`
- `phase1:paper_extract`
- `run:telemetry`

关键字段继续可见：`timeout_per_call_sec`、`retry_count_total`、`timeout_error_count`、`chunk_duration_ms_p95`、`artifact_path`、`invalid_run`、`gate_failures`。

## 步骤 9：接入 Schema 校验

- `phase0` 写盘继续通过 `phase0-text` / `phase0-visuals`
- `phase1` 写盘继续通过 `phase1-extraction`
- 本次未引入 schema 漂移

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v4.md`
- 已记录：fresh pass 的 card 校验、Group I commit、真实回归命令、当前异常说明与待写回 commit 说明

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v3.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `paper_claim_graph/phase1/dedupe.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v4.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v3.md`

### fresh pass 的关键证据

- blocker baseline `runs/5e48a7a9-...` 中缺失的 medication-adherence细粒度统计，已在 fresh target run `runs/383a3aa7-...` 中出现：`RR 1.10`、`RR 1.14`、`OR 0.43`、`OR 0.37`、`MD 0.54 to 1.50`、`RR 4.09`、`OR 0.34`、`12.0% (P = 0.02)`、`9.7% (P = 0.01)`、`18 RCTs`
- fresh target run 已新增 combined CVD claim（`RR 1.02`, `P = 0.87`）、low-income limitation、`>12 month` follow-up limitation
- entity list 已包含 `usual care` / `RCT`，且不再包含 `OR`

### 高频全仓 commit 摘要

- `fe39baf` — `fix(prd-refactor): capture blocker evidence and cleaner phase1 structure`
- 当前文件回写将作为下一次全仓 docs/artifact commit 提交

### 当前 blockers / 未完成项

1. fresh target Phase1 run 已补到 blocker 证据，但单篇真实运行仍出现 timeout retry，是否可接受需由 primary-agent 结合 checklist 与门槛再审。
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
