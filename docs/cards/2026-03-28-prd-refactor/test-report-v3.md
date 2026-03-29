# Test Report v3 — Fresh Non-Replay Formal Re-Verification From Current Head

## 步骤 1：确认收到的执行报告、phase、card 与 git 管理卡

- 当前 phase：`testing`
- 当前 control-plane：`workflow=feature_change`、`phase=testing`、`card_dir=docs/cards/2026-03-28-prd-refactor`、`card_path=docs/cards/2026-03-28-prd-refactor/card-v2.md`、`plan_locked=true`、`replay_locked=true`
- card 路径与版本：`docs/cards/2026-03-28-prd-refactor/card-v2.md`（latest card，`PLAN_LOCKED=true`）
- git-management 路径与版本：`docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- execute-report 路径与版本：`docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`
- latest execute pass 代码修改文件：`paper_claim_graph/phase1/extract_claims.py`
- latest execute pass 修改函数意图：cross-paper degraded fallback sentence cleanup、prior-trial fluff trimming、result-bearing posthoc reinforcement
- 日志接入确认：`manifest.json` / `logs/*/index.json` / `phase1/extraction.json.route.telemetry` 中可见 `invalid_run`、`gate_failures`、`retry_count_total`、`timeout_error_count`、`artifact_path`、`paper_ids_file`
- Schema 校验接入确认：`validators.list_schemas()`、`validators.validate_file()`、`validators.validate_prepared_markdown()` 可用于当前 formal run 产物
- execute 阶段提交分组与关键回退点：latest execute 为单组 `Group Z`；回退目标为该 pass 创建的 full-working-tree commit 前一提交（见 `git-management-v13.md` / `execute-report-v12.md`）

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
- `docs/cards/2026-03-28-prd-refactor/git-management-v13.md`
- `docs/cards/2026-03-28-prd-refactor/execute-report-v12.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json`
- `docs/cards/2026-03-28-prd-refactor/replay-plan-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-sources-v1.md`
- `docs/cards/2026-03-28-prd-refactor/replay-report-v1.md`
- `docs/cards/2026-03-28-prd-refactor/artifacts/regression-profile.json`
- `docs/cards/2026-03-28-prd-refactor/test-report-v2.md`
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

### 数据来源策略

| 类别 | 本次测试采用 | 说明 |
|---|---|---|
| 非 replay 真实输入 | `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74/*`、`paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826/*`、`paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/*` | 来自 `non-replay-three-paper-test-input-v1.json`，不属于 replay profile 中登记的 replay source sets |
| 配置来源 | repo credentials + runtime provider config | `provider-summary` 显示 `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| 本次 formal run 输出 | `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/*` | 当前 fresh-session formal test 新产物 |
| 对照参考 | `docs/cards/2026-03-28-prd-refactor/test-report-v2.md` | 只用于比较先前 formal 结论，不继承其 verdict |
| 明确排除 | replay assets / replay historical runs / legacy `paper-assets/*/claims/claims.json` | 只作边界参考，不作 formal verdict |

结论：当前 test input 文件有效，可继续执行 fresh non-replay formal re-verification。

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
| 主流程验证 | `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | locked card / execute-report / validation-targets / non-replay real inputs | fresh non-replay three-paper path 完成并生成 canonical outputs |

## 步骤 5：执行真实程序命令测试

### 5.1 真实命令测试结果表

| 命令 | 结果 | run_id | 关键输出 / 结论 |
|---|---|---|---|
| `pwd && if [ -f ".venv/Scripts/python.exe" ]; then ls -l ".venv/Scripts/python.exe"; else printf '未找到虚拟环境 Python\n'; fi && python --version` | pass | - | 工作目录正确，`.venv` 存在，Python 为 `3.11.14` |
| `".venv/Scripts/python.exe" -m compileall paper_claim_graph logs.py validators.py` | pass | - | 编译 smoke 通过 |
| `".venv/Scripts/python.exe" -c "import validators; print(','.join(validators.list_schemas()))"` | pass | - | 输出 21 个 schema 名称 |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli provider-summary` | pass | - | `L1/L2/OCR/EMBEDDING` 全部 `live_ready=true` |
| `".venv/Scripts/python.exe" -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-ids-file docs/cards/2026-03-28-prd-refactor/artifacts/non-replay-three-paper-test-input-v1.json --paper-concurrency-limit 3 --l1-timeout-sec 30 --visual-timeout-sec 45 --chunk-concurrency-limit-per-paper 8 --global-llm-call-limit 32 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128` | pass | `4d71a126-7155-465e-9ad6-1ff1a1866198` | `invalid_run=false`、`gate_failures=[]`、`phase1.papers_failed_gate=0`、`relation_count=3`、`cluster_count=2`、`llm_stats.failed=0` |

### 5.2 当前 run 的 paper-level 结论

| paper_id | phase1 gate | claim_count | evidence_count | entity_count | route.degraded | skipped_chunk_ids | retry_count_total | timeout_error_count | reference_loop_closed | 结论 |
|---|---|---:|---:|---:|---|---|---:|---:|---|---|
| `8600173d-3f5a-454b-8a18-1616e2f83a74` | pass | `10` | `10` | `8` | `true` | 6 个 | `0` | `0` | `true` | 结构通过，但存在 skipped chunk 且 route degraded |
| `9e4e43f4-9eb4-4a00-b531-bce32dac7826` | pass | `8` | `8` | `15` | `true` | 4 个 | `0` | `0` | `true` | 结构通过，但存在 skipped chunk 且 route degraded |
| `d9d50700-a37f-4efe-857a-06d0ef06ca1c` | pass | `9` | `9` | `11` | `true` | 5 个 | `0` | `0` | `true` | 结构通过，但存在 skipped chunk 且 route degraded |

### 5.3 与上一份 formal test artifact 的比较

| 项目 | `test-report-v2.md` | 当前 fresh run `4d71a126-7155-465e-9ad6-1ff1a1866198` | 结论 |
|---|---|---|---|
| whole-run `invalid_run` | `false` | `false` | 结构绿色保持 |
| whole-run `gate_failures` | `[]` | `[]` | 结构绿色保持 |
| phase1 per-paper route degraded | 未被当作 blocker 提升 | 三篇均 `route.degraded=true` | 当前 pass 明确记录为 formal risk |
| skipped chunk 风险 | v2 仅记录部分非空 skip | 三篇均存在 skip；run console 明确出现 `860...:chunk:0007` `section_type='RESULTS'` 被 skip | 当前 pass 明确记录为质量风险 |
| phase3 synthesis 语义性 | v2 未报告异常 | `clusters.json` 把三篇不相关主题 claim 聚成同一 `AGREE` cluster | 当前 fresh run 暴露新的正式问题 |

## 步骤 6：Schema 校验测试

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "import json; from pathlib import Path; import validators; run=Path('runs/4d71a126-7155-465e-9ad6-1ff1a1866198'); paper_ids=['8600173d-3f5a-454b-8a18-1616e2f83a74','9e4e43f4-9eb4-4a00-b531-bce32dac7826','d9d50700-a37f-4efe-857a-06d0ef06ca1c']; results={'run_manifest': validators.validate_file(run/'manifest.json','run-manifest',strict=True), 'paper_manifest': validators.validate_file(run/'paper-manifest.json','paper-manifest',strict=True), 'papers': {}, 'phase2_graph': validators.validate_file(run/'graph'/'phase2'/'graph.json','phase2-graph',strict=True), 'phase2_relations': validators.validate_file(run/'graph'/'phase2'/'relations.json','phase2-relations',strict=True), 'phase2_confidence': validators.validate_file(run/'graph'/'phase2'/'confidence.json','phase2-confidence',strict=True), 'phase3_clusters': validators.validate_file(run/'reports'/'phase3'/'clusters.json','phase3-clusters',strict=True), 'phase3_matrix': validators.validate_file(run/'reports'/'phase3'/'matrix.json','phase3-matrix',strict=True), 'phase3_report': validators.validate_file(run/'reports'/'phase3'/'controversy-report.json','phase3-report',strict=True)}; 
for pid in paper_ids:
 p=run/'papers'/pid; results['papers'][pid]={'phase0_text': validators.validate_file(p/'phase0'/'text.json','phase0-text',strict=True), 'phase0_visuals': validators.validate_file(p/'phase0'/'visuals.json','phase0-visuals',strict=True), 'prepared_md': validators.validate_prepared_markdown((p/'phase0'/'prepared.md').read_text(encoding='utf-8'), strict=True), 'phase1_extraction': validators.validate_file(p/'phase1'/'extraction.json','phase1-extraction',strict=True)}; 
print(json.dumps(results, ensure_ascii=False, indent=2))"
```

| 校验对象 | 命令 / 方法 | 结果 | 说明 |
|---|---|---|---|
| schema registry | `validators.list_schemas()` | pass | 21 个 schema 可枚举 |
| run manifest | `validators.validate_file(..., 'run-manifest', strict=True)` | pass | `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/manifest.json` 有效 |
| paper manifest | `validators.validate_file(..., 'paper-manifest', strict=True)` | pass | `paper-manifest.json` 有效 |
| 三篇 `phase0/text.json` | `validators.validate_file(..., 'phase0-text', strict=True)` | pass | 三篇均通过 |
| 三篇 `phase0/visuals.json` | `validators.validate_file(..., 'phase0-visuals', strict=True)` | pass | 三篇均通过 |
| 三篇 `prepared.md` | `validators.validate_prepared_markdown(..., strict=True)` | pass | 三篇均通过 |
| 三篇 `phase1/extraction.json` | `validators.validate_file(..., 'phase1-extraction', strict=True)` | pass | 三篇均通过 |
| `phase2` artifacts | `validators.validate_file(..., 'phase2-*', strict=True)` | pass | `graph.json`、`relations.json`、`confidence.json` 全通过 |
| `phase3` artifacts | `validators.validate_file(..., 'phase3-*', strict=True)` | pass | `clusters.json`、`matrix.json`、`controversy-report.json` 全通过 |

## 步骤 7：日志验证

实际执行命令：

```bash
".venv/Scripts/python.exe" -c "import json; from pathlib import Path; idx=Path('runs/4d71a126-7155-465e-9ad6-1ff1a1866198/logs/4d71a126-7155-465e-9ad6-1ff1a1866198/index.json'); entries=json.loads(idx.read_text(encoding='utf-8')); labels=[e.get('label') for e in entries if isinstance(e, dict)]; checks=['logging_ready','phase0:assemble_prepared','phase1:paper_extract','phase2:relation_check','phase2:feedback_retry','phase3:controversy','logging_finalized']; out={k:(k in labels) for k in checks}; out['entry_count']=len(entries); out['log_dir']=str(idx.parent); print(json.dumps(out, ensure_ascii=False, indent=2))"
```

| 校验项 | 结果 | 证据 |
|---|---|---|
| 日志目录已产生 | pass | `runs/4d71a126-7155-465e-9ad6-1ff1a1866198/logs/4d71a126-7155-465e-9ad6-1ff1a1866198/` 下存在 `flow.log`、`data.log`、`index.json` |
| 关键正向事件存在 | pass | `index.json` 中可定位 `logging_ready`、`phase0:assemble_prepared`、`phase1:paper_extract`、`phase2:relation_check`、`phase2:feedback_retry`、`phase3:controversy`、`logging_finalized` |
| 关键运行字段完整 | pass | `paper_ids_file`、`l1_timeout_sec`、`visual_timeout_sec`、`network_worker_limit`、`artifact_path`、`provider_tier`、`degraded` 可定位 |
| timeout / concurrency / source binding 可追溯 | pass | `manifest.json` / `index.json` 记录 `paper_ids_file`、paper/chunk concurrency、timeouts、artifact paths |
| 错误场景日志 | not re-exercised | 本次 fresh formal run 为绿色结构路径，未新生成 invalid-run/failure log |

## 步骤 8：文档回写

| 文档 | 检查结果 | 是否修改 | 说明 |
|---|---|---|---|
| `README.md` | 已检查 | 否 | CLI contract 与 non-replay formal-test boundary 与本次执行一致 |
| `AGENTS.md` | 已检查 | 否 | `testing` 阶段必须使用 non-replay real data，与本次一致 |
| `ENVIRONMENT.md` | 已检查 | 否 | Python entry、timeout/concurrency policy 与本次实跑一致 |
| `docs/validation.md` | 已检查 | 否 | schema entry points 与 invalid-run 语义描述与本次校验方式一致 |
| `docs/workflows.md` | 已检查 | 否 | `python-test` 的 non-replay discipline 与本次一致 |
| `docs/troubleshooting.md` | 已检查 | 否 | replay 不得冒充 formal test 的边界与本次做法一致 |

说明：本次 authority 文档未修改；文档写入仅新增当前正式测试产物。

## 步骤 9：回写 test-report

- 已写入：`docs/cards/2026-03-28-prd-refactor/test-report-v3.md`

## 步骤 10：输出完整测试报告

### 10.1 已证明通过的内容

1. card / phase / git-management / execute-report / validation-targets / replay 边界前置条件全部成立。
2. compile / schema registry / provider-summary 均通过。
3. 当前 fresh formal run `4d71a126-7155-465e-9ad6-1ff1a1866198` 在 **非 replay 真实三篇输入** 上完成 `phase0 -> phase1 -> phase2 -> phase3`，并保持 `invalid_run=false`、`gate_failures=[]`。
4. 本次 formal run 的 manifest、paper-manifest、phase0、prepared、phase1、phase2、phase3 产物全部 schema-valid。
5. 当前 run 的日志目录、阶段事件、timeout / concurrency / provider / artifact 路径字段均可追溯。

### 10.2 当前失败 / 风险项

1. **Phase1 三篇 paper 的 `route.degraded` 全部为 `true`，且三篇均存在 `skipped_chunk_ids`。** 这说明虽然结构 gate 通过，但提取面仍依赖 heuristic repair/skip。
2. **run console 明确出现 `8600173d-3f5a-454b-8a18-1616e2f83a74:chunk:0007`、`section_type='RESULTS'` 被 skip。** 按 `phase1_human_review_checklist_v1.md` 的硬性否决项，含 RESULTS/CONCLUSION 的关键 skip 需要继续人工/执行面澄清，当前不能直接宣称通过正式质量验收。
3. **Phase3 synthesis 存在当前 head 的语义问题。** `clusters.json` 将三篇主题不相关的 claim（如 `dapaglifozin adherence`、`HFpEF 6MWT`、`ticagrelor recurrent stroke`）聚成同一 `AGREE` cluster；但 `relations.json` 同时把跨纸对标记为 `INDEPENDENT`。这表明 phase3 聚类/聚合结果与 phase2 relation semantics 不一致。
4. 上述问题不属于 replay 资产；它们来自本次 fresh non-replay real run `4d71a126-7155-465e-9ad6-1ff1a1866198` 的正式产物。

### 10.3 当前仍未被正式证明的范围

- `20260328-quality.md` §0-§6 的全部量化阈值
- non-replay 3-run core-conclusion consistency `>=95%`
- medical hard-sample acceptance `>=95%`
- SLA / timeout rate / retry success / fatal failure 统计
- release gate “可上线”结论

### 10.4 正式测试结论（区别于 replay 结果）

- replay 边界：仅作 execute scope 参考，不参与最终 verdict。
- 最终 formal test 结论：**当前 head 通过了结构级 non-replay fresh rerun，但未通过可进入 review 的正式质量结论。**
- 原因不是 replay，而是 fresh non-replay run 暴露出 phase1 degraded+skip 风险，以及 phase3 cross-paper synthesis 语义错误。

### 10.5 phase 建议

**建议回退到 `executing`。**

理由：

1. 当前问题属于执行面真实产物质量问题，而不是 test-only 文档缺口。
2. `clusters.json` 与 `relations.json` 的语义冲突说明 phase3 仍需代码修复/重新回归。
3. phase1 skipped RESULTS chunk 风险需要执行面继续收敛，当前不适合推进到 `mcp_review`。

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
