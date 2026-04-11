# execute-report-v1

## 1. 本轮输入需求 / PRD
- 用户要求：开启全新 run/card 集，不继承旧 `docs/runs` 进度；继续按 `human_input_doc/2026-04-01-architect-addition/` 执行并修正到验收标准；至少对 5 篇论文做联合测试；MinerU key 仅从 `credentials/credentials.json` 读取且不得泄露。
- 本轮直接对齐的上游文档：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`

## 2. 本轮重点目标与输入来源
- 无最新 audit / diagnosis；本轮直接根据用户要求和 PRD 收敛实现。
- 重点目标：
  1. 修正 phase0 fresh run 在 DB seed query 上的启动失败。
  2. 修正 phase0 hard gate `P0-G02`，不再把 `GLP- 1 / SGLT- 2 / HbA- 1c` 这类可修复 OCR/parse 间距噪声当成阻断失败。
  3. 强化 phase1 review/final gate：`verdict` 不得替代 final release readiness；未解决/需 recall 的 claim 不得进入 final。
  4. 完成 fresh run 的 5 篇论文联合实跑并记录结果。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/cli.py`
  - 修复 fresh run seed query 默认值，允许未指定 query 时从本地 `paper-assets` 正常引导 5 篇论文 run。
  - 对 structured preprocess 生成的 section chunk 文本做 `normalize_text_surface()`，避免 P0-G02 误判。
- `server/stages/structured_preprocess/text_normalization.py`
  - 新增 `GLP- 1 / SGLT- 2 / HbA- 1c / GLP- 1-based` 的 surface normalization 规则。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 新增 `review_release_status_gate`。
  - 将 unresolved / recall blocker 视为 final release 阻断条件。
  - embedding live batch 增加 resilient split/retry 路径。
- `tests/test_phase0_structured_normalization.py`
  - 新增 phase0 术语间距修复测试。
- `tests/test_phase1_release_fragments.py`
  - 新增 review release contract 与 embedding split fallback 测试。
- `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - 保留并提交当前工作区中已存在的验收条款补强，明确 review/context/final gate 分层与阻断语义。

## 4. 本轮实际运行的真实命令
- `python -m paper_claim_graph.cli provider-summary`
- `python -m paper_claim_graph.cli db-check-config`
- `python -m paper_claim_graph.cli db-foundation-status`
- `python -m paper_claim_graph.cli db-migrations --apply`
- `python -m unittest tests.test_phase1_release_fragments`
- `python -m unittest tests.test_phase0_structured_normalization tests.test_phase1_release_fragments`
- `python -m paper_claim_graph.cli run-create --run-id 43d945cf-612c-49fe-af32-31c041b1e863 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 43d945cf-612c-49fe-af32-31c041b1e863 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`
- `python - <<'PY' ... ArchitectAdditionPipeline.build(...).seed_upstream_authority(... paper_ids=[017e...,047d...,421d...,43f2...,6b09...]) ... PY`
- `python -m paper_claim_graph.cli run-create --run-id 944be821-0d33-4306-9c26-11673bc9bc83 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-all --run-id 944be821-0d33-4306-9c26-11673bc9bc83 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --phase1-timeout-sec 180 --relation-timeout-sec 120 --feedback-timeout-sec 120 --report-timeout-sec 120 --network-worker-limit 64`

## 5. 本轮验证结果
- `provider-summary`：L1/L2/OCR/EMBEDDING live-ready；输出仅包含脱敏配置摘要。
- `db-check-config` / `db-foundation-status`：数据库配置可读可写；migrations 可应用。
- 单元测试：
  - `tests.test_phase1_release_fragments`：12/12 通过。
  - `tests.test_phase0_structured_normalization + tests.test_phase1_release_fragments`：14/14 通过。
- fresh run `43d945cf-612c-49fe-af32-31c041b1e863`：
  - 在修复前可创建，但 `run-all` 在 phase0→phase1 处被 `P0-G02` 阻断。
  - 证据：`6b096273-...` 论文 phase0 结果中存在 `GLP- 1` 间距噪声，导致 hard gate 误判。
- fresh run `944be821-0d33-4306-9c26-11673bc9bc83`（5 篇指定论文联合测试）：
  - phase0：5/5 完成，`papers_failed_gate=0`，`P0-G02` 已消失。
  - phase1：5/5 完成，`papers_failed_gate=0`。
  - phase2：完成，hard gate 通过；warning=`P2-G05-honest-sparse-no-candidates`，relation_count=0。
  - phase3：完成，hard gate 通过；warning=`P3-G01-no-semantic-links`，cluster_count=7，final_output_claim_count=7。
  - run manifest 结果：`invalid_run=false`，`blocked_after_phase=null`，`gate_failures=[]`。

## 6. 本轮 commit hash 与回退点说明
- 本轮 commit hash：待提交后回填。
- 回退点说明：该 commit 包含 fresh run 启动修复、phase0 P0-G02 修复、phase1 final gate 修复、对应测试与 execute 报告；可整体回退本轮实现闭环。

## 7. 本轮修复的根因与预期消除的下游症状
- 根因 1：fresh run 默认 seed query 写成固定字符串，导致本地 `paper-assets` 无法为新 run 自动选出论文。
  - 预期消除：`run-create` / `phase0` 在 fresh run 下的 `No DB-indexed parse authority found`。
- 根因 2：structured preprocess surface normalization 未修复 `GLP- 1 / SGLT- 2 / HbA- 1c` 间距噪声，且 section chunk 导出未再次应用统一 normalization。
  - 预期消除：phase0 `P0-G02` 误阻断；同类 OCR/parse 间距噪声在 phase0 gate 中不再误杀。
- 根因 3：phase1 仅凭 review verdict / requested ready status 即可能进入 final，未把 unresolved / recall blocker 作为 formal gate。
  - 预期消除：claim/evidence/report 不一致、未解决 claim 混入 final、context/final 分流漂移。

## 8. 仍未解决的问题 / 风险 / 缺口
- 5 篇 run 已跑通完整主流程，但 phase2/phase3 仍只有 warning 级诚实稀疏结果：
  - `P2-G05-honest-sparse-no-candidates`
  - `P3-G01-no-semantic-links`
- 这说明当前 5 篇 authoritative final claims 没有形成可比的 cross-paper semantic links；本轮没有继续人为放宽 gate，也没有伪造 relation。
- 本报告写入时 commit hash 尚未回填，提交后需更新为真实 hash。
