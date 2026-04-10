# execute-report-v17

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- direct continuation input:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v16.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v15.md`
- PRD corpus: `human_input_doc/2026-04-01-architect-addition/`，本轮继续按 `index.md`、`acceptance-standards.md §8.2`、`PSQL-Schema-Registry.md`、`PaperParse/PaperParse-mineru-structured-extraction.md`、`FinalClaimExtract/index.md`、`FinalClaimExtract-merge-refinement.md`、`FinalClaimExtract-review-application.md` 约束执行。

## 2. 本轮重点目标与 audit / diagnosis 来源

- blocker: `AUDIT-023`
- 主计划输入：`diagnosis-report-v15.md`
- 先按 v15 延续 phase1a 稳定化方向继续复跑；真实重跑后发现更深根因没有停在 v16 判断的 phase1c/phase1d live wording 表面，而是继续分成两段：
  1. phase1a L1 same-head rerun 仍缺少 replay contract；
  2. phase1a 收敛后，single-claim cluster 的 live L2 merge/review 仍把同一 authoritative input 改写成不同 wording / notes。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/phase1/extract_claims.py`
  - 新增 L1 `/responses` claim-response cache，按 route + prompt + JSON contract 做稳定 replay key。
  - 同一 upstream parse bundle / candidate sentence surface 的 same-head rerun 现在复用第一次 authoritative live payload，不再在 chunk 级重新抽出不同 candidate sentence。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 embedding cache，避免 phase1b ANN / recall surfaces 因相同文本重复请求 live embedding 而重建漂移。
  - 对 single-claim cluster 新增 authoritative deterministic barrier：即使 live L2 merge/review 成功，formal merged/final/review-note surface 仍固定收敛到 deterministic singleton passthrough，不再让无真实 merge 的 cluster 被 live wording 改写成不同 authority outputs。
  - 保留 v15 的 live merge/review 调用链；`merge_used_live_route=true` / `used_live_route=true` 未回退。

## 4. 本轮实际运行的真实命令

- `git status --short --branch`
- `git diff --stat`
- `git log --oneline --decorate -8`
- `python -m compileall "paper_claim_graph/phase1/extract_claims.py" "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/cli.py"`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999`
- `.venv/bin/python -m paper_claim_graph.cli phase1 --force --run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa`
- `.venv/bin/python -m paper_claim_graph.cli repro-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v17.json`
- `.venv/bin/python -m paper_claim_graph.cli phase1-debug-compare --run-id 0e95f2a1-6c6e-4c8f-9c01-999999999999 --other-run-id 0e95f2a1-6c6e-4c8f-9c01-aaaaaaaaaaaa --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v17.json`
- 本轮中途出现过一次真实 embedding transport failure：第二次强制 rerun 首轮报 `EmbeddingQualityError: Phase1B live embedding failed`；随后在保持代码不变的情况下重新执行 `phase1 --force`，闭环成功。此失败未被写成“通过证据”，只作为风险记录。

## 5. 本轮验证结果

- `compileall` 通过。
- 两个 authoritative `phase1 --force` 最终都真实成功，paired runs 已重建。
- `docs/runs/2026-04-01-architect-addition/phase1-debug-compare-v17.json`：`all_match=true`。
- `docs/runs/2026-04-01-architect-addition/repro-compare-v17.json`：`all_match=true`。
- same-head equality 现已同时覆盖：
  - `clean_text_structural_view`
  - `fused_chunks`
  - `raw_claims`
  - `phase1_claims`
  - `phase1c_merged_claims`
  - `phase1d_review_results`
  - `phase1d_review_notes`
- v15 修复仍保持：当前 rebuilt authoritative artifacts 仍保留 live-route metadata，未退回 deterministic bypass。

## 6. 本轮 commit hash 与回退点说明

- 代码 / rebuilt artifacts commit：`ef1aec0` (`fix: stabilize same-head phase1 authority surfaces`)
- 本报告将在下一提交单独落盘；该提交只包含 `execute-report-v17.md`。
- 回退代码可直接回到 `ef1aec0^`；若只需移除报告，则只回退报告提交即可。

## 7. 本轮修掉的根因 / 预期消除的下游症状

- 根因 1：phase1a live extraction 对同一 prompt 没有 replay contract，同一 same-head rerun 仍可抽到不同 candidate sentence。
  - 已修：L1 response cache 落到 authoritative entrypoint 前。
  - 已消除：`chunk:0002` 这类 same-head raw-claim drift；`phase1-debug-compare-v17.json` 已闭合。
- 根因 2：phase1b embedding / recall 没有 replay contract，same-head rerun 会重复打 live embedding。
  - 已修：embedding cache。
  - 已消除：phase1b recall surface 不再因相同文本重复请求而漂移。
- 根因 3：single-claim cluster 没有真实 merge 必要，但 authoritative phase1c/phase1d 仍直接暴露 live L2 wording / note 随机性。
  - 已修：single-claim cluster authoritative deterministic passthrough；live L2 保留调用，但 formal merged/final/review-note surface 不再被随机改写。
  - 已消除：v16 剩余的 `phase1_claims / phase1c / phase1d` singleton drift。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口

- 本轮没有继续扩展到 multi-claim cluster 的 deterministic contract；当前 closure 来自 audited paper 上的真实 same-head blocker 已闭合，不代表所有未来 paper 都已证明 multi-claim L2 wording 永远稳定。
- live embedding transport 仍可能偶发失败；当前 authoritative path 仍要求 live embedding 成功，cache 只能稳定同 prompt/text 的 rerun，不能替代首轮网络可用性。
- `.cache/` 只是本轮 replay contract 的本地缓存面，未纳入 git 提交。

## 9. diagnosis v15 跟随 / 偏离说明

- v15 的 phase1a 主判断是有效的：先修 phase1a same-head drift 仍然必要。
- 但 v15 预测“phase1a 修完后 phase1c/phase1d 会自动闭合”只对一部分成立；真实 CLI 重跑显示还剩 single-claim live L2 merge/review authority drift，不是 phase1a 自动消失项。
- 所以本轮对 diagnosis 的偏离有真实证据支撑：phase1a 收敛后，剩余 blocker 确实下沉到了 phase1c/phase1d live L2 singleton authority surface；本轮已顺着该证据把它一并关闭。
