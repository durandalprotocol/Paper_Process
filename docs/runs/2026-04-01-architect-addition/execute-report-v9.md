# execute-report-v9

## 1. 本轮输入需求 / PRD

- runtime: `E:\Workspace\LLM_process\.opencode\runtime\current-phase.json`
- latest execute / audit / diagnosis:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v8.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v8.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v9.md`
- PRD / acceptance / schema:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-image-understanding.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-table-structuring.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-cross-source-validation.md`
- current blocker: `AUDIT-018`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v9.md` 的 `fix_order / execute_plan`，先去掉模型可见 prompt surface 上的 rerun-scoped id，再把 `TextCleaning` 的 chunk-boundary-critical authority 收回到稳定规则侧。
- 继续把 `ChunkFusion` 的边界判定从波动的 support text phrasing 上剥离，只让 support note 影响 chunk 文本、不影响 chunk 切分顺序。
- 为 phase1 新增 paired same-HEAD rerun canonical digest 对比入口，并把本轮 paired rerun 结果显式绑定到报告。

## 3. 本轮实际修改的代码范围

- `server/stages/structured_preprocess/text_cleaning.py`
  - prompt 不再暴露 `linked_table_refs / linked_figure_refs` 这类 run-scoped id，只保留可见 ordinal labels 与计数。
  - `section_type / priority` 改为由本地稳定规则决定；L1 继续提供 enrichment / quality_flags / slots / provenance，不再直接决定 chunk boundary-critical 字段。
  - 最终正式 `cleaned_text` 改为使用本地标准化文本；模型清洗文本只作为 debug provenance 落到 payload。
- `server/stages/structured_preprocess/chunk_fusion.py`
  - chunk 组装改为以按 `text_blocks.block_index` 排序的 text stream 为主，不再受 `block_index` 中 table/image row 顺序扰动。
  - buffer length 改为只基于稳定 `base_text` 计算；table/image support note 仍会附加到 fused text，但不再驱动切分阈值。
  - table/image support note 改为优先使用稳定 caption / footnote / figure_type，而不是优先消费波动 summary/description。
- `paper_claim_graph/phase1/extract_claims.py`
  - phase1 live claim prompt 移除 `chunk_id`。
- `paper_claim_graph/cli.py`
  - 新增 `repro-compare` 命令，输出 `clean_text structural view / fused_chunks / phase1 claims` 的 canonical sha256 与首个 diff。
  - canonical fused chunk compare 去掉 run-scoped `merged_section_ids`，只保留 chunk order / type / section / heading / text digest。

## 4. 本轮实际运行的真实命令

- `git status --short`
- `.venv\Scripts\python.exe -m compileall "server\stages\structured_preprocess\text_cleaning.py" "server\stages\structured_preprocess\chunk_fusion.py" "paper_claim_graph\phase1\extract_claims.py" "paper_claim_graph\cli.py"`
- `.venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd0000 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- exploratory same-HEAD reruns during root-cause narrowing:
  - run ids: `8b7ec449-2c65-4ea4-8a06-869e9ddd1111`, `...2222`, `...3333`, `...4444`
  - each ran `run-create -> phase0 -> phase0-status -> phase1`
  - compare command: `paper_claim_graph.cli repro-compare --run-id ...3333 --other-run-id ...4444 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- final paired reruns on current finalized code:
  - `run-create/phase0/phase0-status/phase1` for `8b7ec449-2c65-4ea4-8a06-869e9ddd5555`
  - `run-create/phase0/phase0-status/phase1` for `8b7ec449-2c65-4ea4-8a06-869e9ddd6666`
  - `paper_claim_graph.cli repro-compare --run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd5555 --other-run-id 8b7ec449-2c65-4ea4-8a06-869e9ddd6666 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --output docs/runs/2026-04-01-architect-addition/repro-compare-v9.json`

## 5. 本轮验证结果

- `demo-upstream` 仍保持：
  - `repository_kind=PostgresUpstreamAuthorityRepository`
  - `precise_mode_enabled=true`
  - StructuredPreprocess workspace 仍指向 `paper-assets/43f27450-d478-44c8-a971-ab65e99e00b4/parse/mineru`
- final paired reruns `...5555 / ...6666`：
  - 两次 `phase0.gate.passed=true`
  - 两次 `phase1.gate.passed=true`
  - 高并发仍生效，日志中 `chunk_max=12`, `llm_peak_inflight=12`
- canonical compare（`docs/runs/2026-04-01-architect-addition/repro-compare-v9.json`）结果：
  - `clean_text_structural_view`
    - left/right count=`125/125`
    - sha256 都是 `91bcdc450423ef6c08a962b5c16d3e779b1d815ea24d2953df2d317444e94394`
    - `match=true`
  - `fused_chunks`
    - left/right count=`29/29`
    - left sha256=`457bde2b19ef9d39d96f2317abd2ee69ed382911dc0fc8d673b406379f8f5b97`
    - right sha256=`dad50b44a41bae266f758af8e52cddcb40537dda64d54fbdc5e014737b5f7c5a`
    - `match=false`
    - first mismatch 在 `chunk_order=5`，同为 `INTRO`，但 source heading 与 text digest 已分叉
  - `phase1_claims`
    - left/right count=`12/12`
    - left sha256=`07366fa4a27fde3c27e3ab7ba9d1914cf0468faf8b2754991954514909d501ae`
    - right sha256=`3c1ae587558b4db98fe2345b0f1f8373d983e50ef4cddea8eb5659ba6f6a6616`
    - `match=false`
    - first mismatch 已不再来自 rerun-scoped id，而是 live-llm claim wording / selection本身仍漂移

## 6. 本轮 commit hash 与回退点说明

- 本轮回退边界：`text-cleaning deterministic authority + chunk-fusion stable ordering/boundary refactor + phase1 prompt id removal + repro compare CLI + execute-report-v9`
- commit hash：见本轮 execute 返回的最终提交 hash
- 回退时只需回退该单个 commit；不要混入当前工作区里 `human_input_doc/...`、`.gitignore`、`paper-assets/.../parse-artifact-manifest.json` 的无关脏改动

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 根因 1：prompt surface 含 rerun-scoped id
  - 已修：`TextCleaning` prompt 不再暴露 `linked_*_refs`；`phase1` prompt 不再暴露 `chunk_id`
  - 实证：`clean_text structural view` 已在 paired rerun 上 digest 完全一致，说明 phase0 最早结构层 prompt 已不再被 run_id 直接污染
- 根因 2：`TextCleaning` 把结构 authority 交给 live wording
  - 已修：`section_type / priority / heading-only` 由稳定规则决定；模型输出退回 enrichment/provenance
  - 实证：paired rerun `clean_text structural view` digest 收敛为一致
- 根因 3：`ChunkFusion` 受 support text 与 block_index mixed row 顺序放大波动
  - 已部分修：切分顺序改为 stable text-block order，buffer 长度改为 `base_text`，support note 改为 caption/footnote-first
  - 预期消除：由 table/image summary phrasing 引起的边界漂移被压缩，但还没有完全清零
- 根因 4：execute 缺少 machine-checkable paired-rerun binding
  - 已修：新增 `repro-compare` 命令与 canonical sha256 输出

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `AUDIT-018` **未闭合**。
- 虽然 `clean_text structural view` 已稳定，但 `fused_chunks` 仍在同 HEAD fresh rerun 间漂移；当前 final pair `...5555 / ...6666` 在 `chunk_order=5` 开始分叉。
- `phase1 claims` 也仍在同 HEAD fresh rerun 间漂移；当前不是 rerun-scoped id 问题，而是仍有上游 chunk 内容分叉以及 live-llm claim wording/selection波动。
- 因此本轮 execute 完成了真实改码、真实验证、paired rerun 证据绑定和自然边界提交，但当前结果仍不是 done 候选，下一轮仍需要继续围绕 `ChunkFusion / remaining upstream text volatility / phase1 canonical claim binding` 收敛。
