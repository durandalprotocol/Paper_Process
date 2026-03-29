# Execute Report v14 — 9e4e43f4 Phase1 P1-G03 blocker fix pass

## 步骤 1：确认收到的计划、phase、card 与 git 管理卡

- 当前 phase：`executing`
- card 路径：`docs/cards/2026-03-28-prd-refactor/card-v2.md`
- card 主题与版本：`PRD Refactor Formal Card v2`
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v15.md`
- 计划意图类型：feature execute / fresh-session blocker fix for `9e4e43f4...` Phase1 `P1-G03`
- 文档更新项：回写当前 `card_dir` 执行产物 `git-management-v15.md`、`execute-report-v14.md`
- Schema 更新项：无
- 代码修改项：`paper_claim_graph/phase1/extract_claims.py`
- 日志要求：继续复核 `invalid_run`、`gate_failures`、`priority_chunk_count`、`skipped_chunk_ids`、`quality_flags`、`relation_counts`、`independent_only`
- 校验要求：compile smoke + single-paper `9e...` phase0/phase1 + exact non-replay three-paper rerun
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
- `docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`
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
- blocker evidence from `runs/dc970daf-062a-4b85-89e6-70f062ecd279/*`
- comparison evidence from `runs/18bc2eda-6f15-4cfb-93a1-440fad6ecec5/*` and `runs/3e73ed05-d6a1-42be-a0fe-1551cf5f8927/*`

结论：

- 锁定 card 合法且 `PLAN_LOCKED=true`
- replay 资产只作 execute 边界参考；正式 acceptance 仍以 non-replay real rerun 为准
- 本次严格限制在 Phase1 抽取与直接相关 gate 质量范围内

## 步骤 4：README.md / AGENTS.md / ENVIRONMENT.md / docs（文档优先）

- 本次不修改 `README.md` / `AGENTS.md` / `ENVIRONMENT.md` authority 正文
- 本次 docs 更新仅限当前 card 目录执行产物：`git-management-v15.md`、`execute-report-v14.md`

## 步骤 5：文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | 本次无需新增修改 |
| AGENTS.md 更新 | P0 | 完成 | 本次无需新增修改 |
| ENVIRONMENT.md 更新 | P0 | 完成 | 本次无需新增修改 |
| docs/* 更新 | P0 | 完成 | 回写当前 card 目录执行产物 |
| Schema 更新 | P1 | 完成（本次无新增） | 无 schema 变更 |
| 代码修改 | P1 | 完成 | `9e...` claim coverage + priority narrowing + combined-heuristic suppression |

## 步骤 6：Schema 更新

- 本次没有新增 schema 文件。
- 继续沿用既有 Phase1/Phase2/Phase3 契约。

## 步骤 7：小步修改 -> 最小相关回归 -> 全仓 commit

### Group Z — `9e...` Phase1 blocker fix

- 修改文件：
  - `paper_claim_graph/phase1/extract_claims.py`
- 目的：
  1. 让 `9e...` 从当前 `P1-G03` 边缘值上方恢复到通过线；
  2. 保留现有高价值实体覆盖；
  3. 去掉该设计/方案论文中无效 priority chunks 的跳过噪声；
  4. 避免引入 broad combined heuristic claim 造成跨论文语义漂移。

最小相关验证：

- compile smoke：
  - `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py`
- real single-paper proof：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826 --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128`
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli phase1 --run-id ad4a99af-c422-42d1-930b-6574c1e7ceec --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120`
- exact requested rerun：
  - `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128`

### 核心结果

- failed formal baseline `dc970daf-062a-4b85-89e6-70f062ecd279` (`9e...`)：
  - `claim_count=7`
  - `priority_chunk_count=7`
  - `skipped_chunk_ids=[0001,0016,0017,0022]`
  - `quality_flags=['insufficient_claims','chunk_skipped']`
- single-paper proof `ad4a99af-c422-42d1-930b-6574c1e7ceec` (`9e...`)：
  - `claim_count=8`
  - `entity_count=14`
  - `priority_chunk_count=2`
  - `skipped_chunk_ids=[]`
  - `quality_flags=[]`
  - 新增有效 claim：`Evidence on post-transplant LVMi change remains limited by methodological weaknesses in the included studies.`
- final exact rerun `26aae9f0-0558-4598-920e-fcfaff352f1a`：
  - `invalid_run=false`
  - `gate_failures=[]`
  - `9e... claim_count=8`
  - `9e... skipped_chunk_ids=[]`
  - `860...:chunk:0007` 仍不在 `skipped_chunk_ids` 中

## 步骤 8：接入日志

本次未新增日志代码，但复核了以下 telemetry / artifact 字段仍可见且与修复点直接相关：

- `manifest.json::invalid_run`
- `manifest.json::gate_failures`
- `phase1/extraction.json.summary.claim_count`
- `phase1/extraction.json.summary.priority_chunk_count`
- `phase1/extraction.json.route.skipped_chunk_ids`
- `phase1/extraction.json.route.quality_flags`
- `graph/phase2/relations.json.summary.relation_counts`
- `reports/phase3/clusters.json.summary.independent_only`

## 步骤 9：接入 Schema 校验

- 本次未新增 validator 逻辑。
- compile smoke 与最终 rerun 正常落盘 canonical outputs，说明现有契约仍闭合。

## 步骤 10：更新 git-management

- 已写入：`docs/cards/2026-03-28-prd-refactor/git-management-v15.md`

## 步骤 11：回写 execute-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/execute-report-v14.md`

## 步骤 12：执行结论

### card 校验

通过。

### 实际修改文件 / 函数

- `paper_claim_graph/phase1/extract_claims.py`
- `docs/cards/2026-03-28-prd-refactor/git-management-v15.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v14.md`

### 关键 evidence

- **blocker before**：`runs/dc970daf.../papers/9e.../phase1/extraction.json` 只有 `7` 条 claims，并带 `insufficient_claims` + `chunk_skipped`。
- **blocker after**：`runs/ad4a99af.../papers/9e.../phase1/extraction.json` 与 exact rerun `runs/26aae9f0...` 均达到 `8` 条 claims，且 `skipped_chunk_ids=[]`、`quality_flags=[]`。
- **scope control**：新增的是来自现有 LVMi meta-analysis 句子的 limitation claim，不是 objective/protocol sentence；PRESERVED-HF broad combined sentence 被压制为单独的 `6MWT` / `KCCQ` claims，避免引入 synthetic merged claim。

### 高频全仓 commit 摘要

- 本 pass 需要一次全仓 commit，覆盖当前代码修复、当前 execute artifacts，以及已存在但未提交的 `test-report-v4.md`。

### 当前 blockers / 未完成项

1. 当前 active blocker `9e...` `P1-G03` 已被实跑修复。
2. exact rerun 仍与 accepted execute proof `18bc2eda...` 存在 Phase2 relation-output 差异（当前为 `INDEPENDENT:2, AGREE:1`）；本 pass 未修改 Phase2/Phase3 代码，是否继续追该差异需 primary-agent 判定。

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
