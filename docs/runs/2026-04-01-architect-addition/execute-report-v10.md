# execute-report-v10

## 1. 本轮输入需求 / PRD

- runtime: `E:\Workspace\LLM_process\.opencode\runtime\current-phase.json`
- latest execute / audit / diagnosis:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v9.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v9.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v10.md`
- PRD / acceptance / StructuredPreprocess:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v10.md` 先修 `AUDIT-019`：恢复当前 workspace 的正式可执行边界。
- 在已恢复边界上，为 ChunkFusion 增加内部 compare/debug 证据，显式比较 `ordered_units / pre_merge_rows / post_merge_rows`。
- 用 fresh same-HEAD paired rerun 验证 phase0 是否已经收敛；若 phase0 digest 一致，再明确判断剩余漂移是否只在 phase1。

## 3. 本轮实际修改的代码范围

- `server/stages/structured_preprocess/chunk_fusion.py`
  - 移除当前 workspace 中会访问不存在字段 `item.order` 的回归写法，恢复按 `text_blocks.block_index` 的正式顺序构建 chunk 单元。
  - 抽出 `_run_chunk_fusion_internal(...)`，在不改变正式 `run_chunk_fusion(...)` 出口的前提下同步产出调试视图。
  - 新增 `build_chunk_fusion_debug_artifact(...)`，导出 `ordered_units / skipped_units / pre_merge_rows / post_merge_rows` 的 machine-checkable 证据。
  - 为 debug 视图加入稳定文本 digest；保留 MinerU precise mode 正式路径不变。
- `paper_claim_graph/cli.py`
  - phase0 导出新增 `chunk_fusion_debug.json`。
  - 新增 `chunk-fusion-debug-compare` 命令。
  - 对内部 compare 做 canonicalization，显式忽略 run-scoped ids 与不影响 chunk 边界的波动元数据，只比较稳定语义字段。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `git diff -- "server/stages/structured_preprocess/chunk_fusion.py" "paper_claim_graph/cli.py"`
- `.venv\Scripts\python.exe -m compileall "server\stages\structured_preprocess\chunk_fusion.py" "paper_claim_graph\cli.py"`
- fresh paired reruns on current workspace:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8881 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8881 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8881`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8881`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8882 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8882 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8882`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8882`
- compare / debug commands:
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli repro-compare --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8881 --other-run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8882 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v10.json`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli chunk-fusion-debug-compare --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8881 --other-run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd8882 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/chunk-fusion-debug-compare-v10.json`

## 5. 本轮验证结果

- `AUDIT-019`：当前 workspace 已恢复正式执行能力。
  - fresh `run-create -> phase0 -> phase0-status -> phase1` 在 `...8881` 与 `...8882` 上都完成。
  - `phase0-status` 显示 `authority_mode=structured_preprocess_db_authority`，phase0 snapshot 与 debug projection 都已生成。
- `repro-compare-v10.json`：
  - `clean_text_structural_view.match=true`
  - `fused_chunks.match=true`
  - `phase1_claims.match=false`
  - 说明当前 fresh pair 上 phase0 formal chunks 已收敛，但 phase1 claims 仍有 live-llm wording / selection 漂移。
- `chunk-fusion-debug-compare-v10.json`：
  - `ordered_units.match=true`
  - `pre_merge_rows.match=true`
  - `post_merge_rows.match=true`
  - `earliest_divergence=null`
  - 说明在去除 run-scoped ids / 无关波动元数据后，ChunkFusion 内部 compare 证据与最终 `fused_chunks` 一致收敛。
- paired rerun 日志保持高并发：`chunk_max=12`, `llm_peak_inflight=12`。

## 6. 本轮 commit hash 与回退点说明

- 回退边界：`chunk_fusion executable restoration + chunk fusion debug artifact/export/compare canonicalization + execute-report-v10`
- commit hash：见本轮 execute 最终提交结果。
- 本轮提交只应包含：
  - `server/stages/structured_preprocess/chunk_fusion.py`
  - `paper_claim_graph/cli.py`
  - `docs/runs/2026-04-01-architect-addition/execute-report-v10.md`
- 不要混入当前工作区已有的 `.gitignore`、`human_input_doc/...`、`paper-assets/.../parse-artifact-manifest.json` 脏改动。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：workspace `chunk_fusion.py` 使用不存在字段 `item.order`，正式入口直接崩溃。
  - 已修：恢复到真实 authority 字段 `text_blocks.block_index`。
  - 下游消除：`AUDIT-019` 的 fresh rerun crash 已解除。
- 根因 2：ChunkFusion 缺少可审计的内部 earliest-divergence 证据，execute 只能看最终 `fused_chunks` hash。
  - 已修：新增内部 debug artifact 与 canonical compare。
  - 下游消除：可以直接证明 `ordered_units / pre_merge_rows / post_merge_rows` 在 fresh pair 上都一致，不再把 phase0 和 phase1 漂移混在一起。
- 根因 3：内部 compare 之前会被 run-scoped ids / 无关 metadata 污染。
  - 已修：CLI compare canonicalization 只比较稳定语义字段。
  - 下游消除：internal compare artifact 现在可直接作为 audit 证据读取。

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `AUDIT-018` 只收敛了一半：phase0 已稳定，但 `phase1_claims` 仍未稳定。
- 当前 fresh pair `...8881 / ...8882` 的 `phase1_claims` 首个 canonical mismatch 已明确落在 `DISCUSSION` claim wording / selection：
  - left 抽到 DPP / LOOKAHEAD remission claim
  - right 把同段后续 behavioral-technique glycemic-control 句子并入同一 claim
- 因为 `fused_chunks` 与 ChunkFusion internal debug 都已一致，剩余 first-fault layer 已收敛到 phase1 live extraction，而不是 StructuredPreprocess / ChunkFusion。
