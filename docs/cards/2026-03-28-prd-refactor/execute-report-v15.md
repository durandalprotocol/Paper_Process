# Execute Report v15 — Phase2 semantic false-AGREE blocker fix pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v16.md`
- 计划意图类型：feature execute / fresh-session blocker fix for Phase2 degraded semantic mismatch (`860...` adherence vs `d9...` recurrent-stroke false `AGREE`)
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v16.md`、`execute-report-v15.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase2/relation_resolution.py`
- 日志要求：继续复核 `invalid_run`、`gate_failures`、`relation_counts`、`linked_relation_count`、`independent_only`
- 校验要求：compile smoke + offline proof against `26aae9f0...` + exact non-replay three-paper rerun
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
- `docs/cards/2026-03-28-prd-refactor/git-management-v15.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v14.md`
- `docs/cards/2026-03-28-prd-refactor/test-report-v4.md`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `README.md`
- `AGENTS.md`
- `ENVIRONMENT.md`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- blocker evidence from `runs/26aae9f0-0558-4598-920e-fcfaff352f1a/*`
- comparison evidence from `runs/18bc2eda-6f15-4cfb-93a1-440fad6ecec5/*`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- replay 资产只作 execute 边界参考；正式 acceptance 仍以 non-replay real rerun 为准
- 本次严格限制在 Phase2/Phase3 语义与直接相关 degraded fallback 逻辑范围内

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次不修改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v16.md`、`execute-report-v15.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | Phase2 degraded relation heuristic tightened with semantic-anchor gating |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 Phase2/Phase3 契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group Z — false `AGREE` / cluster semantic fix

- 修改文件：
  - `paper_claim_graph/phase2/relation_resolution.py`
- 目的：
  1. 消除 `860...:claim:001` 与 `d9...:claim:001` 之间由 theme-bucket 噪声产生的假 `AGREE`；
  2. 保留当前 Phase1 cleared state，不回退 `9e...` gate；
  3. 继续让 Phase3 严格跟随 Phase2 relation semantics。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- offline proof：
  - `".venv/Scripts/python.exe" -c "...resolve_cross_paper_relations/build_graph/build_confidence/build_clusters against runs/26aae9f0-0558-4598-920e-fcfaff352f1a..."`
- exact requested rerun：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- blocker baseline `26aae9f0-0558-4598-920e-fcfaff352f1a`：
  - `relation:002 = AGREE`
  - `860...:claim:001` 与 `d9...:claim:001` 被错误解释为共享 `weight_loss_effect`
  - `cluster_count=1`，并把这两个不相关 claims 聚到一起
- offline proof against the same artifacts after code patch：
  - `relation_counts={INDEPENDENT:3}`
  - `860... ↔ d9... relation = INDEPENDENT`
  - `cluster_count=0`
  - `independent_only=true`
- final exact rerun `ba725b70-cb61-4915-b695-557881ab2020`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `9e... claim_count=8`
  - `9e... skipped_chunk_ids=[]`
  - `860...:chunk:0007` 仍不在 `skipped_chunk_ids` 中
  - `relation_counts={INDEPENDENT:3}`
  - false `860... ↔ d9... AGREE` 已消失
  - `cluster_count=0`，不再生成该假 cluster

## 步骤 8：接入日志

本次未新增日志代码，但复核了以下 telemetry / artifact 字段仍可见且与修复点直接相关：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `graph/phase2/relations.json.summary.relation_counts`
- `graph/phase2/relations.json.items[*].explanation`
- `reports/phase3/clusters.json.summary.linked_relation_count`
- `reports/phase3/clusters.json.summary.independent_only`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- compile smoke 与最终 rerun 正常落盘 canonical outputs，说明现有契约仍闭合。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v16.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v15.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase2/relation_resolution.py::_heuristic_relation`
- `docs/cards/2026-03-28-prd-refactor/git-management-v16.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v15.md`

### 关键 evidence

- **before**：`runs/26aae9f0.../graph/phase2/relations.json` 将 `860...:claim:001` 与 `d9...:claim:001` 记为 `AGREE`，并错误声称共享 `weight_loss_effect` 主题；`runs/26aae9f0.../reports/phase3/clusters.json` 因此输出一个跨论文 cluster。
- **after**：offline proof 与 exact rerun `runs/ba725b70...` 都把该 pair 记为 `INDEPENDENT`，并明确说明 theme bucket 只是 heuristic match、缺少 shared drugs / salient tokens；`clusters.json` 变为 `cluster_count=0`。
- **scope control**：`9e...` Phase1 cleared state 保持：`claim_count=8`、`skipped_chunk_ids=[]`；`860...:chunk:0007` 仍未被 skip；Phase3 继续在 all-`INDEPENDENT` 输入下保持无 fake cluster。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖当前 Phase2 semantic fix 与当前 execute artifacts。

### 当前 blockers / 未完成项

1. 当前 primary-agent 指出的 false `AGREE` / false cluster blocker 已被实跑消除。
2. 本 pass 只完成 execute 期 blocker 修复，不等同 formal test / release gate 结论。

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
