# execute-report-v23

## 1. 本轮输入需求 / PRD

- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：不要停在 `audit-report-v24.md` 的 scoped pass；继续扩大 PRD 验收面，尤其补充不同 paper 覆盖，并尽量触达 non-singleton cluster surface。
- 直接遵守 PRD：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-review-application.md`
- 上轮输入：`execute-report-v22.md`、`audit-report-v24.md`、`diagnosis-report-v15.md`

## 2. 本轮重点目标与 audit / diagnosis 输入来源

- 重点目标 1：把 same-head proof 从 v24 只审过的单 paper 扩到更多 paper。
- 重点目标 2：至少真实触达一次 non-singleton cluster surface，而不是继续只看 singleton paper。
- 输入来源：
  - `audit-report-v24.md` 的 scope caveat：当前 pass 只覆盖 audited paired runs / paper / singleton surface。
  - `diagnosis-report-v15.md` 的要求仍然保留：必须走真实 `cli phase1 --force` authoritative entrypoint，不能靠 helper-only 证明。

## 3. 本轮实际修改的代码范围

- 无代码修改。
- 本轮实际落盘范围：
  - fresh broader paired compare 产物：
    - `docs/runs/2026-04-01-architect-addition/repro-compare-v23-017e8499.json`
    - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v23-017e8499.json`
    - `docs/runs/2026-04-01-architect-addition/repro-compare-v23-047df938.json`
    - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v23-047df938.json`
    - `docs/runs/2026-04-01-architect-addition/repro-compare-v23-421d9bad.json`
    - `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v23-421d9bad.json`
  - non-singleton rerun 证据：`runs/142f6054-e8ac-478f-8102-25afff8c4d75/phase1a..phase1f`、`graph/phase1/*`、`manifest.json`、logs

## 4. 本轮实际运行的真实命令

- 失败探索（未纳入最终提交面）：
  - `.venv/bin/python -m paper_claim_graph.cli phase0 --run-id 23b02300-1111-4111-8111-111111111111 --paper-ids-file tmp/paper_ids_execute_v23.txt`
  - `.venv/bin/python -m paper_claim_graph.cli phase0 --run-id 23b02300-2222-4222-8222-222222222222 --paper-ids-file tmp/paper_ids_execute_v23.txt`
- 实际 broader proof：
  - `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5`
  - `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 338e6718-d7eb-41b0-897a-f30333f7ee79`
  - `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5 --other-run-id 338e6718-d7eb-41b0-897a-f30333f7ee79 --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --output docs/runs/2026-04-01-architect-addition/repro-compare-v23-017e8499.json`
  - `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5 --other-run-id 338e6718-d7eb-41b0-897a-f30333f7ee79 --paper-id 017e8499-ef4b-4594-a8b9-41f53cb4e00a --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v23-017e8499.json`
  - `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5 --other-run-id 338e6718-d7eb-41b0-897a-f30333f7ee79 --paper-id 047df938-9adf-4249-b4ff-f329659c4149 --output docs/runs/2026-04-01-architect-addition/repro-compare-v23-047df938.json`
  - `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5 --other-run-id 338e6718-d7eb-41b0-897a-f30333f7ee79 --paper-id 047df938-9adf-4249-b4ff-f329659c4149 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v23-047df938.json`
  - `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5 --other-run-id 338e6718-d7eb-41b0-897a-f30333f7ee79 --paper-id 421d9bad-3da5-45d1-80d4-fe7358168e7e --output docs/runs/2026-04-01-architect-addition/repro-compare-v23-421d9bad.json`
  - `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 4acee828-9bf2-43d0-9412-1d3848c554a5 --other-run-id 338e6718-d7eb-41b0-897a-f30333f7ee79 --paper-id 421d9bad-3da5-45d1-80d4-fe7358168e7e --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v23-421d9bad.json`
- 实际 non-singleton surface rerun：
  - `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
  - `python - <<'PY' ... summarize phase1b multi-claim clusters for run 142f6054-e8ac-478f-8102-25afff8c4d75 ... PY`
  - `python - <<'PY' ... count merge_used_live_route / used_live_route ... PY`
  - `python - <<'PY' ... summarize manifest invalid_run / blocked_after_phase / phase1_stats ... PY`
  - `git status --short --branch`

## 5. 本轮验证结果

- 两个 broader paired rerun 都真实成功：
  - `4acee828-9bf2-43d0-9412-1d3848c554a5` => `invalid_run=false`、`blocked_after_phase=null`、`phase1 paper_count=3 completed=3`
  - `338e6718-d7eb-41b0-897a-f30333f7ee79` => `invalid_run=false`、`blocked_after_phase=null`、`phase1 paper_count=3 completed=3`
- broader same-head proof 现在覆盖 3 个不同 papers，而不是只剩 v24 的单篇 paper：
  - `017e8499-...`：`repro-compare-v23-017e8499.json` 与 `phase1-debug-compare-v23-017e8499.json` 都 `all_match=true`
  - `047df938-...`：`repro-compare-v23-047df938.json` 与 `phase1-debug-compare-v23-047df938.json` 都 `all_match=true`
  - `421d9bad-...`：`repro-compare-v23-421d9bad.json` 与 `phase1-debug-compare-v23-421d9bad.json` 都 `all_match=true`
- 这 3 篇 broader paired rerun 中，authoritative compare 与 debug compare 都没有首个漂移 chunk；`clean_text_structural_view`、`fused_chunks`、`raw_claims`、`phase1_claims`、`phase1c_merged_claims`、`phase1d_review_results`、`phase1d_review_notes` 全部一致。
- broader paired rerun 的 live review 路径仍在：
  - `4ace...`：`review_results=48`，`used_live_route=48`
  - `338e...`：`review_results=48`，`used_live_route=48`
- non-singleton surface 被真实 rerun：
  - `142f6054-e8ac-478f-8102-25afff8c4d75` rerun 后 `invalid_run=false`、`blocked_after_phase=null`、`phase1 paper_count=10 completed=10`
  - `graph/phase1/phase1b.json` 汇总：`cross_cluster_count=144`、`multi_claim_cluster_count=11`、`max_claim_ids_per_cluster=4`
  - `phase1c/merged_claims.json`：`merge_used_live_route=144/144`
  - `phase1d/review_results.json`：`used_live_route=144/144`
- 失败探索结果也真实记录：新建的两次 10-paper `phase0` 尝试都直接停在 `invalid_run=true`、`blocked_after_phase=phase0`，所以本轮没有 fresh paired non-singleton phase0 base。

## 6. 本轮 commit hash 与回退点说明

- 本轮提交将以新的 broader proof artifacts、non-singleton rerun artifacts、`execute-report-v23.md` 为一个回退边界。
- 回退到上一提交 `a78f65d` 可撤回本轮 broader acceptance 证据落盘。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 本轮无新增代码根因修复；本轮是扩大验证面。
- 新增证明的下游收敛面：
  - v24 的 same-head closure 不再只停留在单篇 `43f27450-...`；现在至少又覆盖了 `017e8499-...`、`047df938-...`、`421d9bad-...` 三篇 paper。
  - 当前 HEAD 的 merge/review live-route + deterministic authoritative surface 不只在 singleton audited paper 上成立；在真实 10-paper rerun 中也继续跑过 non-singleton cluster surface，且没有把 merge/review live 路径绕掉。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮没有拿到“fresh paired non-singleton same-head proof”。
- 原因不是 compare 没跑，而是 fresh 10-paper `phase0` paired 尝试两次都停在 `phase0`，因此本轮无法在 non-singleton surface 上形成新的 paired same-head compare 基座。
- `142f...` 只证明了当前 HEAD 能真实 rerun 到 non-singleton cluster surface，并保留 live merge/review metadata；它不是 non-singleton blanket equality proof。
- 工作区仍有非提交脏内容：`.opencode/runtime/current-phase.json` 与 `.cache/paper_claim_graph/embeddings/*`，它们不是本轮提交范围。

## 9. diagnosis v15 跟随 / 偏离说明

- 本轮没有偏离 diagnosis v15 的核心要求：仍然用真实 `cli phase1 --force` authoritative entrypoint 做证明，不靠 helper-only。
- 偏离点：v15 原本围绕单 paper drift repair；本轮已转入 broader acceptance 扩面，所以主动作业变成更多 paper coverage + non-singleton runtime exercise，而不是继续重复原单 paper closure。
