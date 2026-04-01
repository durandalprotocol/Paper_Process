# execute-report-v24

## 1. 本轮输入需求 / PRD
- 用户要求：严格按 `diagnosis-report-v20.md` 主计划执行；先把“当前 3 篇 paper 没有 hidden same-question pair”做成机械化 artifact 证据，再据此重写 business truth；除非拿到 concrete false-negative pair 证据，否则不要盲改 `architecture_pipeline.py` / `phase2` / `phase3` 业务逻辑。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游正式产物：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v23.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v23.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v20.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 唯一 blocker：`AUDIT-V23-prd-cross-paper-goal-still-unmet`。
- 诊断主计划：先把当前 authoritative + triage surface 的 nearest-pair/shared-surface 做成 artifact 证据，再决定是否需要动 authority contract。
- 本轮目标：
  1. 给 `authoritative-snapshot` 增加 nearest-pair/shared-surface 审计导出。
  2. 用当前 authoritative snapshot 生成 `authoritative-snapshot-v24.json`。
  3. 用机械化证据判断是否存在 hidden same-question pair；若没有，则明确承认 PRD §4 / §7 仍 blocked。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 为 `authoritative-snapshot` 增加 `nearest_pair_audit` 导出。
  - 导出每个 paper pair 的最近邻 claim pairs，并写出 `shared_drugs`、`shared_anchors`、`shared_topics`、`same_theme`、candidate blocked reason、viability blocked reason、similarity。
  - 补 `Windows/gbk` 控制台下的安全打印，避免 JSON 导出因编码失败中断。
- `docs/runs/2026-03-30-quality/authoritative-snapshot-v24.json`
  - 本轮 authoritative snapshot + nearest-pair 证据文件。
- `docs/runs/2026-03-30-quality/execute-report-v24.md`
  - 本轮正式执行报告。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `ls "docs/runs/2026-03-30-quality"`
- `./.venv/Scripts/python.exe -m py_compile "paper_claim_graph/cli.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli authoritative-snapshot --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a --nearest-pair-limit 5 --claim-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826:final:004 --claim-id 9e4e43f4-9eb4-4a00-b531-bce32dac7826:final:005 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:001 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:002 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:009 --claim-id d9d50700-a37f-4efe-857a-06d0ef06ca1c:final:010 --output "docs/runs/2026-03-30-quality/authoritative-snapshot-v24.json"`
- `./.venv/Scripts/python.exe -c "...top nearest pair summary from authoritative-snapshot-v24.json..."`
- `./.venv/Scripts/python.exe -c "...probe 8600:final:002/004/005 vs 9e4e:final:005..."`

## 5. 本轮验证结果

### 5.1 当前 authoritative snapshot 仍稳定
- `phase1 / phase2 / phase3` 不带 `--force` 仍全部命中 `resume_skip`，本轮 nearest-pair 导出建立在与 v23 相同的 authoritative snapshot 上，没有重算 live Phase1。
- `authoritative-snapshot-v24.json` 的 counts 仍是：`final_claim_count=27`、`candidate_pair_count=0`、`relation_count=0`、`linked_relation_count=0`、`multi_paper_cluster_ratio=0.0`。

### 5.2 机械化 nearest-pair 证据
- 导出文件：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\authoritative-snapshot-v24.json`
- `nearest_pair_audit.reviewable_claim_count=20`，覆盖当前 authoritative + triage relation surface。
- 三个 paper pair 的 top-1 最近邻结果：
  - `8600 ↔ 9e4e`：`8600:final:003 <-> 9e4e:final:001`
    - `shared_drugs=[]`, `shared_anchors=[]`, `shared_topics=[]`, `same_theme=false`
    - candidate blocked=`no_reviewable_domain_overlap`
    - viability blocked=`disjoint_outcomes`
    - `similarity=0.051`
  - `8600 ↔ d9d5`：`8600:final:006 <-> d9d5:final:003`
    - `shared_drugs=[]`, `shared_anchors=[]`, `shared_topics=[]`, `same_theme=false`
    - candidate blocked=`no_reviewable_domain_overlap`
    - viability blocked=`disjoint_drugs`
    - `similarity=0.109`
  - `9e4e ↔ d9d5`：`9e4e:final:001 <-> d9d5:final:009`
    - `shared_drugs=[]`, `shared_anchors=[]`, `shared_topics=[]`, `same_theme=false`
    - candidate blocked=`no_reviewable_domain_overlap`
    - viability blocked=`disjoint_outcomes`
    - `similarity=0.052`

### 5.3 对 authority-gated 邻近面做了定点复核，但没有拿到 concrete false-negative pair
- 我额外直接探测了 diagnosis 指向的 `9e4e:final:005`：
  - `8600:final:002 <-> 9e4e:final:005` 与 `8600:final:005 <-> 9e4e:final:005` 虽然有 `shared_drugs=["SGLT2 inhibitors"]`、`shared_topics=["heart_failure"]`，但仍然 `shared_anchors=[]`、`same_theme=false`，`relation_viability.blocked_reason=disjoint_outcomes`。
  - `8600:final:004 <-> 9e4e:final:005` 更进一步在 candidate seeding 就被挡为 `shared_drug_without_comparable_outcome`，viability 同样是 `disjoint_outcomes`。
- 结论：当前没有证据表明 `architecture_pipeline.py` 的 authority gate 错挡了一个真实 PRD 级 same-question pair；因此我**没有**修改 `architecture_pipeline.py`。

### 5.4 antiplatelet normalization 本轮未动
- 当前 authoritative artifact 仍显示 `d9d5:final:009.relation_semantics.normalized_drugs=[]`。
- 我本轮没有修改 `phase2/relation_resolution.py` 的 antiplatelet normalization：它是 diagnosis-v20 标记的 correctness hardening，但不是当前 PRD unblock 主因；在本轮 natural boundary 内我优先先把 “是否存在 hidden same-question pair” 证据化。

## 6. 本轮 commit hash 与回退点说明
- 本轮自然边界：1 组提交。
- 回退边界：回退本轮 commit 会同时撤销 `cli.py` 的 nearest-pair 导出与编码修复，以及 `authoritative-snapshot-v24.json` / `execute-report-v24.md`。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修复了 diagnosis-v20 `step_1` 的执行缺口：把“当前 3 篇 paper 是否存在 hidden same-question pair”从口头判断变成了 authoritative artifact 级证据。
- 预期消除的下游症状：
  - 下一轮 audit 不需要再靠人工口述判断最近邻 pair；可以直接复核 `authoritative-snapshot-v24.json.nearest_pair_audit`。
  - `architecture_pipeline.py` 是否该动，已有更直接的 pair-level 证据，不必再盲改 authority contract。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- **PRD §4 / §7 仍 blocked。** 当前 business truth 仍是 `0 candidate pairs / 0 relations / 0 linked relations / 0 multi-paper clusters`，`cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`。
- 当前 nearest-pair artifact 支持 diagnosis-v20 主判断：zero surface 更像当前 3 篇 paper 的 honest corpus truth，而不是 Phase2/Phase3 漏判。
- `9e4e:final:005` 确实是 authority-gated 的邻近 surface，但本轮定点复核没有证明它能形成 same-question pair，所以不能把它当作当前 blocker 主因。
- `d9d5:final:009.normalized_drugs=[]` 仍是局部 correctness 缺口；本轮未修，且我明确承认它**不是**当前 PRD unblock 主因。
