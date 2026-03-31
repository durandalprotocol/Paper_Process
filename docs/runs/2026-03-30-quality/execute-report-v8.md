# execute-report-v8

## 1. 本轮输入需求 / PRD
- 用户要求：继续当前 quality execute 轮次，直接执行，不等待人工确认。
- PRD：`human_input_doc/20260328-quality_/architecturePRD-v2.md`
- 验收标准：`human_input_doc/20260328-quality_/20260328-quality-v3.md`、`human_input_doc/20260328-quality_/20260328-quality.md`
- 审计输入：`docs/runs/2026-03-30-quality/audit-report-v7.md`
- 诊断主计划输入：`docs/runs/2026-03-30-quality/diagnosis-report-v4.md`

## 2. 本轮重点目标与对应输入来源
- 严格按 diagnosis v4 serial critical path 执行 step_1 ~ step_4。
- 先用低成本 live probe 证明真实 EMBEDDING route 是否仍 401。
- probe 通过后，同轮立刻 rerun 完整 phase1，拿真实 `phase1b/1c/1d` 与 `papers/*/phase1/extraction.json` 新产物。
- 在真实 rerun 产物上证明 producer relation metadata 已落盘，再 rerun phase2 / phase3 重测 B2。

## 3. 本轮实际修改的代码范围
- 无代码改动。
- 本轮主任务是按 diagnosis v4 完成真实探测、真实 rerun 和真实产物复核；当前刷新后的输入面尚未证明新的 phase2 代码缺陷，故没有为制造非真实 link 去做下游补丁化修改。

## 4. 本轮实际运行的真实命令
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli provider-summary`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli embedding-live-probe`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...build_claim_record / explain_relation_viability on refreshed artifacts..."`

## 5. 本轮验证结果
- step_1 / embedding probe：通过。
  - `provider-summary` 仍指向 `Openrouter / openai-compatible/embeddings / openai/text-embedding-3-large`。
  - `embedding-live-probe` 返回 `ok=true`、`fallback_count=0`、`vector_dimensions=3072`，真实 EMB live route 已不再 401。
- step_2 / full phase1 rerun：通过。
  - 新 `graph/phase1/phase1b.json.generated_at=2026-03-31T11:44:58Z`。
  - `embedding_stats={attempted:100, batched_calls:4, fallback_count:0, degraded:false, error:""}`。
  - 新 `graph/phase1/phase1d.json.generated_at=2026-03-31T11:44:58Z`，run-status 变为 `completed`。
- step_3 / producer metadata real file-surface proof：通过。
  - `papers/860.../phase1/extraction.json` 与 `papers/9e4.../phase1/extraction.json` 已写出 `canonical_drugs` / `therapy_classes` / `relation_semantics`。
  - `860...:final:006` 现已落盘 `outcomes=["medication_beliefs"]` 与 `relation_semantics.outcome_anchors=["medication_beliefs"]`。
  - `9e4...:final:002` 现已落盘 `canonical_drugs=["SGLT2 inhibitors"]`、`relation_semantics.outcome_anchors=["cardiac_structure"]`。
- step_4 / rerun phase2 + phase3：未闭环。
  - 新 `relations.json.generated_at=2026-03-31T11:59:19Z`，但 `candidate_pair_count=0`、`relation_count=0`。
  - 新 `clusters.json.generated_at=2026-03-31T11:59:21Z`，但 `multi_paper_cluster_ratio=0.0`、`linked_relation_count=0`。
  - `phase3` 真实退出：`RuntimeError: Phase3 hard gates failed: P3-G01-no-semantic-links`。
- 刷新后输入面的直接分析：
  - 真实 refreshed artifacts 上共有 `25` 条 final claims、`24` 条 eligible claims。
  - 当前 `explain_relation_viability()` 对所有跨论文 pair 都判为不可行：`disjoint_outcomes=105`、`disjoint_drugs=91`、`drug_only_without_outcome_alignment=8`、`theme_mismatch=3`。
  - 说明 B2 已从“旧 fallback artifact 污染”收缩成“刷新后真实 claim surface 仍无可信 cross-paper candidate”。

## 6. 本轮 commit hash 与回退点说明
- 本轮无代码变更，因此无新增代码 commit。
- 当前最近实现回退点仍为：`af1b664e2b084ccca59b6bf656a90433da7d5f50`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1（B1 auth/provider binding）本轮拿到真实关闭证据：embedding live probe 与 phase1b rerun 都证明真实 EMB route 已可用，`401 invalid token` 不再出现。
- 根因 2（producer metadata proof gap）本轮拿到真实关闭证据：新的 phase1d 与 per-paper `extraction.json` 已把 relation-facing metadata 真正落盘，audit 不再只能停留在“代码已改但产物未证实”。
- 下游仍未自动消除：刷新后 Phase2/3 仍没有任何可信 cross-paper candidate / relation / multi-paper cluster。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- `B2-real-semantic-link-closure-still-absent` 仍阻断：真实 rerun 后 `candidate_pair_count=0 / relation_count=0 / multi_paper_cluster_ratio=0.0` 仍成立。
- 当前剩余问题已不再是 B1，也不再是 producer metadata 落盘证明缺口，而是 refreshed final-claim surface 本身没有形成任何可通过当前 viability rules 的跨论文候选。
- 当前 run 的 phase1 paper route 仍明显 degraded（例如 `860... api_success_ratio=0.062`，`9e4... api_success_ratio=0.4`）；虽然不再阻断 phase1 完成，但这仍可能压缩跨论文可对齐语义面。
- 本轮没有继续放松 phase2 candidate generation，因为在当前 3 篇论文刷新后的真实 surface 上，尚未看到一个不违背语义约束的明确候选族；若下一轮要动 phase2，需明确承认是在 B1 已关闭后的新问题上做真实下游修复，而不是继续掩盖旧 fallback 污染。
