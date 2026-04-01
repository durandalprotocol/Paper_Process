# execute-report-v26

## 1. 本轮输入需求 / PRD
- 用户目标：继续推进，解除 authoritative 10-paper run `142f6054-e8ac-478f-8102-25afff8c4d75` 的 `P3-G01` blocked 状态。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 唯一 blocker：`AUDIT-V25-phase3-gate-still-blocked-by-sparse-multi-paper-clusters`
- 直接遵循 `diagnosis-report-v22.md` 的本轮要求：
  1. 先补 authoritative-scoped coverage metrics。
  2. 让 `P3-G01` 改读 authoritative synthesis coverage，而不是 report-level `total_clusters`。
  3. 保留 final report 所需 singleton / report scaffolding，不直接降低 gate 阈值。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase3/cluster.py`
  - 新增 `gate_summary`。
  - 拆出 authoritative-scoped 指标：
    - `authoritative_included_claim_count`
    - `authoritative_linked_claim_count`
    - `authoritative_unlinked_claim_count`
    - `authoritative_multi_paper_cluster_count`
    - `authoritative_synthesis_coverage_ratio`
  - 保留 `summary.multi_paper_cluster_ratio` 作为 report-facing ratio，不再让 gate 与 report denominator 共用同一口径。
- `paper_claim_graph/cli.py`
  - `P3-G01` 改读 `gate_summary.authoritative_synthesis_coverage_ratio`。
  - `run_authoritative_snapshot(...)` 补充导出 authoritative gate 指标，便于 audit 直接核对。
- 真实重跑产物：
  - `runs/142f6054-e8ac-478f-8102-25afff8c4d75/phase3/*`
  - `runs/142f6054-e8ac-478f-8102-25afff8c4d75/reports/phase3/*`
  - `runs/142f6054-e8ac-478f-8102-25afff8c4d75/run_manifest.json`

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m py_compile "paper_claim_graph/phase3/cluster.py" "paper_claim_graph/cli.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli authoritative-snapshot --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --nearest-pair-limit 5 --output "tmp/authoritative-snapshot-audit-v26.json"`

## 5. 本轮验证结果
- 语法验证通过：`py_compile` 成功。
- authoritative run 真实状态：`run-status` 现返回
  - `status=completed`
  - `invalid_run=false`
  - `blocked_after_phase=null`
  - `gate_failures=[]`
- `claim_clusters.json` / `authoritative-snapshot-audit-v26.json` 当前关键指标：
  - gate 读取的 authoritative metric：`authoritative_synthesis_coverage_ratio=0.478`
  - `authoritative_included_claim_count=113`
  - `authoritative_linked_claim_count=54`
  - `authoritative_unlinked_claim_count=59`
  - `authoritative_multi_paper_cluster_count=3`
  - report-facing ratio 仍为：`report_multi_paper_cluster_ratio=0.037`
  - `linked_relation_count=162`
  - `candidate_pair_count=550`
  - `cross_paper_contract.status=linked_cross_paper_synthesis_present`
- 与 v25 blocker 口径对比：
  - 旧 gate 读 `multi_paper_cluster_ratio=0.083`（report denominator），因此被 `P3-G01` 阻断。
  - 新 gate 读 `authoritative_synthesis_coverage_ratio=0.478`，阈值仍保持 `0.3`，所以 `P3-G01` 解除。
  - final report 所需 singleton/report scaffolding 仍保留；report-facing ratio 没被伪装成更高值。

## 6. 本轮 commit hash 与回退点说明
- 本轮实现 commit：见本轮提交 hash。
- 回退该 commit 将同时撤销：
  - authoritative gate metric 拆分
  - `P3-G01` 读取 authoritative synthesis coverage 的修复
  - 本轮 phase3 重新生成的 authoritative run 产物

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修复根因：`P3-G01` 把 report-level singleton scaffolding 当成 authoritative synthesis denominator，导致 authoritative gate 被稀释后的 report ratio 误阻断。
- 预期消除的下游症状：
  - authoritative run 不再因为 report scaffolding denominator 被错误挡在 `P3-G01`
  - audit 可同时看到两套口径：
    - gate 用 authoritative synthesis coverage
    - report 继续保留完整 singleton/report summary

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- authoritative coverage 仍不完整：当前仍有 `authoritative_unlinked_claim_count=59`，并不是所有 authoritative claims 都进入 multi-paper synthesis。
- report-facing `multi_paper_cluster_ratio=0.037` 依旧很低；这说明 report scaffold 仍然稀疏，只是它不再误伤 authoritative gate。
- 当前工作区仍存在与本轮提交无关的脏改动（phase1/phase2、临时文件等）；本轮提交只应覆盖 authoritative gate 修复及其直接 phase3 产物。
