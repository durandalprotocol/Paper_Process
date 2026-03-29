# Test Report v5 — Fresh Non-Replay Formal Verification After Execute v15

## 步骤 1：确认收到的执行报告、phase、card 与 git 管理卡

- 当前 phase：`testing`
- 当前 control-plane：`workflow=feature_change`、`phase=testing`、`card_dir=docs/cards/2026-03-28-prd-refactor`、`card_path=docs/cards/2026-03-28-prd-refactor/card-v2.md`、`plan_locked=true`、`replay_locked=true`
- card 路径与版本：`docs/cards/2026-03-28-prd-refactor/card-v2.md`（latest card，`PLAN_LOCKED=true`）
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v16.md`
- execute-report 路径与版本：`docs/cards/2026-03-28-prd-refactor/execute-report-v15.md`
- latest execute pass 修改文件：`paper_claim_graph/phase2/relation_resolution.py`
- latest execute pass 修改函数意图：收紧 degraded relation fallback 的 semantic-anchor gating，阻止 theme-only 匹配把无真实语义锚点的 pair 提升为假 `AGREE`
- 日志接入确认：继续检查 `manifest.json`、`logs/*/index.json`、`graph/phase2/relations.json`、`reports/phase3/clusters.json` 中的 route / telemetry / gate 字段
- Schema 校验接入确认：继续使用 `validators.list_schemas()`、`validators.validate_file()`、`validators.validate_prepared_markdown()`
- execute 阶段提交分组与关键回退点：latest execute 为单组 `Group Z`；回退目标为本次 execute pass 创建的 full-working-tree commit 前一提交（见 `git-management-v16.md` / `execute-report-v15.md`）

### card 校验结果

| 校验项 | 结果 | 说明 |
|---|---|---|
| card 存在 | pass | `docs/cards/2026-03-28-prd-refactor/card-v2.md` 存在 |
| card 为最新版本 | pass | 当前 card 目录最新版本仍为 `card-v2.md` |
| `PLAN_LOCKED=true` | pass | card §23 / §480 |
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
- `docs/cards/2026-03-28-prd-refactor/git-management-v16.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v15.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/test-report-v4.md`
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
- `runs/ba725b70-cb61-4915-b695-557881ab2020/manifest.json`
- `runs/ba725b70-cb61-4915-b695-557881ab2020/graph/phase2/relations.json`
- `runs/ba725b70-cb61-4915-b695-557881ab2020/reports/phase3/clusters.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/manifest.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/graph/phase2/relations.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/reports/phase3/clusters.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/papers/8600173d-3f5a-454b-8a18-1616e2f83a74/phase1/extraction.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/papers/9e4e43f4-9eb4-4a00-b531-bce32dac7826/phase1/extraction.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/papers/d9d50700-a37f-4efe-857a-06d0ef06ca1c/phase1/extraction.json`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/papers/8600173d-3f5a-454b-8a18-1616e2f83a74/phase0/prepared.md`
- `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/logs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/index.json`

### 数据来源策略

| 类别 | 本次测试采用 | 说明 |
|---|---|---|
| 非 replay 真实输入 | `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74/*`、`paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826/*`、`paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/*` | 来自 `non-replay-three-paper-test-input-v1.json`；不属于 `regression-profile.json` 中 replay source sets |
| 配置来源 | repo credentials + runtime provider config | `provider-summary` 显示 `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| 本次 formal run 输出 | `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/*` | 当前 fresh-session formal test 新产物 |
| 对照参考 | `runs/ba725b70-cb61-4915-b695-557881ab2020/*`、`test-report-v4.md`、`execute-report-v15.md` | 只用于比较 execute proof / 上次 formal 结论，不继承其 verdict |
| 明确排除 | replay assets / replay historical lanes / legacy `paper-assets/*/claims/claims.json` | 只作边界参考，不作 formal verdict |

结论：当前 test input 文件语法有效、paper_id 唯一、且与 replay source sets 不重叠；本次 fresh formal test 使用的是 non-replay real inputs。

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
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `b7ae99fe-59d1-4b80-bf01-70ea776875a1` | whole-run `invalid_run=false`、`gate_failures=[]`，phase2/phase3 成功产出 |

### 5.2 当前 run 的 paper-level 结论

| paper_id | phase1 gate | claim_count | evidence_count | entity_count | route.degraded | skipped_chunk_ids | `860...:chunk:0007` 是否被 skip | reference_loop_closed | 结论 |
|---|---|---:|---:|---:|---|---|---|---|---|
| `8600173d-3f5a-454b-8a18-1616e2f83a74` | pass | `10` | `10` | `8` | `true` | `0008,0003,0018` | **否** | `true` | 目标 chunk `0007` 继续保持未被 skip |
| `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | pass | `8` | `8` | `14` | `false` | `[]` | 不适用 | `true` | 继续高于 `P1-G03`，未出现 gate block |
| `d9d50700-a37f-4efe-857a-06d0ef06ca1c` | pass | `10` | `10` | `12` | `true` | `0009,0006,0007,0013,0005` | 不适用 | `true` | 结构闭环成立，但仍有 degraded chunk skip |

### 5.3 与上一份 accepted execute proof 的比较

| 项目 | accepted execute proof `ba725b70-cb61-4915-b695-557881ab2020` | 当前 fresh formal run `b7ae99fe-59d1-4b80-bf01-70ea776875a1` | 结论 |
|---|---|---|---|
| whole-run `invalid_run` | `false` | `false` | 保持通过 |
| whole-run `gate_failures` | `[]` | `[]` | 保持通过 |
| `860... ↔ d9...` former false relation | `relation:002 = INDEPENDENT`，无假 `AGREE` | 仍为 `INDEPENDENT`，且当前 pair 仍非 `AGREE` | former false `AGREE` 在 fresh formal run 中继续消失 |
| `9e...` phase1 | `claim_count=8`、`priority_chunk_count=2`、`skipped_chunk_ids=[]` | `claim_count=8`、`priority_chunk_count=2`、`skipped_chunk_ids=[]` | 继续高于 `P1-G03` |
| `860...:chunk:0007` | execute proof 记录为 absent from skipped ids | 当前 `skipped_chunk_ids=[0008,0003,0018]` | 继续 absent |
| Phase3 clustering | `cluster_count=0`、`independent_only=true` | `cluster_count=0`、`independent_only=true` | Phase3 继续跟随 Phase2 独立关系语义 |

## 步骤 6：Schema 校验测试

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "exec('''import json\nfrom pathlib import Path\nimport validators\nrun = Path(\'runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1\')\npaper_ids = [\'8600173d-3f5a-454b-8a18-1616e2f83a74\', \'9e4e43f4-9eb4-4a00-b531-bce32dac7826\', \'d9d50700-a37f-4efe-857a-06d0ef06ca1c\']\nout = {}\ndef safe(fn):\n    try:\n        return {\'ok\': bool(fn())}\n    except Exception as e:\n        return {\'ok\': False, \'error\': str(e)}\nout[\'run_manifest\'] = safe(lambda: validators.validate_file(run / \'manifest.json\', \'run-manifest\', strict=True))\nout[\'paper_manifest\'] = safe(lambda: validators.validate_file(run / \'paper-manifest.json\', \'paper-manifest\', strict=True))\nout[\'phase0_text\'] = {pid: safe(lambda pid=pid: validators.validate_file(run / \'papers\' / pid / \'phase0\' / \'text.json\', \'phase0-text\', strict=True)) for pid in paper_ids}\nout[\'phase0_visuals\'] = {pid: safe(lambda pid=pid: validators.validate_file(run / \'papers\' / pid / \'phase0\' / \'visuals.json\', \'phase0-visuals\', strict=True)) for pid in paper_ids}\nout[\'prepared_md\'] = {pid: safe(lambda pid=pid: validators.validate_prepared_markdown((run / \'papers\' / pid / \'phase0\' / \'prepared.md\').read_text(encoding=\'utf-8\'), strict=True)) for pid in paper_ids}\nout[\'phase1_extraction\'] = {pid: safe(lambda pid=pid: validators.validate_file(run / \'papers\' / pid / \'phase1\' / \'extraction.json\', \'phase1-extraction\', strict=True)) for pid in paper_ids}\nphase2 = {\'graph\': run / \'graph\' / \'phase2\' / \'graph.json\', \'relations\': run / \'graph\' / \'phase2\' / \'relations.json\', \'confidence\': run / \'graph\' / \'phase2\' / \'confidence.json\'}\nout[\'phase2\'] = {name: {\'exists\': path.exists(), **safe(lambda path=path, name=name: validators.validate_file(path, f\'phase2-{name}\', strict=True))} for name, path in phase2.items()}\nphase3 = {\'clusters\': run / \'reports\' / \'phase3\' / \'clusters.json\', \'matrix\': run / \'reports\' / \'phase3\' / \'matrix.json\', \'report\': run / \'reports\' / \'phase3\' / \'controversy-report.json\'}\nout[\'phase3\'] = {name: {\'exists\': path.exists(), **safe(lambda path=path, name=name: validators.validate_file(path, f\'phase3-{name}\', strict=True))} for name, path in phase3.items()}\nprint(json.dumps(out, ensure_ascii=False))''')"
```

| 校验对象 | 命令 / 方法 | 结果 | 说明 |
|---|---|---|---|
| schema registry | `validators.list_schemas()` | pass | 21 个 schema 可枚举 |
| run manifest | `validators.validate_file(..., 'run-manifest', strict=True)` | pass | `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/manifest.json` 有效 |
| paper manifest | `validators.validate_file(..., 'paper-manifest', strict=True)` | pass | `paper-manifest.json` 有效 |
| 三篇 `phase0/text.json` | `validators.validate_file(..., 'phase0-text', strict=True)` | pass | 三篇均通过 |
| 三篇 `phase0/visuals.json` | `validators.validate_file(..., 'phase0-visuals', strict=True)` | pass | 三篇均通过 |
| 三篇 `prepared.md` | `validators.validate_prepared_markdown(..., strict=True)` | pass | 三篇均通过 |
| 三篇 `phase1/extraction.json` | `validators.validate_file(..., 'phase1-extraction', strict=True)` | pass | 三篇均通过 |
| `phase2` artifacts | `validators.validate_file(..., 'phase2-*', strict=True)` | pass | `graph.json`、`relations.json`、`confidence.json` 均存在且有效 |
| `phase3` artifacts | `validators.validate_file(..., 'phase3-*', strict=True)` | pass | `clusters.json`、`matrix.json`、`controversy-report.json` 均存在且有效 |

## 步骤 7：日志验证

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "import json; from pathlib import Path; idx=Path('runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/logs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/index.json'); entries=json.loads(idx.read_text(encoding='utf-8')); labels=[e.get('label') for e in entries if isinstance(e, dict)]; checks=['logging_ready','phase0:assemble_prepared','phase1:paper_extract','phase2:relation_check','phase2:artifact','phase3:artifact','logging_finalized']; out={k:(k in labels) for k in checks}; out['phase1_chunk_skip_events']=sum(1 for e in entries if isinstance(e, dict) and e.get('label')=='phase1:chunk' and 'skipped=True' in str(e.get('payload_summary'))); out['phase_count_labels']=sorted({e.get('phase') for e in entries if isinstance(e, dict) and e.get('phase')}); print(json.dumps(out, ensure_ascii=False))"
```

| 校验项 | 结果 | 证据 |
|---|---|---|
| 日志目录已产生 | pass | `runs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/logs/b7ae99fe-59d1-4b80-bf01-70ea776875a1/` 存在 |
| `phase0` / `phase1` 关键事件存在 | pass | `logging_ready`、`phase0:assemble_prepared`、`phase1:paper_extract` 可定位 |
| `phase2` / `phase3` 关键事件存在 | pass | `phase2:relation_check`、`phase2:artifact`、`phase3:artifact` 可定位 |
| 关键运行字段完整 | pass | `manifest.json` 记录 `paper_ids_file`、timeouts、concurrency、`invalid_run`、`gate_failures` |
| 错误 / skip 场景可定位 | pass | `index.json` 中可定位 `phase1:chunk ... skipped=True` 共 `8` 条；manifest 同步记录 degraded / telemetry |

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

- 已写入：`docs/cards/2026-03-28-prd-refactor/test-report-v5.md`

## 步骤 10：输出完整测试报告

### 10.1 已证明通过的内容

1. card / phase / git-management / execute-report / validation-targets / replay 边界前置条件全部成立。
2. compile / schema registry / provider-summary / fresh non-replay `run-all` 均通过。
3. 本次 fresh formal run `b7ae99fe-59d1-4b80-bf01-70ea776875a1` 为当前 head 下的 non-replay real run，且 `invalid_run=false`、`gate_failures=[]`。
4. former false `860... ↔ d9...` `AGREE` 在 fresh formal run 中仍未出现；`relations.json.summary.relation_counts={INDEPENDENT:3}`。
5. `9e4e43f4-9eb4-4a00-b531-bce32dac7826` 继续高于 `P1-G03`：`claim_count=8`、`priority_chunk_count=2`、`skipped_chunk_ids=[]`。
6. `8600173d-3f5a-454b-8a18-1616e2f83a74:chunk:0007` 继续不在 `skipped_chunk_ids` 中。
7. `phase2/phase3` canonical artifacts 均存在且 schema-valid；Phase3 继续给出 `cluster_count=0`、`independent_only=true`。
8. 日志 index 中 `phase0`~`phase3` 关键事件、timeouts、concurrency、artifact 路径均可回链。

### 10.2 当前失败 / 风险

1. 当前 requested verification scope 内未发现 fresh non-replay hard blocker。
2. 但 `860...` 与 `d9...` 的 `phase1.route.degraded=true` 仍存在，说明部分 paper 仍包含 heuristic repair / skipped chunk 风险，不等于 release gate 已完成。

### 10.3 当前仍未被正式证明的范围

- `20260328-quality.md` §0-§6 的全部量化阈值
- non-replay 3-run core-conclusion consistency `>=95%`
- medical hard-sample acceptance `>=95%`
- SLA / timeout rate / retry success / fatal failure 统计
- release gate “可上线”结论

### 10.4 正式测试结论（区别于 replay 结果）

- replay 边界：仅作 execute scope 参考，不参与最终 verdict。
- 最终 formal test 结论：**当前 head 通过了本次 fresh non-replay three-paper formal verification scope。**
- 但该结论只覆盖本次要求的非 replay 三篇真实 run、semantic false-`AGREE` 回归点、phase2/phase3 artifact 完整性与 schema/log 结构校验；**不等于全部 quality / release gates 已通过**。

### 10.5 phase 建议

**建议 `done`（作为当前 requested testing scope 的 phase recommendation）。**

理由：

1. 当前 fresh non-replay real command 已成功完成并产出完整 phase0~3 artifacts。
2. 本次用户要求关注的 blocker 点均已在 fresh run 中通过。
3. 当前任务不要求 UI / 交互型 MCP 验收；是否继续做更大范围 release-gate 验证，应由主 agent / 人类另行决定，而不是回退 execute。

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
