# execute-report-v15

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- latest reports:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v14.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v15.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v14.md`
- PRD 全量约束直接读取：`human_input_doc/2026-04-01-architect-addition/` 全文语料，重点包含：
  - `index.md`
  - `acceptance-standards.md`
  - `static-file-tree.md`
  - `object-lifecycle-table.md`
  - `PSQL-Schema-Registry.md`
  - `shared-semantics.md`
  - `PaperParse/PaperParse-mineru-structured-extraction.md`
  - `FinalClaimExtract/index.md`
  - `FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `FinalClaimExtract/FinalClaimExtract-claim-normalization.md`
  - `FinalClaimExtract/FinalClaimExtract-review-application.md`
  - `FinalClaimExtract/FinalClaimExtract-semantic-deduplication.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源

- 按 `diagnosis-report-v14.md` 的 `fix_order` / `execute_plan` 推进：
  1. 先修 `AUDIT-022`：让 phase1 authority rejection 后的 manifest/run-control 更新原子且不可复用。
  2. 恢复 `architecture_pipeline.py` 中 PRD 声明的 `MergeRefinement(L2)` / `ReviewApplication(L2)` 真实调用路径。
  3. 修 phase1a 强制重跑上游阻断，让 `cli phase1 --force` 不再因为 provider shape 失败触发 `P1-AUTH-DEGRADED-RERUN`。
  4. 通过真实 CLI 入口重建 authoritative `phase1c/phase1d`，再重跑 same-head proof。
- 保留上一轮已正确的 raw/final split 与 persisted-surface 不混面的修复，不回退。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/config.py`
  - 将 `opus5` 纳入 OpenAI-compatible provider hint；L1/L2 都改走 `responses` 路由，不再把当前 `gpt-5.4-*` 模型钉在 `chat.completions` 的 `content=null` 形态上。
- `paper_claim_graph/providers/openai_compatible.py`
  - 强化 `responses` SSE 解析：当 `response.completed` 本体提取不到文本时，回退到累积的 `response.output_text.delta` 文本并继续做 JSON 解析。
- `paper_claim_graph/cli.py`
  - `_phase_is_reusable()` 现在会拒绝 `invalid_run=true` 或 `blocked_after_phase>=当前 phase` 的快照。
  - 新增 `_mark_phase1_authority_rejection()`，失败 forced rerun 后把 `paper.phase1` / `run.phase1` 都写成 `blocked`，不再留下 `completed + invalid_run=true` 的矛盾状态。
  - phase1 paper 完成态延后到 authority gate 通过之后，不再在失败 rerun 中提前固化可复用 completed 状态。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - `_merge_cluster_with_l2()` 改为优先走真实 `_call_l2_json()`；只有 L2 不可用/报错时才回退 deterministic merge。
  - `_review_with_l2()` 改为优先走真实 `_call_l2_json()`；只有 L2 不可用/报错时才回退 deterministic review。
  - 新增 live merge/review prompt 组装、payload 归一化、fallback metadata 透传逻辑；重建后的 `phase1c/phase1d` 可以持久化 `used_live_route=true`。
- `requirements.txt`
  - 新增 `psycopg[binary]>=3.2.0`，补齐当前仓库实际使用的 DB 投影依赖。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `python -m compileall "paper_claim_graph/config.py" "paper_claim_graph/providers/openai_compatible.py" "paper_claim_graph/cli.py" "paper_claim_graph/phase1/architecture_pipeline.py"`
- `python - <<'PY' ... describe_provider_sdk(load_config()['groups']['L1/L2']) ... PY`
- `python - <<'PY' ... call_chat_json(L1, expected_json_keys=('ok',)) ... PY`
- `python - <<'PY' ... call_chat_json(L2, expected_json_keys=('ok',)) ... PY`
- `python - <<'PY' ... inspect raw opus5 /chat/completions response shape ... PY`
- `python - <<'PY' ... inspect raw opus5 /responses SSE events ... PY`
- `.venv/bin/python -m ensurepip --upgrade && .venv/bin/python -m pip install "psycopg[binary]>=3.2.0"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v15.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v15.json`

## 5. 本轮验证结果

- `compileall` 通过；本轮改动文件无语法错误。
- 真实 provider 探针结果：
  - 当前 `opus5` 的 `chat.completions` 返回 `message.content=null`，会触发旧的 `Provider response did not contain text content.`。
  - 切到 `responses` 后，`response.output_text.delta` 流中可稳定拿到 JSON 文本；L1/L2 单次 JSON 探针都成功。
- `cli phase1 --force --run-id 0e95...9999` 真实成功：
  - 不再触发 `P1-AUTH-DEGRADED-RERUN`。
  - `manifest.json` 现在为一致状态：`paper.phase1.status=completed`、`run_phases.phase1.status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
  - `run_control.authority_mode=db_progress`，DB 进度桥接也已可写。
- authoritative persisted outputs 已重建：
  - `runs/0e95...9999/phase1c/merged_claims.json` 不再含旧的 `Fallback merge used representative raw claim ...`。
  - `runs/0e95...9999/phase1d/review_results.json` 不再是全量 `deterministic_review`；现有条目带真实 `used_live_route=true` 和 claim-specific flags。
  - `runs/0e95...9999/phase1d/review_notes.json` 不再是旧常量 note，已改成 claim-specific review notes。
- `cli phase1 --force --run-id 0e95...aaaa` 也真实成功，两个 paired runs 都被新路径重建。
- same-head compare 结果：**未闭合**。
  - `docs/runs/2026-04-01-architect-addition/repro-compare-v15.json` 显示 `all_match=false`。
  - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v15.json` 显示 `all_match=false`。
  - 直接证据：两个 rebuilt runs 的 phase1a 仍存在不同 chunk 上的 `live-llm` vs `auditable-empty-live-fallback` 分叉，导致 raw / phase1c / phase1d surfaces 不同。
  - 这不是旧 stale artifact 问题；是重建后 phase1a live output 在 paired rerun 间仍不稳定。

## 6. 本轮 commit hash 与回退点说明

- 本轮包含 2 个自然边界提交：
  - `dbdc06d`：provider 路由、manifest 原子性、L2 merge/review 恢复、DB 依赖补齐。
  - `f6fd7a5`：`execute-report-v15.md`、`repro-compare-v15.json`、`phase1-debug-compare-v15.json` 落盘。
- 回退点说明：
  - 第一个回退点：provider 路由、manifest 原子性、L2 merge/review 恢复、DB 依赖补齐。
  - 第二个回退点：执行报告与 compare 产物沉淀。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：phase1 authority rejection 更新不原子，失败 rerun 会留下可复用 completed 状态。
  - 已修：失败 rerun 现在写入 blocked 状态；`_phase_is_reusable()` 不再接受 invalid/blocked phase 快照。
  - 预期消除：`AUDIT-022` 的 manifest/run-control 自相矛盾与脏复用风险。
- 根因 2：`MergeRefinement` / `ReviewApplication` 被本地 deterministic glue 永久绕过。
  - 已修：`architecture_pipeline.py` 重新走 PRD 声明的 L2 call path；失败时才 fallback。
  - 预期消除：authoritative `phase1c/phase1d` 不再是旧 bypass 语义；`used_live_route=true` 可在重建产物中直接证明。
- 根因 3：phase1a forced rerun 被当前 `opus5` provider shape 卡死。
  - 已修：L1/L2 改走 `responses`，并补齐 delta-text JSON 解析；forced rerun 已可真实完成，不再触发 `P1-AUTH-DEGRADED-RERUN`。
  - 预期消除：authoritative `phase1c/phase1d` 重建入口已重新打通。

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `diagnosis-report-v14` 的 step_1/2/3/4 已执行并取得真实 CLI 结果；**step_5 same-head stability proof 仍未通过**。
- 当前剩余阻断不是旧的 authority rejection，也不是 stale persisted artifact；而是：
  - 两个 same-head forced reruns 在 phase1a 仍会对不同 chunk 产生不同的 `live-llm` / `auditable-empty-live-fallback` 分叉，导致 raw 及其下游 surfaces 不一致。
  - `repro-compare-v15.json` 与 `phase1-debug-compare-v15.json` 已把这个不稳定面直接暴露出来。
- 因此本轮不能诚实地宣称“same-head rebuilt surfaces 已稳定”。
- 若下一轮继续 execute，应把 phase1a live-empty materialization 稳定化作为新的最高优先残余问题；在这一步闭合前，audit 仍有理由继续阻断 same-head proof。

## 9. diagnosis v14 fix_order / execute_plan 跟随情况

- 已跟随并完成：step_1 / step_2 / step_3 / step_4。
- 已执行但未闭合：step_5。
- 未偏离 diagnosis 的修复顺序；本轮 residual blocker 正是 diagnosis v14 中预期的 rebuilt-surface stability proof。 
