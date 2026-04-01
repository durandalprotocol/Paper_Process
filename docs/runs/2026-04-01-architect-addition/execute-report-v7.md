# execute-report-v7

## 1. 本轮输入需求 / PRD

- runtime: `.opencode/runtime/current-phase.json`
- PRD:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-text-cleaning.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/StructuredPreprocess-chunk-fusion.md`
- latest execute: `docs/runs/2026-04-01-architect-addition/execute-report-v6.md`
- latest audit: `docs/runs/2026-04-01-architect-addition/audit-report-v6.md`
- main plan: `docs/runs/2026-04-01-architect-addition/diagnosis-report-v7.md`

## 2. 本轮重点目标与对应的 audit / diagnosis 输入来源

- 收口 `AUDIT-014`：先确认上一轮 boundary 文件在当前树上无漂移，再只对本轮真实验证结果写新报告。
- 收口 `AUDIT-015`：按 `diagnosis-report-v7.md` 指向的根因链，重新在当前稳定树上跑 fresh `run-create -> phase0 -> phase0-status -> phase1`，确认 `PEER REVIEW / DATA AVAILABILITY STATEMENT / ORCID` 不再触发 `P0-G05`。

## 3. 本轮实际修改的代码范围

- 本轮未新增代码改动；进入验证前执行了上一轮 boundary 对照，`text_cleaning.py / text_normalization.py / chunk_fusion.py / execute-report-v6.md` 相对 `HEAD` 无额外漂移。
- 本轮新增文件：`docs/runs/2026-04-01-architect-addition/execute-report-v7.md`
- 本轮验证所对应的代码树：`HEAD=7cfe14123a27c2c9125fd6142b2db3ccc72116bc`

## 4. 本轮实际运行的真实命令

- `git diff --name-only HEAD -- "docs/runs/2026-04-01-architect-addition/execute-report-v6.md" "server/stages/structured_preprocess/text_cleaning.py" "server/stages/structured_preprocess/text_normalization.py" "server/stages/structured_preprocess/chunk_fusion.py"`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli run-create --run-id c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --run-id c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e --input-root paper-assets --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 16 --network-worker-limit 32`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase0-status --run-id c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e`
- `.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e --chunk-concurrency-limit-per-paper 128`
- direct artifact reads:
  - `runs/c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e/run_manifest.json`
  - `runs/c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e/papers/43f27450-d478-44c8-a971-ab65e99e00b4/phase0/text.json`
  - `runs/c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e/phase0/papers/43f27450-d478-44c8-a971-ab65e99e00b4/fused_chunks.json`
  - `runs/c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e/papers/43f27450-d478-44c8-a971-ab65e99e00b4/phase1/extraction.json`

## 5. 本轮验证结果

- boundary 预检查：上一轮 claimed boundary 文件对 `HEAD` diff 为空；本轮不是在 post-commit drift 上继续叠代码。
- fresh rerun：`run_id=c1f4c7d2-1d2a-4a84-8c8f-5b5f73b76b5e`
- phase0 真实结果：`passed=true`，`gate_failures=[]`，`short_chunk_count=0`，`min_section_chunk_length=215`
- phase1 真实结果：`status=completed`，`passed=true`，`claim_count=12`，`evidence_count=12`，`entity_count=4`
- 请求并发 vs 实际并发：
  - phase0 请求：`paper_concurrency_limit=16`、`network_worker_limit=32`
  - phase0 实际：`execution_controls.phase0.paper_concurrency_limit=1`，`concurrency_stats.paper_max=1`（单 paper rerun）
  - phase1 请求：`chunk_concurrency_limit_per_paper=128`
  - phase1 实际：`extraction.json.route.telemetry.chunk_concurrency_limit_per_paper=12`，`chunk_max_inflight=12`，`llm_peak_inflight=12`
- blocker family 直接复查：
  - `text.json` 中 `PEER REVIEW` -> `METADATA, priority=0`
  - `text.json` 中 `DATA AVAILABILITY STATEMENT` -> `METADATA, priority=0`
  - `text.json` 中 `Data sharing not applicable...` -> `METADATA, priority=0`
  - `text.json` 中 `ORCID` -> `METADATA, priority=0`
  - `fused_chunks.json` 中不再存在 `peer review / data availability statement / orcid` 短 chunk；phase0 summary 总 chunk 数为 `32`
- 结论：本轮 fresh rerun 上，phase0 / phase1 都真实通过；`execute-report-v6` 里被 audit 质疑的 blocker family 已在当前稳定树上清掉。

## 6. 本轮 commit hash 与回退点说明

- 本轮自然边界：`execute-report-v7 + fresh rerun evidence against verified HEAD 7cfe141`
- 本轮提交后 commit hash：待本轮提交写入
- 回退点：回退本轮提交即可撤回 `execute-report-v7`；回退到上一个代码提交 `7cfe14123a27c2c9125fd6142b2db3ccc72116bc` 则回到本轮验证所对应的代码树。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状

- 本轮没有再追加新代码；本轮实际完成的是把 `7cfe141` 上已经存在的根因修复重新放到单一、诚实、可审计的 execute 边界里。
- 已被 fresh rerun 证实的根因修复效果：
  - TextCleaning 对 `PEER REVIEW / DATA AVAILABILITY STATEMENT / DATA SHARING / ORCID` 的 metadata taxonomy 生效。
  - Data-availability 正文不再继承到 `DISCUSSION`，而是保持 metadata-family。
  - ChunkFusion 不再把这一 family 输出成短 chunk。
- 预期已消除的下游症状：
  - `AUDIT-015` 对应的 `P0-G05`
  - phase1 因 `P0-G05` 被硬阻断
  - `AUDIT-014` 中“报告与已验证代码树不一致”的问题

## 8. 本轮仍未解决的问题、风险或主动承认的缺口

- 本轮只收口了最新 audit 的两个阻断问题，没有新增声明更高层最终质量已完成。
- fresh artifacts 里仍能看到残留文本表面问题，例如 `Tri-Council Policy Statement 2 9 2`；这轮没有把它当作已修复项。
- 工作区仍有与本轮无关的既有脏文件（PRD 文档、`.gitignore`、`paper-assets/.../parse-artifact-manifest.json`）；本轮提交不会包含它们。
