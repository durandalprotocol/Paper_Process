# Execute Report v2 — PRD Refactor Blocker-Focused Pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v3.md`
- 计划意图类型：feature execute / locked PRD refactor / blocker-focused continuation
- 文档更新项：本次不再改动 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` / `docs/*` 主体；新增并纳入 `phase1` 人审 authority docs，且把 checklist 通过线统一到 `22 / 25`
- Schema 更新项：本次无需新增 schema 文件；沿用已落地 canonical schema 契约
- 代码修改项：`paper_claim_graph/phase0/sectioning.py`、`paper_claim_graph/phase0/chunking.py`、`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/phase1/extract_entities.py`
- 日志要求：保留 phase0/phase1 的 timeout、concurrency、retry、invalid-run、artifact-path telemetry
- 校验要求：真实 `phase0` 单篇 / 10篇、真实 `phase1` 单篇、显式 timeout、全仓 commit 节奏
- 预期提交分组与关键回退点：见 `git-management-v3.md`

## 步骤 2：确认虚拟环境

- 工作目录：`/e/Workspace/LLM_process`
- `.venv\Scripts\python.exe`：已找到
- `VIRTUAL_ENV=`（未预激活；真实命令显式调用 `.venv\Scripts\python.exe`）

## 步骤 3：确认 validation-targets / git-management / replay 资产 / regression profile / 数据来源卡

已读取：

- `artifacts/validation-targets.json`
- `git-management-v2.md`
- `replay-plan-v1.md`
- `replay-sources-v1.md`
- `replay-report-v1.md`
- `artifacts/regression-profile.json`

结论：

- git-management 已定义提交分组、全仓提交、提交模板与回退点
- replay 来源真实，且仅用于 execute 高频快回归
- formal-test-only 边界明确
- 当前 focused pass 继续沿用这些资产做真实回归，而不是把 replay 当最终证明

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次 focused pass 未再改动主 P0 authority docs；前序 authority reset 仍有效。
- 本次新增的人审 authority 文档：
  - `human_input_doc/20260328-quality_/phase1_human_review.md`
  - `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- 其中 checklist 已与用户覆盖规则对齐为 `>= 22 / 25`。

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增改动；现行 authority 文档仍与 locked card 一致 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增改动；执行纪律未变化 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增改动；显式 timeout / concurrency 规则保持有效 |
| docs/* 更新 | P0 | 完成 | 本次无需新增改动；`docs/validation.md` 仍覆盖 execute/test 边界 |
| Schema 更新 | P1 | 完成（本次无新增） | 本次 focused pass 不改 schema 文件 |
| 代码修改 | P1 | 完成 | 修复 phase0 gate blocker，并把 phase1 抽取拉回 outcome/stat/entity 方向 |

## 步骤 6：Schema 更新

- 本次 focused pass **无需新增 schema**。
- 现有 `phase0-text` / `phase0-visuals` / `phase1-extraction` / `run-manifest` 等 schema 契约继续复用。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group G — Phase0 blocker hardening

- 修改：`paper_claim_graph/phase0/chunking.py`、`paper_claim_graph/phase0/sectioning.py`
- 目的：去掉 title-like / declarations / consent / publisher-note 一类短 metadata chunk，恢复真实 10-paper `P0-G05` 通过路径
- 相关 authority 文档：加入 `phase1` 人审 authority docs，并把 checklist 通过线统一到 `22 / 25`
- 最小相关真实回归：
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 8600173d-3f5a-454b-8a18-1616e2f83a74 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
- 结果：pass；10-paper blocker run 从 `75a323...` 的 `invalid_run=true / gate_failures=['P0-G05']` 收窄为 fresh runs `6fc96d5b-...` / `555783aa-...` 的 `invalid_run=false`
- commit：`73960b0`

### Group H — Phase1 outcome/stat/entity quality improvement

- 修改：
  - `paper_claim_graph/phase0/sectioning.py`
  - `paper_claim_graph/phase1/extract_claims.py`
  - `paper_claim_graph/phase1/extract_entities.py`
- 目的：
  - 把 outcome headings 提升为 results-facing sections，避免只抓到摘要/元信息；
  - 扩大统计字段识别；
  - 拒绝 `summary of findings` / search-result metadata 噪声；
  - 从 claims / quotes 中抽出 intervention / outcome / population 实体。
- 最小相关真实回归：
  - `.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 5e48a7a9-3f0a-44b6-87e3-0e745acdfc65 --chunk-concurrency-limit-per-paper 2 --global-llm-call-limit 2 --phase1-timeout-sec 120`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 10 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
- 结果：pass；目标样本 extraction 从旧 baseline `claim_count=14, entity_count=2, degraded_ratio≈0.36` 提升到 fresh run `claim_count=19, entity_count=11, degraded_ratio=0.0, with_stats_count=13`
- commit：`de02021`

## 步骤 8：接入日志

本次依赖并验证的日志触点：

- `phase0:paragraph_clean`
- `phase0:visual_extract`
- `phase0:assemble_prepared`
- `phase1:chunk_start`
- `phase1:chunk_live`
- `phase1:chunk`
- `phase1:paper_extract`
- `run:telemetry`

关键字段：`timeout_sec`、`chunk_concurrency_limit_per_paper`、`global_llm_call_limit`、`invalid_run`、`blocked_after_phase`、`gate_failures`、`artifact_path`。

## 步骤 9：接入 Schema 校验

- `phase0` 写盘继续通过 `phase0-text` / `phase0-visuals` / `prepared.md` 校验
- `phase1` 写盘继续通过 `phase1-extraction` 校验
- 本次 focused pass 未引入 schema 漂移

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v3.md`
- 已补齐：`314df35` 之后的实际 execute commits（`bd4310f`、`73960b0`、`de02021`）
- 已记录：当前 10-paper `P0-G05` 状态、目标 phase1 样本的真实改进证据、当前 remaining blocker

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v2.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase0/chunking.py`
- `paper_claim_graph/phase0/sectioning.py`
- `paper_claim_graph/phase1/extract_claims.py`
- `paper_claim_graph/phase1/extract_entities.py`
- `human_input_doc/20260328-quality_/phase1_human_review.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- `docs/cards/2026-03-28-prd-refactor/git-management-v3.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v2.md`

### 高频全仓 commit 摘要

- `73960b0` — `fix(prd-refactor): harden phase0 section filtering and add phase1 review authority docs`
- `de02021` — `fix(prd-refactor): widen phase1 extraction toward outcome-level stats and entities`

### 当前 blockers / 未完成项

1. 原始 10-paper `P0-G05` 已不再复现；该 blocker 已从 execute 最高优先级中移除。
2. 目标 phase1 人审质量已明显改善，但 **尚未由 formal test / primary-agent 审核给出正式 `>= 22 / 25` 判定**。
3. replay 仍只可作 execute 快回归；正式测试仍需非 replay 真实数据。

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
