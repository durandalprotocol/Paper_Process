# Test Report v2 — Non-Replay Three-Paper Re-Verification Pass

## 步骤 1：确认收到的执行报告、phase、card 与 git 管理卡

- 当前 phase：`testing`
- 当前 control-plane：`workflow=feature_change`、`phase=testing`、`card_dir=docs/cards/2026-03-28-prd-refactor`、`card_path=docs/cards/2026-03-28-prd-refactor/card-v2.md`、`plan_locked=true`、`replay_locked=true`
- card 路径与版本：`docs/cards/2026-03-28-prd-refactor/card-v2.md`（latest card，`PLAN_LOCKED=true`）
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- execute-report 路径与版本：`docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`
- latest execute pass 代码修改文件：`paper_claim_graph/phase1/extract_claims.py`、`paper_claim_graph/cli.py`
- latest execute pass 文档/产物修改文件：`docs/cards/2026-03-28-prd-refactor/git-management-v9.md`、`docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`
- latest execute pass 修改函数意图：收窄 `P1-G06` 的 meaningful rejected-items 统计口径，避免纯 `background_low_salience` / `too_short` 被错误放大为 blocker
- 日志接入确认：`manifest.json` / `logs/*/index.json` / `phase1/extraction.json.route.telemetry` 中可见 `invalid_run`、`gate_failures`、`retry_count_total`、`timeout_error_count`、`skipped_chunk_ids`
- Schema 校验接入确认：`validators.list_schemas()` 可枚举当前 schema；`validators.validate_file()` 与 `validators.validate_prepared_markdown()` 可校验本次 formal test 产物
- execute 阶段提交分组与关键回退点：latest execute 为单组 `Group V`；回退说明写在 `git-management-v9.md`，回退目标为该 pass 创建的 code/docs commit（文件中未写 commit hash，仅写回退语义）

### card 校验结果

| 校验项 | 结果 | 说明 |
|---|---|---|
| card 存在 | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` 存在 |
| card 为最新版本 | pass | 当前 card 目录最新版本仍为 `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §12-13 明确为 `true` |
| `artifacts/validation-targets.json` 存在 | pass | 已读取并与当前 locked card 绑定 |

## 步骤 2：确认虚拟环境

实际执行命令：

```bash
pwd && ls -l ".venv/Scripts/python.exe" && ".venv/Scripts/python.exe" --version && python --version
```

结果：

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe`：存在
- `.venv/Scripts/python.exe --version`：`Python 3.11.14`
- `python --version`：`Python 3.11.14`

## 步骤 3：读取 validation-targets / git-management 并识别真实数据来源

### 已读取文件

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/git-management-v9.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v8.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/test-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json`
- `human_input_doc/architecturePRD.md`
- `human_input_doc/20260328-quality_/20260328-quality.md`
- `human_input_doc/20260328-quality_/phase1_human_review_checklist_v1.md`
- `README.md`
- `AGENTS.md`
- `ENVIRONMENT.md`
- `docs/validation.md`
- `docs/workflows.md`
- `docs/troubleshooting.md`
- `validators.py`
- `runs/030dbfb2-3706-4491-a5a3-94a16b1fbdb9/manifest.json`
- `runs/0eaea930-1c5b-469e-8760-84f883e2d5f3/manifest.json`
- `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/manifest.json`
- `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/paper-manifest.json`
- `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/logs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/index.json`
- `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/papers/8600173d-3f5a-454b-8a18-1616e2f83a74/phase1/extraction.json`
- `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/papers/9e4e43f4-9eb4-4a00-b531-bce32dac7826/phase1/extraction.json`
- `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/papers/d9d50700-a37f-4efe-857a-06d0ef06ca1c/phase1/extraction.json`

### 数据来源策略

| 类别 | 本次测试采用 | 说明 |
|---|---|---|
| 非 replay 真实输入 | `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74/*`、`paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826/*`、`paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/*` | 来自 `non-replay-three-paper-test-input-v1.json`，不属于 replay profile 中登记的 replay source sets |
| 配置来源 | repo credentials + runtime provider config | `provider-summary` 显示 `L1/L2/OCR/EMBEDDING` 均 `live_ready=true` |
| 本次 formal run 输出 | `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/*` | 当前 fresh-session formal test 新产物 |
| 当前 head 对照参考 | `runs/030dbfb2-3706-4491-a5a3-94a16b1fbdb9/manifest.json`、`runs/0eaea930-1c5b-469e-8760-84f883e2d5f3/manifest.json` | 仅用于对照 blocker 清除与 execute proof，不作为本次 formal test 直接证据 |
| 明确排除 | replay assets / replay historical runs / legacy `paper-assets/*/claims/claims.json` | 只作边界参考，不作 formal verdict |

## 步骤 4 前补充：确认 replay 边界

1. replay 结果不作为最终测试结论。
2. 本次正式测试使用的是 **非 replay** 真实三篇输入：`8600173d-3f5a-454b-8a18-1616e2f83a74`、`9e4e43f4-9eb4-4a00-b531-bce32dac7826`、`d9d50700-a37f-4efe-857a-06d0ef06ca1c`。
3. execute proof run `0eaea930-1c5b-469e-8760-84f883e2d5f3` 与 blocker single-paper run `030dbfb2-3706-4491-a5a3-94a16b1fbdb9` 只用于对照当前 head 是否保持绿色，不继承其 formal test 结论。

## 步骤 4：生成真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|---|---|---|---|
| 最小可运行 | `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | `README.md` / `ENVIRONMENT.md` / locked card | 编译 smoke 通过 |
| Schema 枚举 | `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | `ENVIRONMENT.md` / `docs/validation.md` / locked card | schema registry 可枚举 |
| Provider surface | `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | `README.md` / `ENVIRONMENT.md` / locked card | L1/L2/OCR/EMBEDDING 摘要可见且脱敏 |
| 主流程验证 | `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | locked card / execute-report / validation-targets / non-replay real inputs | former blocker paper 与三篇 non-replay path 在当前 head 上保持绿色 |
| Schema 产物验证 | `".venv/Scripts/python.exe" -c "import json; from pathlib import Path; import validators; ..."` | 本次 formal run 产物 | manifest / phase0 / prepared / phase1 / phase2 / phase3 产物 schema-valid |
| 日志验证 | `grep(index.json)` on current run log index | 本次 formal run 日志 | timeout / concurrency / provider_tier / artifact_path / phase events 可定位 |

## 步骤 5：执行真实程序命令测试

### 5.1 真实命令测试结果表

| 命令 | 结果 | run_id | 关键输出 / 结论 |
|---|---|---|---|
| `pwd && ls -l ".venv/Scripts/python.exe" && ".venv/Scripts/python.exe" --version && python --version` | pass | - | 工作目录正确，`.venv` 存在，Python 为 `3.11.14` |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | - | 编译 smoke 通过 |
| `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | pass | - | 输出 21 个 schema 名称 |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | pass | - | `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa` | `invalid_run=false`、`gate_failures=[]`、`phase1.papers_failed_gate=0`、`relation_count=3`、`cluster_count=1`、`llm_stats.failed=0` |

### 5.2 当前 run 的 paper-level 结论

| paper_id | phase1 gate | claim_count | evidence_count | entity_count | skipped_chunk_ids | retry_count_total | timeout_error_count | reference_loop_closed | 结论 |
|---|---|---:|---:|---:|---|---:|---:|---|---|
| `8600173d-3f5a-454b-8a18-1616e2f83a74` | pass | `15` | `15` | `4` | 非空（存在一条 skip） | `0` | `0` | `true` | 绿色 |
| `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | pass | `9` | `9` | `5` | `['9e4e43f4-9eb4-4a00-b531-bce32dac7826:chunk:0022']` | `0` | `0` | `true` | former blocker 在当前 fresh formal run 上继续绿色 |
| `d9d50700-a37f-4efe-857a-06d0ef06ca1c` | pass | `12` | `12` | `6` | `[]` | `0` | `0` | `true` | 绿色 |

说明：`8600173d...` 的 `extraction.json` 存在 `skipped_chunk_ids`，但本次通过 grep/read 只确认“非空”；该 paper 未触发 gate failure，formal blocker 目标也不在此纸。

### 5.3 当前 formal run 与 execute proof run 对照

| 项目 | execute proof run `0eaea930-1c5b-469e-8760-84f883e2d5f3` | current formal run `2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa` | 结论 |
|---|---|---|---|
| whole-run `invalid_run` | `false` | `false` | 当前 head 保持绿色 |
| whole-run `gate_failures` | `[]` | `[]` | 当前 head 保持绿色 |
| `phase1.papers_failed_gate` | `0` | `0` | former blocker 未回退 |
| blocker paper `9e4e43f4...` claim/entity | `10 / 4` | `9 / 5` | 绿色保持，但存在 run-to-run 漂移 |
| third paper `d9d50700...` claim/entity | `14 / 9` | `12 / 6` | 绿色保持，但存在 run-to-run 漂移 |
| phase2 `relation_count` | `3` | `3` | 稳定 |
| phase3 `cluster_count` | `2` | `1` | 绿色保持，但输出规模存在差异 |

## 步骤 6：Schema 校验测试

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "import json; from pathlib import Path; import validators; run=Path('runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa'); results={}; results['run_manifest']=validators.validate_file(run/'manifest.json','run-manifest',strict=True); results['paper_manifest']=validators.validate_file(run/'paper-manifest.json','paper-manifest',strict=True); paper_ids=['8600173d-3f5a-454b-8a18-1616e2f83a74','9e4e43f4-9eb4-4a00-b531-bce32dac7826','d9d50700-a37f-4efe-857a-06d0ef06ca1c']; paper_results={};
for pid in paper_ids:
 p=run/'papers'/pid; paper_results[pid]={'phase0_text':validators.validate_file(p/'phase0'/'text.json','phase0-text',strict=True),'phase0_visuals':validators.validate_file(p/'phase0'/'visuals.json','phase0-visuals',strict=True),'prepared_md':validators.validate_prepared_markdown((p/'phase0'/'prepared.md').read_text(encoding='utf-8'),'strict'==False),'phase1_extraction':validators.validate_file(p/'phase1'/'extraction.json','phase1-extraction',strict=True)};
results['papers']=paper_results; results['phase2_graph']=validators.validate_file(run/'graph'/'phase2'/'graph.json','phase2-graph',strict=True); results['phase2_relations']=validators.validate_file(run/'graph'/'phase2'/'relations.json','phase2-relations',strict=True); results['phase2_confidence']=validators.validate_file(run/'graph'/'phase2'/'confidence.json','phase2-confidence',strict=True); results['phase3_clusters']=validators.validate_file(run/'reports'/'phase3'/'clusters.json','phase3-clusters',strict=True); results['phase3_matrix']=validators.validate_file(run/'reports'/'phase3'/'matrix.json','phase3-matrix',strict=True); results['phase3_report']=validators.validate_file(run/'reports'/'phase3'/'controversy-report.json','phase3-report',strict=True); print(json.dumps(results, ensure_ascii=False, indent=2))"
```

| 校验对象 | 命令 / 方法 | 结果 | 说明 |
|---|---|---|---|
| schema registry | `validators.list_schemas()` | pass | 21 个 schema 可枚举 |
| run manifest | `validators.validate_file(..., 'run-manifest', strict=True)` | pass | `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/manifest.json` 有效 |
| paper manifest | `validators.validate_file(..., 'paper-manifest', strict=True)` | pass | `paper-manifest.json` 有效 |
| 三篇 `phase0/text.json` | `validators.validate_file(..., 'phase0-text', strict=True)` | pass | 三篇均通过 |
| 三篇 `phase0/visuals.json` | `validators.validate_file(..., 'phase0-visuals', strict=True)` | pass | 三篇均通过 |
| 三篇 `prepared.md` | `validators.validate_prepared_markdown(...)` | pass | 三篇均通过 |
| 三篇 `phase1/extraction.json` | `validators.validate_file(..., 'phase1-extraction', strict=True)` | pass | blocker paper 在当前 run 上 schema-valid |
| `phase2` artifacts | `validators.validate_file(..., 'phase2-*', strict=True)` | pass | `graph.json`、`relations.json`、`confidence.json` 全通过 |
| `phase3` artifacts | `validators.validate_file(..., 'phase3-*', strict=True)` | pass | `clusters.json`、`matrix.json`、`controversy-report.json` 全通过 |

## 步骤 7：日志验证

实际检查方法：

```text
grep(index.json): phase0:assemble_prepared | phase1:paper_extract | phase2:relation_check | phase2:feedback_retry | phase3:controversy | logging_ready | logging_finalized
grep(index.json): paper_ids_file | timeout_sec | artifact_path | provider_tier | degraded
```

| 校验项 | 结果 | 证据 |
|---|---|---|
| 日志目录已产生 | pass | `runs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/logs/2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa/` 下存在 `flow.log`、`data.log`、`index.json` |
| 关键正向事件存在 | pass | `index.json` 中可定位 `phase0:assemble_prepared`、`phase1:paper_extract`、`phase2:relation_check`、`phase2:feedback_retry`、`phase3:controversy` |
| 关键运行字段完整 | pass | `paper_ids_file`、`timeout_sec`、`artifact_path`、`provider_tier`、`degraded`、并发相关字段均可定位 |
| timeout / concurrency / source binding 可追溯 | pass | `phase0:start` 记录 `paper_ids_file` / timeout / worker；`phase1:start` 记录 chunk/global limits；artifact 事件可回链到具体路径 |
| 错误场景日志 | not re-exercised | 本次 fresh formal run 为绿色通过，未新生成 invalid-run / failure log；当前 pass 仅重新证明绿色路径，不重新证明错误路径 |

## 步骤 8：文档回写

| 文档 | 检查结果 | 是否修改 | 说明 |
|---|---|---|---|
| `README.md` | 已检查 | 否 | CLI contract 与 non-replay formal-test boundary 与本次执行一致 |
| `AGENTS.md` | 已检查 | 否 | `testing` 阶段必须使用 non-replay real data，与本次一致 |
| `ENVIRONMENT.md` | 已检查 | 否 | Python entry、timeout/concurrency policy 与本次实跑一致 |
| `docs/validation.md` | 已检查 | 否 | schema entry points 与 invalid-run 语义描述与本次校验方式一致 |
| `docs/workflows.md` | 已检查 | 否 | `python-test` 的 non-replay discipline 与本次一致 |
| `docs/troubleshooting.md` | 已检查 | 否 | replay 不得冒充 formal test 的边界与本次做法一致 |

说明：本次文档写入只新增当前正式测试产物，不修改 authority 文档正文。

## 步骤 9：回写 test-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/test-report-v2.md`

## 步骤 10：输出完整测试报告

### 10.1 已证明通过的内容

1. card / phase / git-management / execute-report / validation-targets / replay 边界前置条件全部成立。
2. compile / schema registry / provider-summary 均通过。
3. 当前 fresh formal run `2e99f4a8-3f2c-47e7-ab8c-8456f1b6c6fa` 在 **非 replay 真实三篇输入** 上完成 `phase0 -> phase1 -> phase2 -> phase3`，并保持 `invalid_run=false`、`gate_failures=[]`。
4. former formal blocker paper `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 在当前 fresh formal run 上继续通过 `phase1` hard gate；execute proof run `0eaea930-1c5b-469e-8760-84f883e2d5f3` 的绿色结论未在当前 head 上回退。
5. 本次 formal run 的 manifest、paper-manifest、phase0、prepared、phase1、phase2、phase3 产物全部 schema-valid。
6. 当前 run 的日志目录、阶段事件、timeout / concurrency / provider / artifact 路径字段均可追溯。

### 10.2 当前失败 / 风险项

1. 本次核心 blocker 回归 **没有失败项**；former blocker 已清除并保持绿色。
2. 但当前 run 与 execute proof run 之间存在可见漂移：`9e4e43f4...` 的 `claim_count 10 -> 9`、`entity_count 4 -> 5`；`d9d50700...` 的 `claim_count 14 -> 12`、`entity_count 9 -> 6`；`cluster_count 2 -> 1`。这不构成当前 blocker 回退，但说明稳定性/一致性仍未被 formal 统计证明。
3. 当前 run 中 `8600173d...` 与 `9e4e43f4...` 的 `phase1` 仍为 `degraded=true` 路径；虽然 gate 通过，但这不足以单次证明质量 authority 的全部量化指标。
4. 本次 green run 未重新触发 invalid-run / failure log 场景，因此错误路径日志语义未被本次 pass 单独重证。

### 10.3 当前仍未被正式证明的范围

- `20260328-quality.md` §0-§6 的全部量化阈值
- non-replay 3-run core-conclusion consistency `>=95%`
- medical hard-sample acceptance `>=95%`
- SLA / timeout rate / retry success / fatal failure 统计
- release gate “可上线”结论

### 10.4 是否足以离开 testing

**建议推进到 `mcp_review`，不要回滚；但还不足以直接到 `done`。**

理由：

1. 本次 fresh formal test 已经重新证明当前 head 上的 non-replay 3-paper path 为绿色；execute blocker 没有复发。
2. 当前没有新的 rollback 触发条件。
3. 但质量 authority 中更大范围的正式证明（3-run consistency / medical hard-sample / release gate 统计）尚未完成，因此不建议直接宣告 `done`。

## 检查点

- [x] 已输出 card 校验通过
- [x] 已读取 `.opencode/runtime/current-phase.json`
- [x] 执行报告确认章节存在
- [x] git 管理卡确认章节存在
- [x] replay 边界确认章节存在
- [x] 真实测试命令表存在
- [x] 真实命令测试结果表存在
- [x] Schema 校验结果表存在
- [x] 日志验证结果表存在
- [x] 文档回写表存在
- [x] test-report 回写章节存在
- [x] 测试总结存在
