# execute-report-v16

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- latest reports:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v15.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v15.md`
- PRD 全量语料继续按正式约束处理：`human_input_doc/2026-04-01-architect-addition/` 全文，重点继续受 `index.md`、`acceptance-standards.md §8.2`、`PSQL-Schema-Registry.md`、`PaperParse/PaperParse-mineru-structured-extraction.md`、`FinalClaimExtract/*` 约束。

## 2. 本轮重点目标与 audit / diagnosis 来源

- 主计划输入：`diagnosis-report-v15.md`
- 本轮优先执行：
  1. 稳定 phase1a 在 live payload 非空但 materialize 为 0 时的权威输出。
  2. 把 formal raw-claim surface 与 branch/debug provenance 分开，避免 metadata-only 漂移污染权威 compare。
  3. 保留 v15 的 `responses` 路由、rerun-state 修复、真实 L2 merge/review 路径。
  4. 真实重建 paired runs 并重新出 same-head proof。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/extract_claims.py`
  - 新增 deterministic live materialization barrier：当 live 调用成功但当前 payload 物化不到 formal row 时，优先基于稳定 candidate sentence 直接生成 `live-llm` formal claim，不再在同一输入上随机落到 `auditable-empty-live-fallback`。
  - 这个 barrier 现在同时吸收两类漂移：
    - `payload_nonempty_materialized_zero`
    - `payload_empty` 但 candidate sentence 可稳定 formalize
  - debug candidate provenance 统一收敛到 `primary_candidate_sentence_index`，不再把 provider wording 差异扩散成 `[1]` vs `[1,2,3]` 这种 metadata-only debug 漂移。
- `paper_claim_graph/cli.py`
  - `repro-compare` 的 formal raw/final phase1 claim canonical view 去掉 `extraction_method`。
  - `phase1a/raw_claims.json` 导出时去掉 `extraction_method` 与 debug candidate indexes，让 persisted formal surface 对齐 PRD schema，而分支 provenance 只留在 `extraction.json` debug 面。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `git diff --stat`
- `git log --oneline --decorate -8`
- `python -m compileall "paper_claim_graph/phase1/extract_claims.py" "paper_claim_graph/cli.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v16.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v16.json`
- 以上 rebuild / compare 在本轮内重复执行过多次；报告只保留最终闭环那组成功命令。

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 `cli phase1 --force` 都真实成功；paired authoritative outputs 已重建。
- success manifest 仍保持一致：两侧 manifest 都是 `status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`run_control.authority_mode=db_progress`。
- v15 修复仍保持：
  - `phase1c/merged_claims.json` 仍有 `merge_used_live_route=true`
  - `phase1d/review_results.json` 仍有 `used_live_route=true`
- phase1a / debug 漂移收敛结果：
  - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v16.json`：`all_match=true`
  - `docs/runs/2026-04-01-architect-addition/repro-compare-v16.json` 的 `raw_claims.match=true`
  - 说明同一 parse bundle 上，phase1a formal raw claims 与 phase1 debug branch summary 已闭合；`live-llm` vs `auditable-empty-live-fallback` 漂移已不再污染 authority phase1a surface。
- same-head authoritative equality **仍未闭合**：
  - `repro-compare-v16.json` 仍是 `all_match=false`
  - 剩余不一致已不在 phase1a，而在 rebuilt `phase1_claims / phase1c / phase1d`
  - 当前直接证据显示：同一稳定 phase1a 输入下，L2 merge/review 仍会对单一 raw-claim cluster 产出不同 wording / flags / notes。

## 6. 本轮 commit hash 与回退点说明

- `79f7935`：phase1a authority surface 稳定化、formal raw-claim serialization 去 provenance、paired authoritative rebuild 与 compare 产物落盘。
- 下一提交将只补 `execute-report-v16` 与 runtime 指针；回退 `79f7935` 可撤回本轮代码与 rebuilt authority artifacts。

## 7. 本轮修掉的根因 / 预期消除的下游症状

- 根因 1：phase1a 在 live success 后仍把 provider payload wording / emptiness 差异直接变成 `live` vs fallback 权威分叉。
  - 已修：live success 后先过 deterministic authority barrier，再决定 formal raw claim；paired rerun 的 phase1a 已稳定。
  - 已消除：`AUDIT-023` 中最初点名的 phase1a raw claim 漂移；`phase1-debug-compare` 现已闭合。
- 根因 2：formal raw-claim compare 把 `extraction_method` 当成权威字段。
  - 已修：formal persisted raw-claim export 与 compare canonical view 都去掉 branch provenance。
  - 已消除：metadata-only raw-claim mismatch 不再阻断 authority proof。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮真实 rebuild 后发现 diagnosis v15 之外的更上游残余：**phase1a 已稳定，但 phase1c / phase1d 的 live L2 merge/review 仍会在 same-head rerun 间给出不同 authoritative wording / flags / notes。**
- 这不是旧的 phase1a fallback 污染；`phase1-debug-compare-v16.json` 已证明 phase1a/debug 面闭合。
- 当前 blocker 已收敛成新的剩余面：
  - `repro-compare-v16.json` 中 `phase1_claims / phase1c_merged_claims / phase1d_review_results / phase1d_review_notes` 仍不相等。
  - 这些差异发生在相同 raw input 上，说明剩余 nondeterminism 已下沉到 L2 merge/review authority output。
- 所以本轮不能诚实宣称 `AUDIT-023` 全部关闭；只能确认它的 phase1a / metadata 子根因已经关闭，剩余阻断已变成 downstream L2 same-head stability。

## 9. diagnosis v15 跟随 / 偏离说明

- 已完成并闭合：step_1、step_2、step_3 的 phase1a 部分，以及 step_4 的 authoritative rebuild / compare 执行。
- 与 diagnosis 的偏离：最终 proof 显示真正剩余阻断已经不在 diagnosis 预估的 phase1a + formal serialization 面，而在 phase1c/phase1d 的 live L2 stability。这个偏离是本轮真实 CLI 重建后才暴露出来的，不是跳过 diagnosis。 
