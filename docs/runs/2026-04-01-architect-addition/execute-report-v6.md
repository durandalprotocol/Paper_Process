# execute-report-v6

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
- latest execute: `docs/runs/2026-04-01-architect-addition/execute-report-v5.md`
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v5.md`
- latest diagnosis（主计划）: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v6.md`
- 用户硬约束：不提交 `credentials.json`；不回退 live MinerU precise parse；继续保留 `phase0 --paper-concurrency-limit 16 --network-worker-limit 32` 与 `phase1 --chunk-concurrency-limit-per-paper 128`

## 2. 本轮重点目标与对应输入来源

- 按 diagnosis `step_0~step_5 / action_0~action_6` 收口：
  - `AUDIT-013`：先把 `execute-report-v5.md` 收回到 `eefcf361f641d4a2b3669d323d3d23a3309886af` 对齐状态，不再继续改写 v5。
  - `AUDIT-012`：集中修 `text_cleaning.py` / `text_normalization.py` / `chunk_fusion.py`，解决 metadata / keywords / numbered subsection / OCR-spacing 主根因。

## 3. 本轮实际修改的代码范围

- `server/stages/structured_preprocess/text_cleaning.py`
- `server/stages/structured_preprocess/text_normalization.py`
- `server/stages/structured_preprocess/chunk_fusion.py`
- `docs/runs/2026-04-01-architect-addition/execute-report-v6.md`

## 4. 本轮实际运行的真实命令

- `git restore --staged --worktree "docs/runs/2026-04-01-architect-addition/execute-report-v5.md"`
- `.venv\Scripts\python.exe -m compileall server\stages\structured_preprocess\text_cleaning.py server\stages\structured_preprocess\text_normalization.py server\stages\structured_preprocess\chunk_fusion.py`
- `$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 99999997-9999-9999-9999-999999999999 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id ac12ef34-5678-4abc-9def-1234567890ab --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id ac12ef34-5678-4abc-9def-1234567890ab --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id ac12ef34-5678-4abc-9def-1234567890ab`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id ac12ef34-5678-4abc-9def-1234567890ab --chunk-concurrency-limit-per-paper 128`
- `.venv\Scripts\python.exe -m compileall server\stages\structured_preprocess\text_normalization.py server\stages\structured_preprocess\chunk_fusion.py`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id bc23ef45-6789-4bcd-8ef0-234567890abc --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id bc23ef45-6789-4bcd-8ef0-234567890abc --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id bc23ef45-6789-4bcd-8ef0-234567890abc`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id bc23ef45-6789-4bcd-8ef0-234567890abc --chunk-concurrency-limit-per-paper 128`
- `git status --short && git ls-files "*credentials.json"`

## 5. 本轮验证结果

- `execute-report-v5.md` 已被收回到 `eefcf...` 对齐状态；本轮正式记录改写到 `execute-report-v6.md`。
- `demo-upstream` 真实返回 `mode=precise`、`precise_mode_enabled=true`，未回退 live MinerU precise parse。
- fresh `bc23...` phase0 / phase1 真实通过：
  - `phase0-status.phase0_gate_failures=[]`
  - `phase1` 真实完成，`claim_count=11`, `evidence_count=11`, `entity_count=4`
- 直接读 fresh artifacts 观察到：
  - `text.json`：`Brighid McKay and Dayana El Chaar are co-first authors.` -> `METADATA, priority=0`
  - `text.json`：keyword list -> `METADATA, priority=0`
  - `text.json`：`2.1 | Overall study design and setting`、`2.2 | Study participants`、`2.7.2 | Dietary intervention` -> `METHODS, priority=1`
  - `fused_chunks.json`：Abstract / Introduction 首 chunk 不再带 co-first author note 或 keyword list 污染
  - `text.json` / `fused_chunks.json` / `clean_tables.json` / `visuals.json` 中未再命中 `type 2diabetes / 160adults / 2weeks / 0and / T 2D / 15k g`
- requested vs effective concurrency：
  - phase0 请求并发：`paper_concurrency_limit=16`, `network_worker_limit=32`
  - phase0 有效并发：本轮真实只有 1 paper；日志实际 `paper_concurrency_limit=1`, telemetry `paper_max=1`, `paper_avg=0.868`
  - phase1 请求并发：`chunk_concurrency_limit_per_paper=128`
  - phase1 有效并发：单 paper 实际只调度到可用 chunk 数上限；日志观测 `active_chunk_calls` / `llm_inflight` 峰值均为 `12`，telemetry `chunk_max=12`
  - 结论：入口参数继续被真实接受，但有效并发仍受单 paper 样本与实际 chunk 数约束，不会等于请求上限。

## 6. 本轮 commit hash 与回退点说明

- 本轮回退边界：包含本报告与上述 3 个代码文件的单一 execute commit。
- 该 commit hash 以本轮 `HEAD` 为准；回退该 commit 可整体撤回 metadata/keyword/subsection/OCR-spacing/execute-boundary 收口。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- `text_cleaning.py`
  - 新增 `co-first/equal contribution/author note` metadata-note 识别
  - 新增 metadata heading carry-over，让 `KEYWORDS` 后续列表继承 metadata
  - 新增 numbered subsection 父级 section 继承，避免 `OTHER + title => TITLE, priority=0`
- `text_normalization.py`
  - 去掉错误的全局 digit-letter compaction
  - 改成更精确的 OCR/spacing 修复，恢复 `T2D`、`type 2 diabetes`、`160 adults`、`2 weeks` 一类文本
- `chunk_fusion.py`
  - 增加 metadata-like 跳过与 heading hard break，防止短 metadata/keyword 前缀污染 narrative chunk
- 预期直接消除的下游症状：
  - co-first author 首段污染
  - keyword list 与 introduction narrative 拼接
  - `2.1/2.2/2.7.2` 被误丢成 `TITLE, priority=0`
  - `type 2diabetes / 160adults / 2weeks / 0and / T 2D / 15k g` 代表样本继续外显

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- 本轮范围保持聚焦，只收口 `AUDIT-012` / `AUDIT-013`；未扩到 phase2 / phase3 / 最终报告验收。
- fresh artifacts 仍可见其他 OCR/排版瑕疵，例如 `1 0.0%`、`t here`、`hearthealthy`、`selfadministered`；这些不在本轮锁定样本清单内，未继续扩修。
- methods 章节的 numbered heading 现在已保留为 `METHODS` 并形成稳定 chunk 起点，但同一 methods 家族下仍可能和紧随其后的正文一起打包成一个 retrieval unit；若 audit 要求更细粒度 section skeleton，再开下一轮收口。
- 工作区仍有与本轮无关的既有脏改动（PRD 文档、`.gitignore`、`paper-assets` manifest、`physical_splitting.py` 删除态）；本轮不会纳入提交。
