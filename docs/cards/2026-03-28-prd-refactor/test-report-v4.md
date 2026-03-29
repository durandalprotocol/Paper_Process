# Test Report v4 — Fresh Non-Replay Formal Re-Verification After Execute v13

## 步骤 1：确认收到的执行报告、phase、card 与 git 管理卡

- 当前 phase：`testing`
- 当前 control-plane：`workflow=feature_change`、`phase=testing`、`card_dir=docs/cards/2026-03-28-prd-refactor`、`card_path=docs/cards/2026-03-28-prd-refactor/card-v2.md`、`plan_locked=true`、`replay_locked=true`
- card 路径与版本：`docs/cards/2026-03-28-prd-refactor/card-v2.md`（latest card，`PLAN_LOCKED=true`）
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- execute-report 路径与版本：`docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`
- latest execute pass 代码修改文件：`paper_claim_graph/phase3/cluster.py`、`paper_claim_graph/cli.py`、`paper_claim_graph/phase1/extract_claims.py`
- latest execute pass 修改函数意图：修复 phase3 relation/clustering semantic mismatch；把 all-`INDEPENDENT` lane 改为 `independent_only=true` 语义；收窄 `8600173d-3f5a-454b-8a18-1616e2f83a74:chunk:0007` RESULTS skip 风险
- 日志接入确认：继续检查 `manifest.json`、`paper-manifest.json`、`logs/*/index.json`、`phase1/extraction.json.route.telemetry`
- Schema 校验接入确认：继续使用 `validators.list_schemas()`、`validators.validate_file()`、`validators.validate_prepared_markdown()`
- execute 阶段提交分组与关键回退点：latest execute 为单组 `Group Z`；回退目标为本次 execute pass 创建的 full-working-tree commit 前一提交（见 `git-management-v14.md` / `execute-report-v13.md`）

### card 校验结果

| 校验项 | 结果 | 说明 |
|---|---|---|
| card 存在 | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` 存在 |
| card 为最新版本 | pass | 当前 card 目录最新版本仍为 `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §23 明确为 `true` |
| `artifacts/validation-targets.json` 存在 | pass | 已读取并与当前 locked card 绑定 |

## 步骤 2：确认虚拟环境

实际执行命令：

```bash
pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '未找到虚拟环境 Python\n'; fi && python --version
```

结果：

- 工作目录：`/e/Workspace/LLM_process`
- `.venv/Scripts/python.exe`：存在
- `python --version`：`Python 3.11.14`

## 步骤 3：读取 validation-targets / git-management 并识别真实数据来源

### 已读取文件

- `.opencode/runtime/current-phase.json`
- `docs/cards/2026-03-28-prd-refactor/card-v2.md`
- `docs/cards/2026-03-28-prd-refactor/git-management-v14.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v13.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/test-report-v3.md`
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
- `runs/dc970daf-062a-4b85-89e6-70f062ecd279/manifest.json`
- `runs/dc970daf-062a-4b85-89e6-70f062ecd279/paper-manifest.json`
- `runs/dc970daf-062a-4b85-89e6-70f062ecd279/papers/8600173d-3f5a-454b-8a18-1616e2f83a74/phase1/extraction.json`
- `runs/dc970daf-062a-4b85-89e6-70f062ecd279/papers/9e4e43f4-9eb4-4a00-b531-bce32dac7826/phase1/extraction.json`
- `runs/dc970daf-062a-4b85-89e6-70f062ecd279/papers/d9d50700-a37f-4efe-857a-06d0ef06ca1c/phase1/extraction.json`
- `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/papers/8600173d-3f5a-454b-8a18-1616e2f83a74/phase1/extraction.json`
- `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/graph/phase2/relations.json`
- `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/reports/phase3/clusters.json`
- `C:/Users/21983/.local/share/opencode/tool-output/tool_d37dede62001RMlAMkZo8dMIfP`

### 数据来源策略

| 类别 | 本次测试采用 | 说明 |
|---|---|---|
| 非 replay 真实输入 | `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74/*`、`paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826/*`、`paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/*` | 来自 `non-replay-three-paper-test-input-v1.json`；不在 replay profile 的 replay paper sets 中 |
| 配置来源 | repo credentials + runtime provider config | `provider-summary` 显示 `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| 本次 formal run 输出 | `runs/dc970daf-062a-4b85-89e6-70f062ecd279/*` | 当前 fresh-session formal test 新产物 |
| 对照参考 | `test-report-v3.md`、`runs/4d71a126-7155-465e-9ad6-1ff1a1866198/*`、`execute-report-v13.md` | 只用于比较旧 formal/execute 结论，不继承其 verdict |
| 明确排除 | replay assets / replay historical lanes / legacy `paper-assets/*/claims/claims.json` | 只作边界参考，不作 formal verdict |

结论：当前 test input 文件语法有效、paper_id 唯一、且属于 non-replay real inputs，可继续 fresh formal test。

## 步骤 4 前补充：确认 replay 边界

1. replay 结果不作为最终测试结论。
2. 本次正式测试使用的是 **非 replay** 真实三篇输入：`8600173d-3f5a-454b-8a18-1616e2f83a74`、`9e4e43f4-9eb4-4a00-b531-bce32dac7826`、`d9d50700-a37f-4efe-857a-06d0ef06ca1c`。
3. `replay-plan-v1.md` / `replay-sources-v1.md` / `replay-report-v1.md` / `artifacts/regression-profile.json` 只作为 execute 边界参考，不继承任何 formal pass 结论。

## 步骤 4：生成真实测试命令表

| 场景 | 命令 | 输入来源 | 期望结果 |
|---|---|---|---|
| 最小可运行 | `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | `README.md` / `ENVIRONMENT.md` / locked card | 编译 smoke 通过 |
| Schema 枚举 | `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | `ENVIRONMENT.md` / `docs/validation.md` / locked card | schema registry 可枚举 |
| Provider surface | `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | `README.md` / `ENVIRONMENT.md` / locked card | L1/L2/OCR/EMBEDDING 摘要可见且脱敏 |
| 主流程验证 | `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | locked card / validation-targets / execute-report / non-replay real inputs | fresh non-replay three-paper path 完成 phase0~3 并生成 canonical outputs |

## 步骤 5：执行真实程序命令测试

### 5.1 真实命令测试结果表

| 命令 | 结果 | run_id | 关键输出 / 结论 |
|---|---|---|---|
| `pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '未找到虚拟环境 Python\n'; fi && python --version` | pass | - | 工作目录正确，`.venv` 存在，Python 为 `3.11.14` |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | - | 编译 smoke 通过 |
| `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | pass | - | 输出 21 个 schema 名称 |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | pass | - | `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | **fail** | `dc970daf-062a-4b85-89e6-70f062ecd279` | phase0/phase1 完成，但 `invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=["P1-G03"]`；Phase2/3 被阻断，命令未完成目标主流程 |

### 5.2 当前 run 的 paper-level 结论

| paper_id | phase1 gate | claim_count | evidence_count | entity_count | route.degraded | skipped_chunk_count | `860...:chunk:0007` 是否被 skip | retry_count_total | timeout_error_count | reference_loop_closed | 结论 |
|---|---|---:|---:|---:|---|---:|---|---:|---:|---|---|
| `8600173d-3f5a-454b-8a18-1616e2f83a74` | pass | `10` | `10` | `8` | `true` | `5` | **否** | `0` | `0` | `true` | 目标 skip 风险按当前 fresh run 已下降；但 paper 仍 degraded |
| `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | **fail (`P1-G03`)** | `7` | `7` | `14` | `true` | `4` | 不适用 | `0` | `0` | `true` | 本 paper phase1 hard gate fail，直接阻断 whole-run phase2/3 |
| `d9d50700-a37f-4efe-857a-06d0ef06ca1c` | pass | `8` | `8` | `11` | `true` | `5` | 不适用 | `0` | `0` | `true` | paper 结构存在，但仍 degraded |

### 5.3 与上一份 formal test artifact / 旧 formal run 的比较

| 项目 | 旧 formal run `4d71a126-7155-465e-9ad6-1ff1a1866198` / `test-report-v3.md` | 当前 fresh run `dc970daf-062a-4b85-89e6-70f062ecd279` | 结论 |
|---|---|---|---|
| whole-run `invalid_run` | `false` | `true` | 当前 fresh formal run 回退为 hard-gate blocked |
| whole-run `blocked_after_phase` | 无 | `phase1` | 当前 fresh run 未进入 phase2/3 |
| whole-run `gate_failures` | `[]` | `["P1-G03"]` | 当前出现新的 formal blocker |
| `860...` `priority_chunk_count` | `12` | `11` | 目标 priority lane 收窄保留 |
| `860...:chunk:0007` | 在 `skipped_chunk_ids` 中 | **不在 `skipped_chunk_ids` 中** | 用户要求的特定 RESULTS skip 风险在当前 fresh run 中确实消失 |
| phase3 semantic mismatch | 旧 run 有 `relations.json` 与 `clusters.json`，表现为 `relation_counts={INDEPENDENT:3}` 但 `cluster_count=2` | 当前 run 未生成 `relations.json` / `clusters.json` | 当前 fresh run **无法**对“mismatch 是否已消失”给出正式实跑结论 |

## 步骤 6：Schema 校验测试

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "import json; from pathlib import Path; import validators; run=Path('runs/dc970daf-062a-4b85-89e6-70f062ecd279'); paper_ids=['8600173d-3f5a-454b-8a18-1616e2f83a74','9e4e43f4-9eb4-4a00-b531-bce32dac7826','d9d50700-a37f-4efe-857a-06d0ef06ca1c']; out={}; checks=[('run_manifest', run/'manifest.json', 'run-manifest'), ('paper_manifest', run/'paper-manifest.json', 'paper-manifest'), ('phase2_graph', run/'graph'/'phase2'/'graph.json', 'phase2-graph'), ('phase2_relations', run/'graph'/'phase2'/'relations.json', 'phase2-relations'), ('phase2_confidence', run/'graph'/'phase2'/'confidence.json', 'phase2-confidence'), ('phase3_clusters', run/'reports'/'phase3'/'clusters.json', 'phase3-clusters'), ('phase3_matrix', run/'reports'/'phase3'/'matrix.json', 'phase3-matrix'), ('phase3_report', run/'reports'/'phase3'/'controversy-report.json', 'phase3-report')]; ..."
```

| 校验对象 | 命令 / 方法 | 结果 | 说明 |
|---|---|---|---|
| schema registry | `validators.list_schemas()` | pass | 21 个 schema 可枚举 |
| run manifest | `validators.validate_file(..., 'run-manifest', strict=True)` | pass | `runs/dc970daf-062a-4b85-89e6-70f062ecd279/manifest.json` 有效 |
| paper manifest | `validators.validate_file(..., 'paper-manifest', strict=True)` | pass | `paper-manifest.json` 有效 |
| 三篇 `phase0/text.json` | `validators.validate_file(..., 'phase0-text', strict=True)` | pass | 三篇均通过 |
| 三篇 `phase0/visuals.json` | `validators.validate_file(..., 'phase0-visuals', strict=True)` | pass | 三篇均通过 |
| 三篇 `prepared.md` | `validators.validate_prepared_markdown(..., strict=True)` | pass | 三篇均通过 |
| 三篇 `phase1/extraction.json` | `validators.validate_file(..., 'phase1-extraction', strict=True)` | pass | 三篇均通过 |
| `phase2` artifacts | `validators.validate_file(..., 'phase2-*', strict=True)` | **fail** | `graph.json`、`relations.json`、`confidence.json` 缺失；原因是 whole-run 在 `phase1` 被 hard gate 阻断 |
| `phase3` artifacts | `validators.validate_file(..., 'phase3-*', strict=True)` | **fail** | `clusters.json`、`matrix.json`、`controversy-report.json` 缺失；原因同上 |

## 步骤 7：日志验证

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "import json; from pathlib import Path; idx=Path('runs/dc970daf-062a-4b85-89e6-70f062ecd279/logs/dc970daf-062a-4b85-89e6-70f062ecd279/index.json'); entries=json.loads(idx.read_text(encoding='utf-8')); labels=[e.get('label') for e in entries if isinstance(e, dict)]; out={k:(k in labels) for k in ['logging_ready','phase0:assemble_prepared','phase1:paper_extract','phase2:start','phase2:relation_check','phase2:feedback_retry','phase3:controversy','logging_finalized']}; ..."
```

| 校验项 | 结果 | 证据 |
|---|---|---|
| 日志目录已产生 | pass | `runs/dc970daf-062a-4b85-89e6-70f062ecd279/logs/dc970daf-062a-4b85-89e6-70f062ecd279/` 存在 |
| `phase0` / `phase1` 关键事件存在 | pass | `index.json` 中可定位 `logging_ready`、`phase0:assemble_prepared`、`phase1:paper_extract`、`logging_finalized` |
| 关键运行字段完整 | pass | `manifest.json` 记录 `paper_ids_file`、timeouts、concurrency、`blocked_after_phase`、`gate_failures` |
| `phase2` / `phase3` 关键事件存在 | **fail** | `phase2:relation_check`、`phase2:feedback_retry`、`phase3:controversy` 未出现；与 current run 在 `phase1` 被阻断一致 |
| 错误场景可定位 | pass | `manifest.json` 明确 `invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=["P1-G03"]`；run-all 原始输出也有 Phase2 blocked traceback |

## 步骤 8：文档回写

| 文档 | 检查结果 | 是否修改 | 说明 |
|---|---|---|---|
| `README.md` | 已检查 | 否 | CLI contract 与 non-replay formal-test boundary 与本次执行一致 |
| `AGENTS.md` | 已检查 | 否 | `testing` 阶段必须使用 non-replay real data，与本次一致 |
| `ENVIRONMENT.md` | 已检查 | 否 | Python entry、timeout/concurrency policy 与本次实跑一致 |
| `docs/validation.md` | 已检查 | 否 | schema entry points 与 invalid-run 语义描述与本次校验方式一致 |
| `docs/workflows.md` | 已检查 | 否 | `python-test` 的 non-replay discipline 与本次一致 |
| `docs/troubleshooting.md` | 已检查 | 否 | replay 不得冒充 formal test 的边界与本次做法一致 |

说明：authority 文档未修改；本次文档写入仅新增当前正式测试产物。

## 步骤 9：回写 test-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/test-report-v4.md`

## 步骤 10：输出完整测试报告

### 10.1 已证明通过的内容

1. card / phase / git-management / execute-report / validation-targets / replay 边界前置条件全部成立。
2. compile / schema registry / provider-summary 均通过。
3. 当前 fresh formal run 的 phase0 / phase1 产物、manifest、paper-manifest 均可写出且 schema-valid。
4. `8600173d-3f5a-454b-8a18-1616e2f83a74:chunk:0007` 在当前 fresh non-replay run 的 `skipped_chunk_ids` 中**确实消失**；对应 `priority_chunk_count` 从旧 formal run 的 `12` 降到 `11`。
5. 当前错误路径是可定位的：`invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=["P1-G03"]`。

### 10.2 当前失败 / blocker

1. **主流程 real command 失败。** `run-all` fresh non-replay run `dc970daf-062a-4b85-89e6-70f062ecd279` 未完成 phase2/3，而是在 phase1 后被 hard gate 阻断。
2. **当前 whole-run 结论为 invalid-run。** `manifest.json` 明确：`invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=["P1-G03"]`。
3. **至少一篇 paper 的 phase1 hard gate 失败。** `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 在当前 fresh run 中 `phase1 gate passed=false`，并带 `quality_flags=["insufficient_claims","chunk_skipped"]`。
4. **former phase3 semantic mismatch 目前无法在当前 formal run 中被正式证伪。** 因为当前 run 没有生成 `relations.json` / `clusters.json`，所以无法按用户要求对“当前 relations vs current clusters”做 fresh-run 对比。

### 10.3 当前仍未被正式证明的范围

- former phase3 semantic mismatch 是否在 fresh formal run 上已完全消失（当前 run 无 phase2/3 产物，故未证明）
- `20260328-quality.md` §0-§6 的全部量化阈值
- non-replay 3-run core-conclusion consistency `>=95%`
- medical hard-sample acceptance `>=95%`
- SLA / timeout rate / retry success / fatal failure 统计
- release gate “可上线”结论

### 10.4 正式测试结论（区别于 replay 结果）

- replay 边界：仅作 execute scope 参考，不参与最终 verdict。
- 最终 formal test 结论：**当前 head 未通过本次 fresh non-replay formal re-verification。**
- 原因不是 replay，而是 fresh non-replay run 自身在 phase1 即触发 `P1-G03` 并阻断了 phase2/3，因此正式测试既没有得到结构绿灯，也无法完成 phase3 semantic 修复的 fresh-run 验证。

### 10.5 phase 建议

**建议回退到 `executing`。**

理由：

1. 当前问题来自 fresh non-replay real command，不是 replay 偏差，也不是单纯 test 文档问题。
2. `run-all` 主流程未完成，phase2/3 正式验证无法闭环。
3. 虽然目标 `860...:chunk:0007` skip 风险已按要求下降，但当前 fresh run 又出现 `P1-G03` 硬阻断，因此不适合继续留在 `testing` 或推进 `mcp_review`。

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
