# execute-report-v19

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- 用户目标：继续 `architect-addition`，直到 audit 按 PRD / acceptance 放行
- 直接上游报告：
  - `docs/runs/2026-04-01-architect-addition/execute-report-v18.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v18.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v17.md`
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

- 直接 blocker：`AUDIT-025`
- 主计划输入：`diagnosis-report-v17.md`
- 本轮采用的 revise/release 合同：
  - `review_results` 必须显式区分 `release_status / ready_for_release / needs_recall`
  - `reject` 不再是唯一 withheld 状态；`revise` 也可以是 `withhold_split / withhold_recall / withhold_unresolved`
  - 本轮采用 diagnosis v17 的 preferred path：**未真正修完的 revised claims 暂不进入 `reviewed_claims/final_claims`**，而不是继续把 unresolved review 当成已放行对象

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 引入显式 release-state 常量：`ready / withhold_split / withhold_recall / withhold_unresolved / rejected`
  - 新增 `_resolve_review_release_contract(...)`，把 review object 明确收敛为：
    - `release_status`
    - `ready_for_release`
    - `needs_recall`
  - `_live_review_payload()` 现在要求并接收 `release_status / needs_recall`，并在 payload 内部完成统一 contract 收敛。
  - `_review_with_l2()` singleton live review branch 不只保留 review-owned text/note，还把 release contract 一并带下游。
  - deterministic fallback review 也补上相同 contract，避免 live/fallback 两条路语义不一致。
  - `run_architecture_pipeline()` 的 gate 从“`decision != reject` 就放行”改成“只有 `ready_for_release=true` 才进入 `projected_final_claims` / reviewed release surfaces”。
  - `review_results` / `review_notes` 现显式记录 `release_status / ready_for_release / needs_recall`，让 withheld 与 released 的差异进入正式审计面。

## 4. 本轮实际运行的真实命令

- `git status --short --branch`
- `git diff --stat`
- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v19.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v19.json`
- `python - <<'PY' ...` 校验 release gate：
  - unresolved `release_status` 的 review_id 不能再出现在 `reviewed_claims`
  - representative review IDs `002 / 004 / 006 / 007 / 009 / 012` 输出 release matrix
- `python - <<'PY' ...` 汇总 `(decision, release_status, ready_for_release)` 计数

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `phase1 --force` 真实成功。
- `docs/runs/2026-04-01-architect-addition/repro-compare-v19.json`：`all_match=true`。
- `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v19.json`：`all_match=true`。
- same-head proof 仍保持闭合，覆盖：
  - `clean_text_structural_view`
  - `fused_chunks`
  - `raw_claims`
  - `phase1_claims`
  - `phase1c_merged_claims`
  - `phase1d_review_results`
  - `phase1d_review_notes`
- release gate 校验结果：`problem_count=0`
  - 所有 `release_status in {withhold_split, withhold_recall, withhold_unresolved, rejected}` 的 review 都**不再**出现在 `reviewed_claims`
  - representative review matrix：
    - `review:002` -> `withhold_split`, 未放行
    - `review:004` -> `withhold_split`, 未放行
    - `review:006` -> `withhold_split`, `needs_recall=true`, 未放行
    - `review:007` -> `withhold_split`, 未放行
    - `review:009` -> `ready`, 已放行
    - `review:012` -> `withhold_unresolved`, 未放行
- 当前 audited paper 的 review 结果汇总：
  - `('revise', 'withhold_split', false) = 7`
  - `('revise', 'withhold_unresolved', false) = 2`
  - `('revise', 'withhold_recall', false) = 2`
  - `('revise', 'ready', true) = 1`
  - 因此本轮 `review_result_count=12`，但 released `phase1_claims/reviewed_claims` 只剩 1 条；这是本轮故意建立的 revise/apply gate 结果，不是丢数据。

## 6. 本轮 commit hash 与回退点说明

- 代码 + authoritative rebuilt artifacts commit：`f2877f9` (`fix: withhold unresolved revised claims from release`)
- 本报告会单独提交；若只回退本轮代码与重建结果，可回到 `f2877f9^`

## 7. 本轮修掉的根因 / 预期消除的下游症状

- 根因 1：`revise` 没有显式 release-state contract，导致 review/apply 层只能把 `reject` 视为唯一 withheld 状态。
  - 已修：review object 现在显式携带 `release_status / ready_for_release / needs_recall`
  - 预期消除：review 语义只能靠 note 文本猜；execute / audit 无法机械判断 release 是否允许
- 根因 2：phase1d persistence 以前是二元 gate（reject vs 其他），把 unresolved revise 也释放到 active set。
  - 已修：只有 `ready_for_release=true` 才会进入 `reviewed_claims/final_claims`
  - 预期消除：像 `002 / 004 / 006 / 007 / 012` 这类 still-unresolved revise 再被当成 dedup-ready claim 放行
- 根因 3：v18 的 metadata override 只能局部修补，无法替代真正的 apply-or-withhold contract。
  - 已修：本轮不再假装“部分修补后的 revise”就一定可放行；未完成 revision 的 claim 直接 withheld
  - 预期消除：review note 说仍需 split / recall，但 reviewed claim 仍继续下游流转的 active-set 失真

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮走的是 diagnosis v17 推荐的较小修复路径：**withhold unresolved revised claims**，而不是完整实现 split 后的新 reviewed claim 生成逻辑。
- 因此当前 audited paper 的 released claim 数显著下降到 1；这对 PRD 一致性比“把 unresolved revise 继续假放行”更正确，但 audit 仍可能继续追问 coverage / blocked 暴露是否足够可审查。
- 目前 `review_notes`/`review_results` 已正式暴露 withheld 状态，但还没有单独的结构化 `revision_deltas` / split-child objects。
- `.cache/` 继续只作为本地 replay surface，未纳入 git。

## 9. diagnosis v17 跟随 / 偏离说明

- 跟随：
  - 按 diagnosis v17 定义了显式 revise/release contract。
  - 按 diagnosis 要求把 release-readiness 加入 review object/internal contract。
  - 按 diagnosis 要求替换了原来的 `decision != reject => release` gate。
  - 按 diagnosis 推荐路径，采用了 preferred withhold mode，而不是仓促发明 split generation。
  - 按 diagnosis 要求重新跑 paired authoritative proof，并输出 representative IDs `002 / 004 / 006 / 007 / 009 / 012` 的 release matrix。
- 未偏离：
  - 当前没有发现更强证据支持“本轮必须直接做完整 split apply”；真实代码与 artifact 证据更支持先恢复 release-gate correctness，再让 audit 判断是否还需要继续扩展 split child 生产能力。
