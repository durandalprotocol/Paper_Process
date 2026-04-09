# execute-report-v14

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- latest reports:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v13.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v14.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v13.md`
- PRD / acceptance directly read:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/static-file-tree.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-wide-recall.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-review-application.md`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v13.md` 的 `fix_order` / `execute_plan` 修 `AUDIT-021`。
- 保留上一轮已关闭的 raw/final split 与 raw stability 修复，不回退 `cli.py` / raw compare 行为。
- 恢复 `phase1c MergeRefinement` 的确定性但非绕过式 merge 语义。
- 恢复 `phase1d ReviewApplication` 的确定性但非绕过式 review 语义，输出 claim-specific note / verdict / flags。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增确定性 cluster 排序、句子切分、句级支持度计算、cluster-specific 实体/证据聚合辅助函数。
  - `_best_member_claim(...)` 保留为 provenance tie-break helper，不再定义 merge 语义本身。
  - `_heuristic_merge(...)` 改成真正的 deterministic merge/refine：
    - 从 cluster 成员句子中做支持度排序与合成，
    - 汇总 consensus enums / entities / evidence quotes，
    - 产出 cluster-specific `validation_notes`，不再写固定 fallback note。
  - `_review_with_l2(...)` 改成规则化 deterministic review：
    - 根据 recall / member support 生成 `pass|revise|reject`，
    - 生成 claim-specific `review_note` / `quality_flags` / `reject_reason`，
    - 显式保留 revise/reject 分支，而不是固定 `pass`。
  - `run_architecture_pipeline(...)` 现在持久化新的 `reject_reason`，并消费新的 review 输出。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 && .venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v14.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v14.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `python - <<'PY' ...load real phase1a/phase1b artifacts and call _heuristic_merge/_review_with_l2 on a multi-member cluster twice... PY`
- `python - <<'PY' ...load real paired-run phase1a/phase1b artifacts and call _heuristic_merge/_review_with_l2 on a singleton cluster... PY`
- `python - <<'PY' ...write docs/runs/2026-04-01-architect-addition/phase1-merge-review-helper-v14.json ... PY`

## 5. 本轮验证结果

- `python -m compileall` 通过；`architecture_pipeline.py` 无语法错误。
- `repro-compare-v14.json` 仍显示同 HEAD paired run 的 persisted surfaces 全部 `match=true`：`raw_claims / phase1_claims / phase1c_merged_claims / phase1d_review_results / phase1d_review_notes`。
- `phase1-debug-compare-v14.json` 仍显示 `route_branch_summary / chunk_claims / paper_raw_claims_pre_dedupe / dedupe_decisions` 全部 `match=true`。
- `phase1-merge-review-helper-v14.json` 用真实 phase1a/phase1b runtime 数据直接执行了修复后的 deterministic merge/review 代码：
  - paired single-paper case：不再生成固定 fallback merge note / 固定 review note，而是输出 recall-specific review note 与 cluster-specific validation notes；
  - multi-member case：`merged_equals_representative=false`，说明多成员 cluster 不再只是挑一个 raw claim 直通；review note 也显式引用 supporting recall source ids。
- `phase1 --force` 对 paired runs 真实重跑失败，阻断点不是当前 merge/review 代码，而是 embedding live route 连接失败：`EmbeddingQualityError: Phase1B live embedding failed; hash fallback is disabled for the quality path.` 旧 paired-run artifacts 因此没有被新的 phase1 rerun 覆盖。
- `phase1 --force` 对多论文 run `142f...` 在 20 分钟内未完成，bash 工具因 timeout 终止；因此本轮没有拿到新的 full CLI multi-paper rerun 产物。

## 6. 本轮 commit hash 与回退点说明

- 回退边界：`phase1 deterministic merge/review semantics for AUDIT-021 + execute-report-v14`
- commit hash：`ae6509947ef756716a66eb376155859b0711d959`
- 本轮提交只包含：
  - `paper_claim_graph/phase1/architecture_pipeline.py`
  - `docs/runs/2026-04-01-architect-addition/execute-report-v14.md`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：`MergeRefinement` 被退化成 representative raw claim passthrough。
  - 已修：deterministic merge 现在按 cluster member sentence support 做合成，保留 provenance anchor、consensus enums、cluster-specific notes。
  - 预期消除：`phase1c` 不再只会输出固定 fallback merge note；multi-member cluster 不再天然等于某一条 raw claim 的复制品。
- 根因 2：`ReviewApplication` 被退化成 unconditional `pass` + constant note。
  - 已修：review 现在按 recall/member support 做 `pass|revise|reject`，并写出 claim-specific `review_note / quality_flags / reject_reason`。
  - 预期消除：`phase1d` 不再只能给出全局同一句 note，也不再只能无条件放行 merged text。

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- 真实 CLI `phase1 --force` rerun 目前受 embedding live route 网络失败阻断；所以我本轮不能给出“新的 paired-run phase1c/phase1d persisted artifacts 已被修复后代码重建”的证据。
- `repro-compare-v14.json` / `phase1-debug-compare-v14.json` 证明的是现有 paired-run persisted artifacts 仍然稳定，不是修复后代码已成功重刷这组 artifacts。
- 因为工作区已有大量无关脏改，本轮提交继续只挑选 `architecture_pipeline.py` 与 `execute-report-v14.md`，不混入其他文件。
