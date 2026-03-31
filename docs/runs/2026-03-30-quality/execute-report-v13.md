# execute-report-v13

## 1. 本轮输入需求 / PRD
- 用户要求：继续自动推进；文件树/输出树必须按 PRD 对齐，并收口 authority boundary、control plane、report ledger。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 直接输入：`execute-report-v12.md` / `audit-report-v12.md` / `diagnosis-report-v9.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- diagnosis v9 step1/2：禁止 degraded rerun 覆盖 authoritative current-run truth，并把 multi-paper `candidate_pair_count=0 / relation_count=0` 从 silent-complete 改成 authority boundary 拦截。
- diagnosis v9 step3：修 `meta.run_papers` 删脏/重建，让 `run-status` 与 manifest / 实际产物一致。
- diagnosis v9 step4：回填 `execute-report-v12.md` 的真实 commit ledger。
- diagnosis v9 step5：用真实入口重跑，收敛 business payload / control plane / report ledger 三张面。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 新增 Phase1 authority boundary：paper rerun 只要出现 degraded，就在写 DB authoritative payload 前阻断。
  - 把 Phase2 gate 提前到持久化前；multi-paper run 的 `candidate_pair_count<=0` 或 `relation_count<=0` 直接失败，不再落成 completed authoritative surface。
- `paper_claim_graph/phase1/extract_claims.py`
  - 收紧 paper-level degraded 判定，只把真正的 authority risk（无 live success / skipped chunks）升级为 degraded，不再因为原始 provider telemetry 噪声直接污染 paper authoritative route。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 放宽 shared-drug/shared-topic 的 candidate seeding，使 audited run 不再在 reviewable pair 上静默归零。
- `paper_claim_graph/db/meta_repo.py`
  - 为 `meta.run_papers` 增加 run-scope 删脏 SQL，并修正 text-array 类型匹配。
- `paper_claim_graph/db/run_control.py`
  - sync 时先删掉当前 run 不再属于 manifest 的旧 run_papers，再按 3 篇 paper 重建。
  - per-paper progress 允许继承 run-level phase2/phase3 完成态；DB 读取只在与 manifest 一致时才宣称 `db_progress` authoritative。
- `docs/runs/2026-03-30-quality/execute-report-v12.md`
  - 回填真实 ledger：代码提交 `edebe5a`，报告提交 `9ac98ae`。

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/db/meta_repo.py paper_claim_graph/db/run_control.py`
- `./.venv/Scripts/python.exe -c "from paper_claim_graph.run_manifest import load_manifest, save_manifest; from paper_claim_graph.db.run_control import sync_manifest_run_control; m=load_manifest('26aae9f0-0558-4598-920e-fcfaff352f1a'); sync_manifest_run_control(m); save_manifest(m); print(m['run_control']['authority_mode']); print(m['run_control']['authority_reason'])"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --phase1-timeout-sec 180 --timeout-per-call-sec 120`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --relation-timeout-sec 120 --feedback-timeout-sec 120`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --report-timeout-sec 120`
- `./.venv/Scripts/python.exe -c "from paper_claim_graph.db.run_control import _fetch_db_status,_paper_progress_from_manifest,load_manifest,_db_progress_matches_manifest; m=load_manifest('26aae9f0-0558-4598-920e-fcfaff352f1a'); row,papers,err=_fetch_db_status('26aae9f0-0558-4598-920e-fcfaff352f1a'); print('err',err); print('row_status', row.get('status') if row else None); print('db_papers', papers); print('manifest_progress', _paper_progress_from_manifest(m)); print('match', _db_progress_matches_manifest(m,papers))"`
- `git status --short`
- `git diff --stat`
- `git log --oneline -5`
- `git show --stat --oneline --summary cfb2883`

## 5. 本轮验证结果
### 5.1 business payload
- `papers/*/phase1/extraction.json` 当前 3 篇 paper 的 `route.mode=live-llm`、`route.degraded=false`。
- `graph/phase2/relations.json` 当前 `candidate_pair_count=24`、`relation_count=24`、`provider_tier=L2`、`degraded=false`。
- `phase3/final_report.txt` 当前摘要为 `Papers: 3 / Final claims: 29 / Cross-paper relations: 24`，不再退化为 0 关系。

### 5.2 control plane
- `sync_manifest_run_control()` 已成功落库，manifest 当前 `run_control.authority_mode=db_progress`。
- `run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a` 当前返回：
  - `authority_mode=db_progress`
  - `paper_count=3`
  - 3 篇 paper 均为 `status=completed`、`last_completed_phase=phase3`
- 额外直接读取 DB：`_db_progress_matches_manifest(...) == True`。

### 5.3 report ledger
- `execute-report-v12.md` 已回填：代码提交 `edebe5a`，报告提交 `9ac98ae`。

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`cfb2883` — authority boundary、Phase2 gate discipline、run-control 删脏重建、v12 ledger 回填。
- 报告提交：待本报告提交后产生；回退到 `cfb2883` 可撤销本轮实现代码与 v12 ledger 修复，但不包含 `execute-report-v13.md`。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1：degraded rerun 不再能覆盖 current-run authoritative business payload；Phase2 silent-zero 被升级为 authority boundary failure。
- root_cause_2：`meta.run_papers` 已按当前 manifest 3 篇 paper 删脏并重建，`run-status` / manifest / 实际 phase2+phase3 产物重新对齐。
- root_cause_3：`execute-report-v12` ledger 已按真实 git 边界回填。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 当前 audited run 的 24 条跨论文关系全部是 `SIMILAR + INDEPENDENT`，虽然已经不再 silent-zero，也通过了当前 gate，但 relation 语义质量仍需下一轮 audit 独立审查是否达到质量 PRD 的“关系判定准确性/矛盾检测完备性”。
- Phase3 gate 仍保留 `P3-G01-independent-only` warning；它不再是 blocker，但说明当前三篇论文之间尚未形成 AGREE / CONTRADICT / REFINE 关系组。
