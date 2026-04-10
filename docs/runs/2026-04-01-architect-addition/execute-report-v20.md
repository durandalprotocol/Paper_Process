# execute-report-v20

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- 用户目标：继续 `architect-addition`，直到 audit 按 PRD / acceptance 放行
- 直接上游报告：
  - `docs/runs/2026-04-01-architect-addition/execute-report-v19.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v19.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v18.md`
- 本轮实际依照的 PRD / acceptance 文档：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-review-application.md`

## 2. 本轮重点目标与 audit / diagnosis 输入

- 直接 blocker：`AUDIT-026`
- 主计划输入：`diagnosis-report-v18.md`
- 本轮明确保留 v19 的 release gate：
  - unresolved review 仍不得泄漏到 `reviewed_claims/final_claims`
  - 目标转为**完成 withheld claims 的真实收敛**，而不是继续安全 withholding
- 本轮执行桶：
  - metadata-only unresolved：`001`, `012`
  - recall/backfill 可直接完成：`003`, `008`
  - non-recall split/apply：`002`, `004`, `005`, `010`, `011`
  - 仍需 recall + split 的高风险项：`006`, `007`

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 保留 v19 `release_status / ready_for_release / needs_recall` gate，不回退。
  - 新增 deterministic completion helpers：
    - `_authoritative_quote_supports_text(...)`
    - `_deterministic_split_review_claim_texts(...)`
    - `_polish_release_claim_text(...)`
    - `_is_atomic_release_candidate(...)`
    - `_complete_review_release(...)`
  - 新增 post-review completion path：
    - metadata-only unresolved -> metadata normalization 后转 `ready`
    - recall-limited atomic claims -> authoritative member `exact_quote` backfill 后转 `ready`
    - split-needed non-recall claims -> deterministic split/apply，生成多个 released reviewed claims
    - unresolved / recall+split 无法安全完成者继续 withheld
  - `run_architecture_pipeline()` 现在会把 completion 结果写入：
    - `review_results`
    - `review_notes`
    - `phase1d.final_claims`
    - `phase1d.normalization_log`
  - released claims 现在允许一个 `review_id` 产出多个 atomic child claims；child claims 带：
    - `split_child_index`
    - `split_child_count`
    - `completion_action`

- `paper_claim_graph/cli.py`
  - `phase1n/normalization_log.json` 不再固定写空，改为导出 pipeline 真实 `normalization_log`

## 4. 本轮实际运行的真实命令

- `git status --short --branch`
- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/cli.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v20.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v20.json`
- `python - <<'PY' ...` 输出 completion matrix（至少 `001,002,003,004,006,007,008,009,010,011,012`）
- `python - <<'PY' ...` 检查 `reviewed_claim_count`、`normalization_log_count`
- `python - <<'PY' ...` 抽样打印 released split claims，核对 child 文本是否为 standalone claim

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `phase1 --force` 真实成功。
- `docs/runs/2026-04-01-architect-addition/repro-compare-v20.json`：`all_match=true`
- `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v20.json`：`all_match=true`
- same-head proof 仍保持闭合，覆盖：
  - `clean_text_structural_view`
  - `fused_chunks`
  - `raw_claims`
  - `phase1_claims`
  - `phase1c_merged_claims`
  - `phase1d_review_results`
  - `phase1d_review_notes`
- completion 实际进展：
  - `reviewed_claim_count`：`1 -> 14`
  - `normalization_log_count`：`9`
  - `ready` review ids：`001,002,003,004,005,008,009,010,011,012`
  - 仍 blocked：`006,007`

## 6. completion matrix（formerly withheld review IDs）

| review_id | v19 state | v20 state | result |
|---|---|---|---|
| `001` | `withhold_unresolved` | `ready` | metadata normalization applied；released 1 methodological design claim |
| `002` | `withhold_split` | `ready` | deterministic split/apply；released 2 atomic trial-description claims |
| `003` | `withhold_recall` | `ready` | authoritative member `exact_quote` backfill 完成 recall；released 1 protocol claim |
| `004` | `withhold_split` | `ready` | deterministic split/apply；released 2 atomic claims |
| `006` | `withhold_split + needs_recall` | **still blocked** | recall 仍不足，且背景 guideline / LDL-C / intervention design 混在一起；本轮未安全放行 |
| `007` | `withhold_split + needs_recall` | **still blocked** | OCR/noise + multi-result bundle + partial recall；本轮未安全放行 |
| `008` | `withhold_recall` | `ready` | authoritative member `exact_quote` backfill 完成 recall；released 1 schedule claim |
| `009` | `ready` | `ready` | 维持放行 |
| `010` | `withhold_split` | `ready` | deterministic split/apply；released 2 protocol/support-visit claims |
| `011` | `withhold_split` | `ready` | deterministic split/apply；released 2 planning-assumption claims |
| `012` | `withhold_unresolved` | `ready` | metadata normalization applied；released 1 methodological design claim |

## 7. 本轮 commit hash 与回退点说明

- 代码 + authoritative rebuilt artifacts commit：`4c0a6b9` (`fix: complete review release for resolved singleton claims`)
- 本报告会单独提交；若只回退本轮代码与重建结果，可回到 `4c0a6b9^`

## 8. 本轮修掉的根因 / 预期消除的下游症状

- 根因 1：review 只能诊断 withheld state，不能把可完成项变成 released reviewed claims。
  - 已修：新增 deterministic completion path；metadata-only、exact-quote-recall、non-recall split cases 已能进入 released set。
  - 预期消除：`review_result_count` 高但 `reviewed_claim_count` 极低的“只会拦不会完成”状态。
- 根因 2：`needs_recall` 以前只是终态标记，没有 completion 机制。
  - 已修（局部）：对 `003/008` 这类 authoritative member exact_quote 足以补证的 claim，已完成 recall backfill 并转 `ready`。
  - 预期消除：原本 evidence 足够但只因 top recall 不全而长期 withheld 的 claim。
- 根因 3：split-needed cases 没有真实 split/apply 路径。
  - 已修（局部）：`002/004/010/011` 做了真实 deterministic split/apply；`005` 做了 atomic rewrite release。
  - 预期消除：review 明明已指出原子化方向，但 pipeline 只能继续卡住的状态。

## 9. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- `006` 与 `007` 仍 blocked：
  - 都同时包含 split-needed 与 recall-needed；
  - `006` 还混合 unsupported guideline / quantitative background statement；
  - `007` 还包含 OCR/noise、incomplete fragment、multi-result bundle。
- 本轮 recall/backfill 只完成了可以由 authoritative member `exact_quote` 直接补足的 case；还没有通用的 multi-source recall regeneration/backflow orchestrator。
- split/apply 目前是 deterministic rule-based completion，不是完整的 normalized-child schema / revision_deltas 体系；但本轮已把真实 completion 记录进 `phase1n/normalization_log.json`。

## 10. diagnosis v18 跟随 / 偏离说明

- 跟随：
  - 保留了 v19 release gate，不回退 false release。
  - 按 diagnosis v18 先做 recall/backfill completion 与 metadata-only fix，再做 non-recall split/apply。
  - 输出了 former withheld IDs 的 completion matrix。
  - 保持 paired rerun compare 全绿。
- 轻微偏离：
  - diagnosis v18 把 recall-first 排在 split/apply 前；本轮对不依赖 recall 的 split cases（`002/004/005/010/011`）并行完成，以尽快把明显可收敛项推出 blocked 集合。
  - 这个偏离有直接证据支持：这些 case 本轮无需新增 recall 也可 deterministic split/apply 且 same-head compare 仍保持全绿。
