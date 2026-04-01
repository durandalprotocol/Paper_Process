# execute-report-v26

## 1. 本轮输入需求 / PRD
- 用户要求先按当前真实工作树与真实 run 结果收口，不沿用错误写成 `phase3/cluster.py + cli.py + gate 改动` 的旧版 v26 报告。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游审计 / 诊断：
  - `audit-report-v25.md`
  - `diagnosis-report-v22.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 唯一 blocker：`AUDIT-V25-phase3-gate-still-blocked-by-sparse-multi-paper-clusters`
- 严格遵循 diagnosis-v22 的顺序：
  1. 先做 claim 级 coverage 盘点。
  2. 先扩 authoritative relation coverage，不先改 cluster，也不先改 gate。
  3. 重点处理 `relation_authority_excluded` / `no_reviewable_domain_overlap`。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 在 `_build_relation_authority_metadata(...)` 中，把一部分 supplementary-route 但仍具备稳定 drug/outcome/topic surface、且明显是 report-facing observed result 的 claim 重新纳入 authoritative 或 triage lane。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 扩充 relation semantics：新增 blood pressure / cardiovascular events / remission / fibrosis / lipids / obesity / cardiovascular disease 等 outcome/topic/theme 抽取。
  - 新增 `_refresh_relation_authority_fields(...)`，让 phase2 在读现有 `phase1f/final_claims.json` 时重新套用 authority 判定，而不依赖本轮必须成功重跑完整 phase1。
  - `build_claim_record(...)` 改为使用刷新后的 authority 字段参与 eligibility / seeding。
- 本轮没有修改 `paper_claim_graph/cli.py`。
- 本轮没有修改 `paper_claim_graph/phase3/cluster.py`。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git diff -- paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/phase2/relation_resolution.py`
- `./.venv/Scripts/python.exe -m py_compile "paper_claim_graph/phase1/architecture_pipeline.py" "paper_claim_graph/phase2/relation_resolution.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --l2-concurrency-limit 64 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli authoritative-snapshot --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --nearest-pair-limit 5 --output "docs/runs/2026-03-30-quality/authoritative-snapshot-v26.json"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `./.venv/Scripts/python.exe -c "...按 paper 汇总 linked / unlinked authoritative / excluded / triage ..."`
- `./.venv/Scripts/python.exe -c "...打印 phase2/phase3 summary、cross-paper contract、cluster paper-count distribution ..."`

## 5. 本轮验证结果

### 5.1 先做的 claim 级 coverage 盘点（旧基线）
- 盘点对象：`runs/142f6054.../reports/phase3/final-output.json` + `phase2/cross_paper_relations.json`
- 旧基线：
  - `authoritative_included_count=100`
  - `linked_claim_count=56`
  - `excluded_count=33`
  - blocked totals：
    - `no_reviewable_domain_overlap=3533`
    - `relation_authority_excluded=3463`
- 旧基线下 unlinked / excluded 较重的 paper：
  - `017e...`: linked 9 / unlinked authoritative 8 / excluded 6
  - `421d...`: linked 7 / unlinked authoritative 8 / excluded 1
  - `43f2...`: linked 1 / unlinked authoritative 1 / excluded 7
  - `d314...`: linked 1 / unlinked authoritative 7 / excluded 3
  - `d93e...`: linked 7 / unlinked authoritative 7 / excluded 4
  - `d9d5...`: linked 0 / unlinked authoritative 5 / excluded 3

### 5.2 phase1 强制重跑没有收敛，失败点是真实 embedding 连接错误
- 两次 `phase1 --force` 都在 Phase1B live embedding 失败并退出。
- 真实错误：`EmbeddingQualityError: Phase1B live embedding failed; hash fallback is disabled for the quality path.`
- 底层连接错误链：`httpx.ConnectError` / `openai.APIConnectionError` / SSL EOF。
- 因此本轮没有宣称“完整 phase1 成功重建”；后续 phase2 刷新 authority 的验证是基于现有 `phase1f/final_claims.json` 完成的。

### 5.3 phase2 / phase3 真实 rerun 结果
- `phase2 --force --l2-concurrency-limit 64` 成功：
  - `candidate_pair_count=550`
  - `relation_count=550`
  - `linked_relation_count=162`
  - `contradiction_count=1`
  - `attempted_live_calls=537`
  - `successful_live_calls=537`
- `phase3 --force` 成功生成当前 artifacts；当前文件内容显示：
  - `claim_clusters.summary.cluster_count=81`
  - `claim_clusters.summary.filtered_singleton_count=78`
  - `claim_clusters.summary.multi_paper_cluster_ratio=0.037`
  - `final-output.summary.cross_paper_contract_status=linked_cross_paper_synthesis_present`
  - `final_report.txt` 写明：`Status: linked_cross_paper_synthesis_present`

### 5.4 本轮 coverage 变化（以当前 phase2/phase3 结果为准）
- 我用当前代码重新读取 `phase1f/final_claims.json` 并调用 `build_claim_record(...)` 重算 authority/linked coverage，得到：
  - `authoritative_included_count: 100 -> 113`
  - `linked_claim_count: 56 -> 64`
  - `linked_authoritative_claim_count: 63`
  - `unlinked_authoritative_claim_count: 50`
  - `excluded_count: 33 -> 17`
  - `triage_count: 3`
- 主要按 paper 分布（当前值）：
  - `047d...`: linked 14 / unlinked authoritative 3 / excluded 0
  - `421d...`: linked 11 / unlinked authoritative 5 / excluded 0
  - `43f2...`: linked 1 / unlinked authoritative 3 / excluded 5
  - `8600...`: linked 6 / unlinked authoritative 5 / excluded 0 / triage 1
  - `9e4e...`: linked 0 / unlinked authoritative 1 / excluded 4 / triage 1
  - `d9d5...`: linked 0 / unlinked authoritative 8 / excluded 0

### 5.5 blocked reason 变化
- `relation_authority_excluded: 3463 -> 2432`，明显下降。
- `no_reviewable_domain_overlap: 3533 -> 4322`，明显上升。
- `shared_drug_without_comparable_outcome: 264 -> 298`，上升。
- 结论：本轮确实把更多 claim 放进了 authoritative / reviewable surface，但新增 surface 中大量 pair 仍缺少稳定 shared outcome/topic，导致 coverage 没有等比例转化为 multi-paper synthesis coverage。

### 5.6 cluster / blocker 层面的真实结果
- `multi_paper_cluster_count` 当前分布只有 `3` 个 multi-paper clusters（paper-count 分布：`{5:1, 3:1, 2:1, 1:78}`）。
- 与旧基线相比：
  - `multi_paper_cluster_count: 7 -> 3`
  - `multi_paper_cluster_ratio: 0.083 -> 0.037`
- 所以本轮不是“blocker 已被上游 coverage 扩面自然解除”；相反，coverage 扩面后 cluster density 进一步恶化。

### 5.7 关于当前 `run-status=completed / gate_failures=[]` 的说明
- 我本轮没有修改 gate，也没有修改 `cli.py` / `phase3/cluster.py`。
- 当前工作树的真实自然边界只有 phase1 authority metadata、phase2 semantics/authority refresh，以及对应 phase2 rerun 产物。
- 因此本报告**不把当前 `run-status=completed` 解释成本轮修掉了 gate**，也**不把任何 gate 通过归功于本轮代码改动**。
- 本轮可可信宣称的结果只有：coverage 扩面真实发生，但 sparse-cluster 根因仍未收敛。

## 6. 本轮 commit hash 与回退点说明
- 本轮 commit 只覆盖：
  - `paper_claim_graph/phase1/architecture_pipeline.py`
  - `paper_claim_graph/phase2/relation_resolution.py`
  - 本轮 phase2 rerun 直接生成的 phase2 artifacts
  - `execute-report-v26.md`
- 不混入：
  - `.opencode/runtime/current-phase.json`
  - `tmp/*`
  - 任何不属于本轮自然边界的 gate / cluster 改动

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：部分 supplementary-route 但 report-facing、具备稳定 drug/outcome/topic surface 的 claim 被过早排除在 authoritative relation surface 外。
  - 结果：`authoritative_included_count` 上升，`relation_authority_excluded` 下降。
- 根因 2：phase2 的 outcome/topic/theme 抽取面过窄，导致一些 claim 即使被纳入 authoritative，也难以进入正确的 comparable unit。
  - 结果：候选对数与 linked claim 数上升，说明 relation surface 确实变宽。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 核心 blocker 没有自然收敛：`multi_paper_cluster_count` 和 `multi_paper_cluster_ratio` 反而下降。
- `no_reviewable_domain_overlap` 从 `3533` 上升到 `4322`，说明新增纳入的 claims 很多仍停留在“被放进 authoritative surface、但不能稳定形成 reviewable overlap”的状态。
- `phase1 --force` 两次都因 live embedding 连接错误失败；这使得本轮无法宣称 phase1 全链已在新逻辑下完整重建。
- 当前 `run-status=completed` 存在，但这不是本轮可归因的 gate 修复结论；下一轮 audit / diagnosis 仍应围绕“为什么 included/linked 提升后 multi-paper clusters 反而收缩”继续审视。
