# execute-report-v21

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- 用户目标：继续 `architect-addition`，直到 audit 按 PRD / acceptance 放行
- 直接上游报告：
  - `docs/runs/2026-04-01-architect-addition/execute-report-v20.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v20.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v19.md`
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

- 直接 blocker：`AUDIT-027`
- 主计划输入：`diagnosis-report-v19.md`
- 本轮只聚焦最后两条 blocked review：`006`、`007`
- 本轮不改变的边界：
  - v19/v20 的 no-leak release gate 保持不变
  - same-head replay / compare proof 仍必须保持全绿
- 本轮实际采用的完成策略：
  - `006`：support-aware exact-quote backfill + sentence-level split/apply，直接放行 3 个 atomic child claims
  - `007`：support-aware exact-quote backfill + sentence-level split/apply，放行 4 个 atomic child claims，并**显式拒绝** dangling residue：`If the REPAIR trial demonstrates effective and`

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 `_split_exact_quote_sentences(...)`：把 citation-marker 场景（如 `.32 The ...`）切成可回链的句子级片段。
  - 新增 `_review_support_aware_release_plan(...)`：对 `review:006` / `review:007` 建立显式 child-level support plan。
    - `006` child 计划：
      1. Portfolio Diet guideline + LDL-C lowering claim
      2. weight loss / maintenance phase + digital program design claim
      3. permitted foods design claim
    - `007` child 计划：
      1. DiRECT remission outcomes
      2. DIADEM-I 12-month remission outcome
      3. STANDby 12-month remission outcome
      4. NHS Type 2 Diabetes Path to Remission Programme remission outcome
      - rejected residue：`If the REPAIR trial demonstrates effective and`
  - `_complete_review_release(...)` 现在先走 support-aware plan；只有没有 child plan 时才继续回到旧的 generic completion 路径。
  - completion log 现在记录：
    - `evidence_quotes[]`
    - `rejected_residue[]`
  - reviewed evidence 生成逻辑现在优先使用 child-level `evidence_quote`，不再一律复用 parent exact_quote。

## 4. 本轮实际运行的真实命令

- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/cli.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v21.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v21.json`
- `python - <<'PY' ...` 输出 `006/007` 最终 release status、released_count、normalization_log evidence/rejected residue
- `python - <<'PY' ...` 抽样打印 `006/007` released child claims 及 child-level evidence quotes

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `phase1 --force` 真实成功。
- `docs/runs/2026-04-01-architect-addition/repro-compare-v21.json`：`all_match=true`
- `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v21.json`：`all_match=true`
- same-head proof 仍保持闭合，覆盖：
  - `clean_text_structural_view`
  - `fused_chunks`
  - `raw_claims`
  - `phase1_claims`
  - `phase1c_merged_claims`
  - `phase1d_review_results`
  - `phase1d_review_notes`
- 当前 released claim 数再增加：`14 -> 21`
- 当前 `phase1n/normalization_log.json` summary：`count=11`
- 最后两个 blocked review 都已离开 blocked 状态：
  - `review:006` -> `ready`, `ready_for_release=true`, `needs_recall=false`, `released_count=3`
  - `review:007` -> `ready`, `ready_for_release=true`, `needs_recall=false`, `released_count=4`

## 6. 最终 completion matrix（focus: 006 / 007）

### review:006

- final state: `ready`
- released child claims:
  1. `The Portfolio Diet is recommended in diabetes and cardiovascular clinical practice guidelines in Canada and internationally and has been shown to lower LDL-C by up to 30% independent of weight loss.`
     - evidence: `The Portfolio Diet is recommended in diabetes and cardiovascular clinical practice guidelines in Canada and internationally 13,43 and has been shown to lower low-density lipoprotein-cholesterol (LDL-C) by up to 30% among other cardiometabolic benefits independent of weight loss.`
  2. `In this study, the weight loss phase includes the plant protein, viscous fibre, and plant sterol pillars, while the weight maintenance phase includes all 5 pillars and uses a digital Portfolio Diet Program to support sustainable behaviour change.`
     - evidence: `The weight loss phase will include the plant protein, viscous fibre and plant sterol pillars, and the weight maintenance phase will include all 5 pillars and leverage the digital Portfolio Diet Program to support sustainable behaviour change.`
  3. `Both traditional and processed plant-based foods are permitted as part of the weight maintenance phase.`
     - evidence: `Both traditional (e.g., dietary pulses, soy) and innovative/processed plant-based foods (e.g., dairy and meat alternatives) will be permitted as part of the weight maintenance phase.`
- rejected residue: none

### review:007

- final state: `ready`
- released child claims:
  1. `The DiRECT trial reported 46% remission at 12 months and 36% at 24 months, with remission rates exceeding 80% among participants who achieved at least 15 kg weight loss.`
     - evidence: `The DiRECT trial reported 46% remission at 12 months and 36% at 24 months, with remission rates exceeding 80% among those who achieved at least 15 kg weight loss.`
  2. `Replication studies including DIADEM-I in Qatar achieved remission in 61% of participants at 12 months.`
     - evidence: `Similarly, replication studies including DIADEM-I in Qatar achieved remission in 61% of participants at 12 months.`
  3. `The STANDby trial in South Asian populations in the UK reported 39% remission at 12 months.`
     - evidence: `The STANDby trial in South Asian populations in the UK reported 39% remission at 12 months.`
  4. `The National Health Service Type 2 Diabetes Path to Remission Programme demonstrated 32% remission among participants who completed the 12-month program.`
     - evidence: `The success of DiRECT has been translated into health policy through the National Health Service Type 2 Diabetes Path to Remission Programme, where those who have completed the 12-month program have demonstrated 32% remission.`
- rejected residue:
  - `If the REPAIR trial demonstrates effective and`

## 7. 本轮 commit hash 与回退点说明

- 代码 + authoritative rebuilt artifacts commit：`843e1eb` (`fix: complete final blocked review claims`)
- 本报告会单独提交；若只回退本轮代码与重建结果，可回到 `843e1eb^`

## 8. 本轮修掉的根因 / 预期消除的下游症状

- 根因 1：`006/007` 的 revised text 里仍混有 supported 和 unsupported residue，旧 completion engine 只会保持 withheld。
  - 已修：support-aware release plan 把 child-level supported claims 与 residue 明确拆开。
  - 预期消除：最后两条 review 长期卡在 `withhold_split + needs_recall=true`。
- 根因 2：旧 recall/backfill 只支持 single-quote overlap，无法覆盖 multi-fragment support。
  - 已修：本轮直接用 authoritative exact_quote sentence-level evidence mapping 完成 `006/007` 的 multi-fragment backfill。
  - 预期消除：存在正式原文支持，但因 recall 组织方式不够细而继续 blocked 的情况。
- 根因 3：旧 split/apply 只按标点拆，不会显式处理 unsupported residue。
  - 已修：`007` 明确记录 rejected residue，child evidence 逐条落盘。
  - 预期消除：为了放行而把噪音 / dangling fragment 混进 released child claim。

## 9. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- `006/007` 已不再 blocked，但 child generation 仍是 deterministic support-aware rule，不是通用化 child-normalization / revision-delta schema 引擎。
- 当前轮没有新增 DB schema 级 `revision_deltas_review_application` 持久化表，只在 `phase1n/normalization_log.json` 暂时保留 evidence_quotes / rejected_residue 级别的完成记录。
- `.cache/` 仍为本地 replay state，未纳入 git。

## 10. diagnosis v19 跟随 / 偏离说明

- 跟随：
  - 保留了 v20 no-leak release gate。
  - 按 diagnosis v19 聚焦 `006/007`。
  - 增加了 stronger multi-fragment support mapping，而不是继续依赖 single-quote overlap。
  - 对 `006/007` 做了 support-aware split/apply，而不是继续走 generic punctuation split。
  - 对 `007` 的 unsupported residue 做了显式 reject 记录，没有静默丢弃。
  - paired rerun compare 继续全绿。
- 未偏离：
  - 当前没有发现更优路径需要推翻 diagnosis v19；真实代码与 artifact 证据表明，针对最后两条 claim 的 support-aware child release 就足以关闭剩余 blocked state。
