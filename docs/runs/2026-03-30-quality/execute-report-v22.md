# execute-report-v22

## 1. 本轮输入需求 / PRD
- 用户要求：按 `diagnosis-report-v18.md` 的 `A -> D -> B -> C(条件触发)` 执行；先做 fresh rerun、正式 accounting/report 重新锚定、补齐 residual mapping，不默认改业务分类逻辑。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游报告：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v21.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v21.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v18.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 `AUDIT-V21-fresh-rerun-invalidates-execute-report-v21-business-accounting`：重新跑 `phase1 -> phase2 -> phase3 -> run-status`，以 fresh authoritative artifacts 重写 execute 结论。
- 对应 diagnosis v18 `A`：把正式 execute/accounting 重新锚定到 fresh rerun，而不是沿用 v21 / v18 的旧统计。
- 对应 diagnosis v18 `D`：在正式结论里诚实写明当前 authoritative corpus 仍不满足 PRD §4 / §7 的 cross-paper goal；不能把“lane 打开”包装成“业务目标已解决”。
- 对应 diagnosis v18 `B`：逐条核对 triage / needs_contract_change 的 downstream mapping；只有找到 concrete false-negative pair 才触发 `C`。

## 3. 本轮实际修改的代码范围
- `docs/runs/2026-03-30-quality/execute-report-v21.md`
  - 增加失效更正说明，明确 v21 第 5 节不再代表 fresh authoritative truth。
- `docs/runs/2026-03-30-quality/execute-report-v22.md`
  - 新增 fresh rerun、authoritative accounting、triage/downstream mapping、PRD 结论与回退说明。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git rev-parse --short HEAD`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...phase1 authority categories..."`
- `./.venv/Scripts/python.exe -c "...phase2 relation output summary..."`
- `./.venv/Scripts/python.exe -c "...phase3 authoritative output summary..."`
- `./.venv/Scripts/python.exe -c "...triage + needs_contract_change downstream mapping..."`

## 5. 本轮验证结果
- `run-status`：`status=completed`、`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`。
- fresh `phase1f/final_claims.json`：
  - `full_final_claim_count=30`
  - `excluded_by_category`: `needs_authoritative_triage=4`、`needs_contract_change=4`、`safe_to_exclude_from_cross_paper=5`
  - `excluded_by_lane`: `triage_reviewable=4`、`excluded=9`
  - 当前 fresh triage claim 是：
    - `9e4e...:final:004`
    - `9e4e...:final:005`
    - `d9d5...:final:002`
    - `d9d5...:final:009`
  - 这次 fresh rerun 中，diagnosis v18 点名的 `d9d5...:final:009` **不再是** `needs_contract_change`，而是 `triage_reviewable`；fresh `needs_contract_change` 尾部是 `8600...:final:011`、`8600...:final:012`、`d9d5...:final:001`、`d9d5...:final:010`。
- fresh `phase2/cross_paper_relations.json`：
  - `candidate_pair_count=0`
  - `relation_count=0`
  - 没有任何 `AGREE / CONTRADICT / REFINE / INDEPENDENT` relation 落地。
  - pair-level fresh truth：
    - `8600... <-> 9e4e...`：`selected_candidate_count=0`、`reviewable_candidate_count=0`；blocked reasons 为 `relation_authority_excluded=66`、`no_reviewable_domain_overlap=23`、`shared_drug_without_comparable_outcome=7`。
    - `8600... <-> d9d5...`：`selected_candidate_count=0`、`reviewable_candidate_count=0`；blocked reasons 为 `relation_authority_excluded=40`、`no_reviewable_domain_overlap=80`。
    - `9e4e... <-> d9d5...`：`selected_candidate_count=0`、`reviewable_candidate_count=0`；blocked reasons 至少包含 `relation_authority_excluded=56`、`no_reviewable_domain_overlap=24`。
- fresh `phase3/claim_clusters.json` / `reports/phase3/final-output.json`：
  - `cluster_count=30`
  - `relation_count=0`
  - `linked_relation_count=0`
  - `independent_relation_count=0`
  - `multi_paper_cluster_ratio=0.0`
  - `cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`
  - rationale 明确是：fresh authoritative relation payload 在 inclusion + candidate seeding 后仍然没有任何 reviewable cross-paper pair。

### 5.1 triage / residual downstream mapping
| claim | fresh authority state | downstream mapping | fresh conclusion |
|---|---|---|---|
| `9e4e...:final:004` | `triage_reviewable` / `needs_authoritative_triage` | 仅进入 `8600↔9e4e` blocked audit；样例均为 `shared_drug_without_comparable_outcome`（对 `8600...:001/:002/:004`） | 没有 selected pair；没有 concrete false-negative pair 证据 |
| `9e4e...:final:005` | `triage_reviewable` / `needs_authoritative_triage` | 进入 `8600↔9e4e` blocked audit；样例为 `no_reviewable_domain_overlap`（对 `8600...:001`） | 没有 selected pair；仍未形成可比较 same-question surface |
| `d9d5...:final:002` | `triage_reviewable` / `needs_authoritative_triage` | 进入 `8600↔d9d5` 与 `9e4e↔d9d5` blocked audit；样例分别是 `no_reviewable_domain_overlap` 与 `relation_authority_excluded` / `no_reviewable_domain_overlap` | 没有 selected pair；输出仍指向题域不相交 |
| `d9d5...:final:009` | `triage_reviewable` / `needs_authoritative_triage` | fresh rerun 已进入 triage lane，但 `selected_target_claim_counts={}`、全局 `candidate_pair_count=0`，导出 surface 没有留下它的 selected/blocked 样例 | 没有任何证据表明它被误藏成 same-question false negative；本轮未触发 C |
| `d9d5...:final:010` | `excluded` / `needs_contract_change` | 在 `8600↔d9d5` blocked audit 中以 `relation_authority_excluded` 出现 | residual authority tail 仍在，但不是当前 PRD blocker 主因 |

## 6. 本轮 commit hash 与回退点说明
- 本轮自然边界提交：文档与 fresh accounting 修正 1 组提交。
- 回退边界：回退本轮 commit 可同时撤销 `execute-report-v21.md` 更正说明与 `execute-report-v22.md`。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修了 diagnosis v18 `root_cause_1`：正式 execute 结论重新锚定到 fresh rerun authoritative artifacts，不再沿用 v21 的 stale accounting。
- 对 diagnosis v18 `root_cause_3` 做了 fresh 复核：`d9d5...:final:009` 的 authority 状态已经变化为 `triage_reviewable`；当前 residual `needs_contract_change` 尾部转移到 `d9d5...:final:010`（以及 `d9d5...:001`、`8600...:011/:012`）。
- 预期消除的下游症状：下一轮 audit 不应再因 v21 的 stale `triage/pair/relation` 统计而绕过 execute 报告才能复核当前 authoritative state。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- PRD §4 / §7 blocker 仍在，而且 fresh truth 比 diagnosis v18 更严格：当前 authoritative corpus 现在是 **`0 reviewable pairs / 0 relations / 0 linked relation / 0 multi-paper cluster`**，不是 v18 当时记录的 `3 reviewable pairs / 3 INDEPENDENT`。
- 这意味着当前 fresh authoritative surface 上，连“independent-only weak overlap”都没有稳定复现；本轮必须以最新 artifacts 为准，不能继续沿用 v18 或 v21 的旧业务说法。
- 本轮没有找到任何 concrete same-question pair 被误判为 `INDEPENDENT` 或被错误挡在 relation semantics 之前，因此 diagnosis v18 的 `C` **未触发**；我没有改 `paper_claim_graph/phase2/relation_resolution.py` 或其他业务分类代码。
- `d9d5...:010` 等 `needs_contract_change` 尾部仍存在，但 fresh rerun 没证明它们能形成新的 selected/relation-qualified pair；继续盲改 authority/classification 逻辑没有证据支撑。
