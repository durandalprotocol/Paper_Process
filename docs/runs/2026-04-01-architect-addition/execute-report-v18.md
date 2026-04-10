# execute-report-v18

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- 用户目标：继续 `architect-addition`，直到 audit 按 PRD / acceptance 放行
- 直接上游报告：
  - `docs/runs/2026-04-01-architect-addition/execute-report-v17.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v17.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v16.md`
- 本轮实际遵循的 PRD / acceptance 约束：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/index.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-merge-refinement.md`
  - `human_input_doc/2026-04-01-architect-addition/FinalClaimExtract/FinalClaimExtract-review-application.md`

## 2. 本轮重点目标与 audit / diagnosis 输入

- 直接 blocker：`AUDIT-024`
- 主计划输入：`diagnosis-report-v16.md`
- 本轮采用的 singleton ReviewApplication 合同：
  - singleton 的 authoritative merge surface 仍允许保留 v17 的 deterministic merge passthrough；
  - 但 singleton 的 `review_results / review_notes / reviewed_claims` 由 ReviewApplication 持有；
  - same-head 稳定性继续依赖现有 L2 replay cache，而不是再把 review 输出回写成 merge-layer passthrough。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 删除 singleton live review 成功后把 `final_claim_text` 强制改回 `merged_claim.claim_text`、把 `review_note` 强制改成模板字符串的覆盖逻辑。
  - 明确写下注释：singleton reviewed surface 归 ReviewApplication 所有；same-head 稳定性由 L2 cache 保证，不再靠 merge-layer 覆盖 review 结果。
  - 新增 `_singleton_review_metadata_overrides(...)`：对 singleton review 的 `quality_flags` 做确定性 metadata 收敛，当前覆盖：
    - protocol / ongoing / prospective 类 flag -> `claim_type=methodological`
    - direction 不适用 / unsupported 类 flag -> `direction=neutral`
    - significance 不适用 / unsupported 类 flag -> `sig_flag=not_applicable|not_reported`
    - methodological 时同步收敛 `strength=preliminary`
  - `_project_final_claim(...)` 现在接受 `review_metadata_overrides`，让 `reviewed_claims/final_claims` 的结构字段与 review 语义一起落盘，不再只沿用 merge metadata。

## 4. 本轮实际运行的真实命令

- `git status --short --branch`
- `git log --oneline --decorate -8`
- `git diff --stat`
- `python -m compileall "paper_claim_graph/phase1/architecture_pipeline.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v18.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v18.json`
- `python - <<'PY' ...` 验证 singleton review 语义一致性：
  - 检查 `decision=revise && final_claim_text == merged_claim_text` 的 review_id 列表
  - 检查 review note 是否还残留 generic deterministic-preservation 模板
  - 抽样输出 `merged_claim_text / reviewed_claim_text / note / claim_type / direction / sig_flag`

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `phase1 --force` 真实成功。
- `docs/runs/2026-04-01-architect-addition/repro-compare-v18.json`：`all_match=true`。
- `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v18.json`：`all_match=true`。
- same-head proof 仍保持闭合，覆盖：
  - `clean_text_structural_view`
  - `fused_chunks`
  - `raw_claims`
  - `phase1_claims`
  - `phase1c_merged_claims`
  - `phase1d_review_results`
  - `phase1d_review_notes`
- singleton review semantic consistency 检查结果：
  - `revise_same_text_review_ids=[]`
  - `generic_note_review_ids=[]`
  - 样例 `review:001 / review:002 / review:003` 已显示：
    - `review_notes.note` 为实质性 review rationale；
    - `reviewed_claims.claim_text` 已改为 live reviewed text；
    - `claim_type/direction/sig_flag` 已与 review flags 对齐收敛，不再继续保留明显错误的 merge metadata。

## 6. 本轮 commit hash 与回退点说明

- 代码 + authoritative rebuilt artifacts commit：`83b7e31` (`fix: restore singleton review application ownership`)
- 本报告会单独提交；若只回退本轮代码与重建结果，可回到 `83b7e31^`

## 7. 本轮修掉的根因 / 预期消除的下游症状

- 根因 1：singleton same-head 稳定化被放错边界，merge-layer deterministic passthrough 越权覆盖了 ReviewApplication output。
  - 已修：singleton live review 成功后，不再把 review-owned `final_claim_text / review_note` 覆盖回 merge passthrough。
  - 预期消除：generic singleton preservation note；`decision=revise` 但 reviewed text 不变的假修复表象。
- 根因 2：`review_results / review_notes / reviewed_claims` 没有按一个 review-owned active set 一起收敛。
  - 已修：reviewed claim projection 现在接收 review metadata overrides；singleton reviewed surface 与 review note / decision 同步落盘。
  - 预期消除：phase1d 三组 surface 彼此不同步，dedup/graph 消费到 mislabeled reviewed claim。
- 根因 3：v17 把 review 语义误当成 stability 风险源，忽略了已有 L2 replay cache。
  - 已修：明确采用“live singleton review owns reviewed surface, cache owns stability”的合同。
  - 预期消除：以后再通过 merge-layer 特判去覆盖 review 结果的责任漂移。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮 metadata 收敛仍是 singleton review flag 驱动的 deterministic override，不是完整的 review-structured schema 扩展；如果 audit 继续要求 ReviewApplication 显式产出更完整的 revised structured fields，后续还需要继续扩展。
- audited paper 的 12 个 cluster 全是 singleton；本轮没有新增 multi-claim review contract 证明。
- `.cache/` 继续只作为本地 replay surface，未纳入 git。
- live embedding 首轮 transport 可用性风险仍存在；本轮未改变 embedding 首轮网络依赖。

## 9. diagnosis v16 跟随 / 偏离说明

- 跟随：
  - 采用了 diagnosis v16 推荐的首选路径：persist substantive live singleton review outputs。
  - 按 diagnosis 要求修了 `_review_with_l2()` 的 ownership 问题。
  - 按 diagnosis 要求补上 phase1d persistence 一致性，让 reviewed claim 不再只继承 merge metadata。
  - 按 diagnosis 要求重新跑 paired authoritative rebuild，并重新证明 compare 仍绿。
- 轻微扩展：
  - diagnosis 只要求恢复 review ownership；本轮额外把 singleton metadata 也做了 deterministic 收敛，因为真实 cached review note 已经持续指出 `claim_type/direction/sig_flag` 错配，只恢复 text/note 还不够让 reviewed claim 真正变成可放行对象。
