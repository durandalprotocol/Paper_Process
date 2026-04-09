# execute-report-v5

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
- latest execute: `docs/runs/2026-04-01-architect-addition/execute-report-v4.md`
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v4.md`
- latest diagnosis: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v5.md`
- 用户硬约束：不泄露/不提交 `credentials.json`；不回退 live MinerU precise parse；高并发优先；execute-report 必须写清请求并发 vs 有效并发。

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v5.md` 的 `fix_order / execute_plan` 收口 `AUDIT-008`、`AUDIT-009`。
- 先修 `paper_claim_graph/cli.py` phase0 DB-first projection，消 `P0-G06/P0-G07`。
- 并行修 `text_cleaning.py` 的 LaTeX/math/OCR/heading normalization 与 `section_type/priority`。
- 再修 `chunk_fusion.py` 的 `priority=0` 过滤、split/merge normalization、table/image evidence packaging，主攻 `P0-G04/P0-G05`。
- 最后做 gate-facing table/image text surface 对齐，确保 `P0-G01` 真正消失。

## 3. 本轮实际修改的代码范围

- `paper_claim_graph/cli.py`
- `server/stages/structured_preprocess/text_cleaning.py`
- `server/stages/structured_preprocess/chunk_fusion.py`
- `server/stages/structured_preprocess/table_structuring.py`
- `server/stages/structured_preprocess/image_understanding.py`
- `server/stages/structured_preprocess/text_normalization.py`
- `docs/runs/2026-04-01-architect-addition/execute-report-v5.md`

## 4. 本轮实际运行的真实命令

- `.venv\Scripts\python.exe -m compileall server paper_claim_graph logs.py validators.py`
- `$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 99999999-9999-9999-9999-999999999999 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 4f4c609c-9486-4d91-918d-5d11de632602 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 4f4c609c-9486-4d91-918d-5d11de632602 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 4f4c609c-9486-4d91-918d-5d11de632602`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 4f4c609c-9486-4d91-918d-5d11de632602 --chunk-concurrency-limit-per-paper 128`
- `$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe -c "...fused chunk length summary..."`
- `grep` / artifact reads on `text.json` / `fused_chunks.json` / `clean_tables.json` / `clean_images.json`

## 5. 本轮验证结果

- `demo-upstream` 实际成功，`structured_preprocess_row_counts` 返回：
  - `text_blocks_physical_splitting=125`
  - `raw_tables_physical_splitting=2`
  - `raw_images_physical_splitting=3`
  - `block_index_physical_splitting=130`
  - `clean_texts_text_cleaning=125`
  - `clean_tables_table_structuring=2`
  - `clean_images_image_understanding=3`
  - `fused_chunks_chunk_fusion=40`（后续 phase0 复跑后收敛为 `31`）
  - `cross_source_flags_cross_source_validation=5`（后续 phase0 复跑后收敛为 `3`）
- phase0 高并发命令已按用户要求实跑：
  - 请求并发：`paper_concurrency_limit=16`、`network_worker_limit=32`
  - 有效并发：样本只有 1 篇 paper，日志与 telemetry 都显示有效 paper 并发仍为 `1`，`paper_max=1`
- phase1 高并发命令已按用户要求实跑：
  - 请求并发：`chunk_concurrency_limit_per_paper=128`
  - 有效并发：真实日志中 paper 内 chunk 并发实际打到 `12`，`chunk_max=12`
- 真实产物复查：
  - `clean_tables.json` 两张表都已有非空 `headers/rows`，且 `section_id` 非空
  - `clean_images.json` / `visuals.json` 三张图都已有非空 `file`，且 `section_id` 非空
  - `text.json` / `fused_chunks.json` 不再含代表性 `\textcircled`、`\mathsf`、`\ge`
  - 进一步 grep 也未再命中 `\math`、`\text`、`\$`
  - `fused_chunks.json` 复查长度分布：`short=0`、`long=0`、`min=214`、`max=2151`
- `phase0-status` 最终真实返回 `phase0_gate_failures=[]`
- `phase1` 最终真实跑通，不再报 `Phase1 blocked because Phase0 hard gates failed`；日志返回：
  - `claim_count=8`
  - `evidence_count=8`
  - `entity_count=3`
  - `attempted_live_calls=12`
  - `successful_live_calls=12`
- 本轮未回退 live precise parse，也未提交 `credentials.json`

## 6. 本轮 commit hash 与回退点说明

- 本轮自然边界：`phase0 DB-first bridge cutover + text normalization + chunk fusion normalization + gate-facing table/image surface alignment + execute-report-v5`
- 本轮 commit hash 见本轮提交记录；回退时回退该 commit 即可整体撤回本轮实现闭环。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 修 `root_cause_1`：phase0 DB-first bridge 改为消费 widened formal contract，不再依赖 payload-era table/image fields。
- 修 `root_cause_2`：TextCleaning 不再只是空白压缩，已补 LaTeX/math/OCR/heading normalization 与 section typing / priority 降权。
- 修 `root_cause_3`：ChunkFusion 改为真正的 split/merge + `priority=0` 过滤，不再把整表整图全文硬拼到 narrative chunk。
- 预期已消除的下游症状：
  - `AUDIT-008`
  - `AUDIT-009`
  - `P0-G01`
  - `P0-G04`
  - `P0-G05`
  - `P0-G06`
  - `P0-G07`
  - phase1 被 phase0 hard gate 阻断

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- 样本仍只有 1 篇 paper，所以本轮并不能证明多 paper 场景下的高并发稳定性；本轮只证明“请求并发参数入口存在且单 paper 下有效并发如实落在 1 paper / 12 chunk”。
- `demo-upstream` 需要设置 `PYTHONIOENCODING=utf-8` 才能稳定打印 JSON；否则会因为控制台编码报 `UnicodeEncodeError`，但业务执行本身已完成。
