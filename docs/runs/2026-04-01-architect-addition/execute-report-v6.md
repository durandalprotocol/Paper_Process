# execute-report-v6

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-table-structuring.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-image-understanding.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v6.md`
- main plan: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v7.md`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v7.md` 修 `AUDIT-012 / AUDIT-013` 的根因链，而不是继续只调 gate。
- 先修 `physical_splitting.py` 的 formal table/image linkage。
- 再修 `text_normalization.py` + `text_cleaning.py` 的 OCR / 元数据 / section typing。
- 再修 `cli.py` fallback 与 `chunk_fusion.py` 的图表绑定消费。
- 最后在真实 audited path `b7b7b7b7-b7b7-b7b7-b7b7-b7b7b7b7b7b7` 上复跑 `phase0 -> phase1` 并直接检查产物。

## 3. 本轮实际修改的代码范围

- `server/stages/structured_preprocess/physical_splitting.py`
- `server/stages/structured_preprocess/text_normalization.py`
- `server/stages/structured_preprocess/text_cleaning.py`
- `server/stages/structured_preprocess/chunk_fusion.py`
- `paper_claim_graph/cli.py`
- `docs/runs/2026-04-01-architect-addition/execute-report-v6.md`

## 4. 本轮实际运行的真实命令

- `.venv\Scripts\python.exe -m compileall server\stages\structured_preprocess\physical_splitting.py server\stages\structured_preprocess\text_normalization.py server\stages\structured_preprocess\text_cleaning.py server\stages\structured_preprocess\chunk_fusion.py paper_claim_graph\cli.py`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id b7b7b7b7-b7b7-b7b7-b7b7-b7b7b7b7b7b7 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id b7b7b7b7-b7b7-b7b7-b7b7-b7b7b7b7b7b7 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id b7b7b7b7-b7b7-b7b7-b7b7-b7b7b7b7b7b7`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id b7b7b7b7-b7b7-b7b7-b7b7-b7b7b7b7b7b7 --chunk-concurrency-limit-per-paper 128`
- `.venv\Scripts\python.exe -c "... normalize_text_surface sample checks ..."`
- `.venv\Scripts\python.exe -c "... short fused chunk inspection ..."`
- `git diff -- server/stages/structured_preprocess/physical_splitting.py server/stages/structured_preprocess/text_normalization.py server/stages/structured_preprocess/text_cleaning.py server/stages/structured_preprocess/chunk_fusion.py paper_claim_graph/cli.py`
- direct artifact reads / greps on:
  - `clean_texts.json`
  - `fused_chunks.json`
  - `clean_tables.json`
  - `clean_images.json`
  - `cross_source_flags.json`
  - `phase1/extraction.json`

## 5. 本轮验证结果

- 编译通过；修改后的 5 个代码文件都可 import / compile。
- `run-create` 成功创建 audited run：`b7b7b7b7-b7b7-b7b7-b7b7-b7b7b7b7b7b7`。
- `phase0` 真实完成，`phase0-status` 最终返回 `phase0_gate_failures=[]`。
- 请求并发 vs 实际并发：
  - phase0 请求：`paper_concurrency_limit=16`、`network_worker_limit=32`
  - phase0 实际：单 paper 样本，`phase0-status` / 日志显示有效 `paper_max=1`
  - phase1 请求：`chunk_concurrency_limit_per_paper=128`
  - phase1 实际：`phase1/extraction.json.route.telemetry.chunk_concurrency_limit_per_paper=12`，`chunk_max_inflight=12`，`llm_peak_inflight=12`
- `clean_texts.json` 直接复查：
  - `Brighid McKay and Dayana El Chaar are co-first authors.` 已落到 `section_type="METADATA"`, `priority=0`
  - keyword list 已落到 `METADATA`
  - `type 2diabetes / openlabel / 160adults` 这些审计点已分别修成 `type 2 diabetes / open-label / 160 adults`
  - introduction / methods 连续正文已继承到 `INTRO / METHODS`，不再大面积停在 `OTHER`
- `fused_chunks.json` 直接复查：
  - 首个 ABSTRACT chunk 不再混入 co-first-author 元数据
  - 短 chunk 数已从审计阻断态清到 `0`
  - 引用 Figure/Table 的 narrative chunk 已开始内嵌 `Figure evidence` / `Table evidence`
- `clean_tables.json` / `clean_images.json` 直接复查：
  - Figure 2 不再落到 `TITLE`，现为 `METHODS`
  - Table 1 现为 `METHODS`
  - table/image 的 gate-visible caption/summary 经过同一套 surface normalization，字段不再保留旧的 `type 2diabetes / 160adults / 1of / 4TDR / 5dimensions` 这些代表性坏值
- `block_index.json` 直接 grep：table/image 条目仍在，但未再出现 `block_id: null` 的 audited case
- `cross_source_flags.json` 直接复查：
  - `missing_cross_source_reference` = `0`
  - 仍有 `text_cross_source_mismatch` warnings，共 `16` 条；这些不是链接洞，而是 chunk 数值与表图数值池不一致的现有 warning
- `phase1` 真实完成，不再被 `P0-G05` 阻断；`phase1/extraction.json` 显示：
  - `claim_count=11`
  - `evidence_count=11`
  - `entity_count=4`
  - `attempted_live_calls=12`
  - `successful_live_calls=12`
  - `degraded=false`
- `phase1/extraction.json` 直接 grep：旧审计点 `3 0% 5 2among / 10% vs. 6 2% / 160adults / type 2diabetes / openlabel / 1of / 4TDR / 5dimensions / 控制字符` 未再以 `exact_quote` 命中。

## 6. 本轮 commit hash 与回退点说明

- 本轮自然边界：`structured preprocess linkage + text cleaning + chunk linkage + honest phase0 fallback + execute-report-v6`
- commit hash：见本轮提交记录。
- 回退时回退该 commit，即可整体撤回本轮 execute 闭环代码与报告。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 修 `physical_splitting.py`：改成 page-complete 之后再解析 table/image source block，补掉 top-of-page figure/table 的空 linkage 根因。
- 修 `text_normalization.py`：补控制字符清理、caption 编号断裂、数字/词粘连、OCR join/split 修复。
- 修 `text_cleaning.py`：补 `co-first authors / keywords / data availability / data sharing / peer review / orcid` 元数据降权，并用上下文继承 section family。
- 修 `cli.py`：弱 linkage 不再静默降级成 `TITLE` 或宽泛 `OTHER`，而是优先选可信 narrative anchor。
- 修 `chunk_fusion.py`：同时消费 repaired linkage + slot labels，把图表真正嵌到引用它们的 chunk 里。
- 已实证消掉的下游症状：
  - `P0-G05`
  - 首个 abstract chunk 的 metadata 污染
  - Figure 2 -> `TITLE`
  - unresolved `missing_cross_source_reference`
  - phase1 被 phase0 hard gate 阻断

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- 文本质量还未完全达到 phase0->phase1 的最优实现，仍有残留坏值直接出现在 audited artifacts：
  - `clean_texts / fused_chunks / extraction content` 仍可见 `1 0.0%`
  - `clean_images / extraction content` 仍可见 `300 kca |`
  - `fused_chunks` 里仍可见 `62%)` 这类数值 surface 残留
- `cross_source_flags.json` 虽然清掉了 unresolved linkage，但仍有 `16` 条 `text_cross_source_mismatch` warnings，说明图表绑定已闭合，但数值对齐还没有完全收敛。
- 这轮已把 audit 指向的主阻断链收敛到真实可跑、真实可回链的状态；但如果下一轮 audit 继续按“phase0->phase1 最优质量”审，剩余 OCR 数值 surface 和 cross-source mismatch 仍可能被继续阻断。
