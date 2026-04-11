# Execute Report v2

## 1. 本轮输入需求 / PRD
- `.opencode/runtime/current-phase.json`
- `docs/runs/2026-04-11-paperparse-prd-alignment/execute-report-v1.md`
- `docs/runs/2026-04-11-paperparse-prd-alignment/audit-report-v1.md`
- `docs/runs/2026-04-11-paperparse-prd-alignment/diagnosis-report-v1.md`
- `human_input_doc/2026-04-01-architect-addition/index.md`
- `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
- `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
- `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`
- `human_input_doc/2026-04-01-architect-addition/PaperParse/PaperParse-mineru-structured-extraction.md`

## 2. 本轮重点目标与来源
- 按 diagnosis v1 `fix_order` 修复 `ARCH-DB-HANDOFF-BYPASS`：强制 `StructuredPreprocess` 通过 DB 重新解析 PaperParse authority，而不是消费 `parse_result.bundle`。
- 按 diagnosis v1 `fix_order` 修复 `EVIDENCE-ENTRYPOINT-NOT-RUNNABLE`：隔离 structured provider 的可选 SDK 导入，让官方 pytest 目标在当前环境可运行。

## 3. 本轮实际修改的代码范围
- `server/domain/models/upstream.py`
- `server/infrastructure/db/repositories/upstream_authority.py`
- `server/orchestrator/pipeline.py`
- `server/stages/structured_preprocess/consumer.py`
- `server/stages/structured_preprocess/provider_gateway.py`
- `tests/test_upstream_prd_alignment.py`

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git log -5 --oneline --decorate`
- `git diff -- server/domain/models/upstream.py server/infrastructure/db/repositories/upstream_authority.py server/orchestrator/pipeline.py server/stages/structured_preprocess/consumer.py server/stages/structured_preprocess/provider_gateway.py tests/test_upstream_prd_alignment.py`
- `PYTHONPATH=. pytest tests/test_upstream_prd_alignment.py`
- `python -m py_compile server/orchestrator/pipeline.py server/stages/structured_preprocess/consumer.py server/stages/structured_preprocess/provider_gateway.py server/infrastructure/db/repositories/upstream_authority.py server/domain/models/upstream.py tests/test_upstream_prd_alignment.py`

## 5. 本轮验证结果
- `PYTHONPATH=. pytest tests/test_upstream_prd_alignment.py`：通过，`14 passed in 0.15s`。
- `python -m py_compile ...`：通过，无输出。
- 官方 repo-native 证据现在实际可跑，并且新增测试直接覆盖：
  - pipeline 忽略瞬时 `parse_result.bundle`，改为从 DB authority 重新读取；
  - 若 DB authority 缺失，即使 parse service 返回 transient bundle，pipeline 也会 fail closed。

## 6. 本轮 commit hash 与回退点说明
- 本轮代码实现 commit：`e0152d7` (`Enforce DB-backed structured preprocess handoff`)。
- 回退点：`85a9103`。

## 7. 本轮修复的根因与预期消除的下游症状
- 修复根因 1：`ArchitectAdditionPipeline` 不再把 `parse_result.bundle` 直接传给 `StructuredPreprocessConsumer`；consumer 改为经 upstream repository 解析 `paper_parses_mineru_structured_extraction` + `parse_bundles_mineru_structured_extraction` 的一致 authority source。
- 修复根因 2：`provider_gateway` 不再在模块导入阶段强依赖 `google` / `openai` SDK；官方 pytest 收集路径不再因为可选 provider 缺包而在导入期崩溃。
- 预期消除的下游症状：
  - `ARCH-DB-HANDOFF-BYPASS`
  - `EVIDENCE-ENTRYPOINT-NOT-RUNNABLE`
  - “只能靠 ad hoc 脚本证明 DB handoff”的证据缺口

## 8. 仍未解决的问题 / 风险 / 缺口
- 工作区仍有大量与本轮无关的脏改动（`runs/`、`.cache/paper_claim_graph/embeddings/`、以及已存在的 `paper_claim_graph/cli.py` / `paper_claim_graph/phase1/architecture_pipeline.py`），本轮未纳入提交。
- `provider_gateway` 现在把 optional provider import 推迟到运行时；真正调用缺失 SDK 的 live provider 路径时仍会按运行时缺依赖失败，这属于当前环境缺包，不属于本轮 PaperParse handoff 回归。
