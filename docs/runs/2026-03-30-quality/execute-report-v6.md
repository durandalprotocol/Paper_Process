# execute-report-v6

## 1. 本轮输入需求 / PRD
- 用户续跑要求：继续 `architecturePRD-v2` 对齐执行，直接基于当前工作区收尾，形成可审计产物。
- 最高约束：`human_input_doc/20260328-quality_/architecturePRD-v2.md`
- 审计输入：`docs/runs/2026-03-30-quality/audit-report-v5.md`
- 诊断输入：`docs/runs/2026-03-30-quality/diagnosis-report-v2.md`

## 2. 本轮重点目标与输入来源
- 按 diagnosis step_2~step_7 收口真实活跃 L1 route 口径，并把 `Phase1B/1C/1D` 接到真实 Phase1→Phase2→Phase3 链路。
- 解决 audit/diagnosis 明确点名的两类执行阻断：
  - `B2`：route metadata / provider evidence 必须围绕真实活跃 `openai-compatible/chat.completions`
  - `B5`：当前工作区修改必须重新绑定到新 run 证据
- 同时补上本轮实际跑 CLI 时暴露的兼容问题：
  - `phase2` 仍按原始 `raw` gate 口径拦截新的 final-claim surface
  - `phase2` gate 仍按旧 manifest 计数校验，导致新 final-claim count 被误判

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 1B/1C/1D 编排：embedding、coverage gap、cluster recall、L2 merge、L2 review、final claim/evidence/entity 投影。
- `paper_claim_graph/cli.py`
  - 接入 `run_architecture_pipeline()`。
  - Phase1 真实落盘 `graph/phase1/phase1b.json`、`phase1c.json`、`phase1d.json`。
  - 每篇 `phase1/extraction.json` 同时保留 `raw_*` 与 `phase1b/1c/1d` / `final_*` surface。
  - Phase2/Phase3 加载 final-claim surface。
  - 修正 `phase2` 前置 gate：继续用 `raw_*` 做 Phase1 质量校验，但让 Phase2 实际消费 `final_*`。
  - 修正 `phase2` gate 计数：按当前 final claims/evidences 实际装载数量校验，不再使用旧 raw gate metrics。
- `paper_claim_graph/config.py`
- `paper_claim_graph/providers/llm_router.py`
- `paper_claim_graph/phase1/extract_claims.py`
  - 补齐 `model_role`、`transport_surface`、`embeddings` surface 等 route metadata，统一 provider-summary / route evidence 口径。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 让 Phase2 识别 `phase1b_cluster_id` / `merged_claim_id`；收紧 drug-only pair 条件；避免继续把共享 drug 当作成功证据。
- `paper_claim_graph/phase3/cluster.py`
- `paper_claim_graph/phase3/final_output.py`
- `paper_claim_graph/phase3/review_report.py`
  - 改为消费 final-claim universe / review notes，并补充 coverage 统计。

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli provider-summary`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`

## 5. 本轮验证结果
- `compileall`：通过。
- `provider-summary`：确认真实活跃 L1 仍为 `gemini-3-flash-preview`，接入面为 `openai-compatible/chat.completions`；L2 为 `openai-compatible/responses`；Embedding 为 `openai-compatible/embeddings`。
- `phase1`：完成并真实落盘：
  - `runs/26aae9f0-0558-4598-920e-fcfaff352f1a/graph/phase1/phase1b.json`
  - `runs/26aae9f0-0558-4598-920e-fcfaff352f1a/graph/phase1/phase1c.json`
  - `runs/26aae9f0-0558-4598-920e-fcfaff352f1a/graph/phase1/phase1d.json`
  - 每篇 `phase1/extraction.json` 已包含 `raw_claims/raw_evidences/raw_entities` 与 `phase1b/phase1c/phase1d`。
  - manifest `embedding_stats={attempted:100, batched_calls:2, fallback_count:100}`；真实 embedding 调用因 401 退回 hash fallback，但 1B/1C/1D 产物链已真实进入 run。
- `phase2`：真实 CLI 入口已跑通，Phase2 gate 通过；当前 `relations.json.summary.relation_count=0`，warning=`P2-G05-no-semantic-links`。
- `phase3`：真实 CLI 入口已运行并落盘 `clusters.json / matrix.json / controversy-report.json / review-report.json / final-output.json`；最终 run 因 `P3-G01-no-semantic-links` 被标记 blocked。
- `run-status`：当前 run=`26aae9f0-0558-4598-920e-fcfaff352f1a` 为 `blocked`，`blocked_after_phase=phase3`，原因是 `P3-G01-no-semantic-links`。

## 6. 本轮 commit hash 与回退点说明
- `bcefb56c514cce75ae1f43c415266443c784b25a`
  - 回退边界：Phase1 architecture pipeline 接线、route metadata 收口、Phase2/Phase3 final-surface 消费、Phase2 gate 兼容修正。

## 7. 本轮修复的根因 / 预期消除的下游症状
- 修掉了 route evidence 错位：后续 audit 不会再拿非活跃 provider surface 当主证据。
- 修掉了 Phase1→Phase2 的 surface 断层：`1B/1C/1D` 已真实落盘并被 `phase2/phase3` 入口消费。
- 修掉了新 final surface 触发的执行兼容问题：
  - `phase2` 不再因为 `raw_*` gate 与 `final_*` surface 混用而直接拦截
  - `phase2` gate 不再拿旧 raw claim count 误判新 final claim count
- 预期自动消除的下游症状：
  - 审计时可以直接核查 `phase1b/phase1c/phase1d` 真实产物是否存在
  - `Phase2/Phase3` 不再消费旧 raw claim 面

## 8. 仍未解决的问题 / 风险 / 缺口
- 本轮没有达到 PRD 最终通过：`phase3` 仍因 `P3-G01-no-semantic-links` blocked，当前仍无跨论文 semantic links。
- `phase2` 当前 `relations.json` 为空，说明虽然已切到 final-claim surface，但还没有形成真正多论文关系。
- `phase1b` embedding live path 未成功：OpenRouter embedding 返回 401，当前 run 退回 hash embedding fallback；因此 1B 虽进入链路，但 embedding 质量仍非目标态。
- `phase1d` 产出的 final entities 数量明显偏高（如单 paper 54），当前只是保证链路与审计产物可落盘，尚未完成 final entity 去重/收敛优化。
