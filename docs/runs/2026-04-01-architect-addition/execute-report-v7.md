# execute-report-v7

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- user requirement: continue automatically; preserve MinerU precise-mode path; keep high-concurrency verification; do not commit unrelated dirty files or secrets.
- PRD / constraints:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/static-file-tree.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
- latest execute / audit / diagnosis:
  - `docs/runs/2026-04-01-architect-addition/execute-report-v6.md`
  - `docs/runs/2026-04-01-architect-addition/audit-report-v6.md`
  - `docs/runs/2026-04-01-architect-addition/diagnosis-report-v7.md`

## 2. 本轮重点目标与对应输入来源

- 按 `diagnosis-report-v7.md` 先自查 rollback boundary，再决定当前 HEAD 已落地了什么、还缺什么。
- 解决 `AUDIT-014`：本轮提交只包含实际验证过的代码与新报告，不混入无关脏文件。
- 解决 `AUDIT-015`：除确认 `TextCleaning` 已把 `PEER REVIEW / DATA AVAILABILITY STATEMENT / DATA SHARING / ORCID` 归到 metadata family 外，再把同 family 明确补进 `ChunkFusion` metadata-like fail-safe，然后在新 run 上重跑 `phase0 -> phase1`。

## 3. 本轮实际修改的代码范围

- `server/stages/structured_preprocess/chunk_fusion.py`
  - 将 `data availability statement / data sharing / peer review / orcid` 加入 `METADATA_LIKE_RE`
  - 将同 family 加入 `_should_skip_metadata_like_unit()` 的 heading fast-path，作为 TextCleaning 之外的显式 fail-safe
- `docs/runs/2026-04-01-architect-addition/execute-report-v7.md`

## 4. 本轮实际运行的真实命令

- `git status --short --branch`
- `git show --stat --summary HEAD`
- `git diff --name-only HEAD -- docs/runs/2026-04-01-architect-addition/execute-report-v6.md server/stages/structured_preprocess/text_cleaning.py server/stages/structured_preprocess/text_normalization.py server/stages/structured_preprocess/chunk_fusion.py`
- `.venv\Scripts\python.exe -m compileall server\stages\structured_preprocess\physical_splitting.py server\stages\structured_preprocess\text_normalization.py server\stages\structured_preprocess\text_cleaning.py server\stages\structured_preprocess\chunk_fusion.py paper_claim_graph\cli.py`
- `$env:PYTHONIOENCODING='utf-8'; .venv\Scripts\python.exe -m server.orchestrator.entrypoint demo-upstream --run-id 0f3d2ebd-2878-4288-a435-9b95430ea111 --query diabetes --prefer-paper-id 43f27450-d478-44c8-a971-ab65e99e00b4`
- 本轮最终验证 run：
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id 1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id 1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1 --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id 1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1`
  - `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id 1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1 --chunk-concurrency-limit-per-paper 128`
- 直接读取核对：
  - `runs/1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1/run_manifest.json`
  - `runs/1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1/papers/43f27450-d478-44c8-a971-ab65e99e00b4/phase0/text.json`
  - `runs/1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1/phase0/papers/43f27450-d478-44c8-a971-ab65e99e00b4/fused_chunks.json`
  - `runs/1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1/papers/43f27450-d478-44c8-a971-ab65e99e00b4/phase1/extraction.json`

## 5. 本轮验证结果

- 已核对 `HEAD=339c8e284e6aeed66af4ccb1efe6dd37f43e96ba` 与 diagnosis-v7：
  - `text_cleaning.py` 已包含 `DATA AVAILABILITY STATEMENT / DATA SHARING / PEER REVIEW / ORCID` 的 metadata taxonomy 与 carry-over。
  - 本轮在 `HEAD` 之上只新增 `chunk_fusion.py` 同 family fail-safe，并把新报告与该代码一起纳入单一提交边界。
- `demo-upstream` 复跑成功；只记录 route summary：
  - `repository_kind=PostgresUpstreamAuthorityRepository`
  - MinerU route `mode=precise`, `precise_mode_enabled=true`
  - structured preprocess workspace 指向 `paper-assets/43f27450-d478-44c8-a971-ab65e99e00b4/parse/mineru`
  - 不报告 `credentials.json` 内容，仅确认 repo credentials route 可用。
- 最终验证 run 使用：`1d4f2a6e-62fb-4c84-a48c-6cb04e40e6e1`
- phase0 真实结果：
  - `run_manifest.json` 记录 `phase0.gate.passed=true`
  - `failures=[]`
  - `short_chunk_count=0`
  - `short_chunk_examples=[]`
  - `min_section_chunk_length=215`
- 文本分类直接复查：
  - `PEER REVIEW` -> `METADATA`, `priority=0`
  - `DATA AVAILABILITY STATEMENT` -> `METADATA`, `priority=0`
  - `Data sharing not applicable...` -> `METADATA`, `priority=0`
  - `ORCID` -> `METADATA`, `priority=0`
- `fused_chunks.json` grep `peer review|data availability statement|data sharing|orcid` 无命中；这组 back-matter family 未再落入 fused section chunks。
- phase1 真实结果：
  - `run_manifest.json` 记录 `phase1.gate.passed=true`
  - `claim_count=12`, `evidence_count=12`, `entity_count=4`
  - `phase1` 未再因 `P0-G05` 中止。
- 并发说明（如实记录 requested vs effective）：
  - phase0 请求：`paper_concurrency_limit=16`, `network_worker_limit=32`
  - phase0 实际：单 paper rerun，`paper_max=1`
  - phase1 请求：`chunk_concurrency_limit_per_paper=128`
  - phase1 实际：`extraction.json.route.telemetry.chunk_concurrency_limit_per_paper=12`, `chunk_max_inflight=12`, `llm_peak_inflight=12`

## 6. 本轮 commit hash 与回退点说明

- 本轮自然边界：`chunk_fusion metadata fail-safe + execute-report-v7`
- commit hash：见本轮提交记录
- 回退时回退该 commit，即可一起撤回本轮 fail-safe 补丁与报告；不涉及无关 PRD 文档脏改或本地 secrets 文件。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 已确认现有 `TextCleaning` taxonomy / metadata carry-over 已覆盖 diagnosis 指定 back-matter family。
- 本轮新增 `ChunkFusion` 显式 fail-safe，把同 family 再镜像到 metadata-like skip 侧，避免未来上游 taxonomy 漏判时重新把这类 heading/body 产生成短 chunk。
- 本轮实证已消除 / 保持消除的下游症状：
  - `PEER REVIEW / DATA AVAILABILITY STATEMENT / DATA SHARING / ORCID` 不再形成 phase0 short chunks
  - `P0-G05` 在最终验证 run 中为空
  - `phase1` 不再因 `Phase0 hard gates failed: P0-G05` 被阻断

## 8. 本轮仍未解决的问题 / 风险 / 缺口

- `text.json` 仍可见与本 blocker 无关的 residual surface noise，例如 `Tri-Council Policy Statement 2 9 2`；这轮没有继续扩展到该 OCR 质量问题。
- `phase1/extraction.json.route.quality_flags` 仍含 `empty_live_claim_set*` fallback 记录；本轮只验证 blocker family 已清除、phase1 可真实跑通，没有把这些 fallback 现象当作已解决。
- 当前只完成了 diagnosis-v7 针对 `AUDIT-014 / AUDIT-015` 的 execute 闭环；是否还能通过下一轮 audit，仍取决于 audit 对剩余文本质量与 phase1 fallback 的独立审查。
