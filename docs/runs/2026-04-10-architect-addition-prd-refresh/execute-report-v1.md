# execute-report-v1

## 1. 本轮输入需求 / PRD
- 用户要求按全新 PRD 与最新 acceptance 重新推进，不继承旧 runs 结论。
- 正式输入：
  - `/home/porter/codebase/paper/paper_process/human_input_doc/2026-04-01-architect-addition/index.md`
  - `/home/porter/codebase/paper/paper_process/human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `/home/porter/codebase/paper/paper_process/human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - 以及本轮给定的各 stage PRD 文档

## 2. 本轮重点目标与输入来源
- 重点目标 1：把 `review verdict / transformation_actions / final_release_checks` 真正拆开，不能再把 review pass 直接当 final 放行。来源：acceptance 0.1、1.9、8.4。
- 重点目标 2：把 final 与 context 严格分流，context 不能当失败垃圾桶，也不能混入 final surface。来源：acceptance 0.3、0.4、7.5。
- 重点目标 3：保证 phase2 / phase3 只消费 authoritative final surface，而不是 reviewed/context/raw fallback。来源：acceptance 0.5、8.2、8.4。

## 3. 本轮实际修改的代码范围

### commit `46bb09a` — `fix review gating and context routing surfaces`
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - `final_release_checks` 改为显式接收 `review_verdict` 与 `review_passed`，不再把 final 放行和 review verdict 偷换。
  - 新增 `_routes_to_context_layer()` 与 `_context_reason()`，只允许语义上本来属于 context 的对象进入 context layer。
  - 新增 `phase1d.reviewed_claims` 投影，分离 reviewed surface 与 final/context surface。
  - 调整 `_classify_claim_identity()`，优先按 guideline / cited alias 语义判定 `claim_role` / `source_scope`。
- `paper_claim_graph/cli.py`
  - `phase1d/reviewed_claims.json` 与 `phase1n/normalized_claims.json` 改为优先导出 `phase1d.reviewed_claims`，不再用 final+context 拼装伪 reviewed surface。

### commit `9cdb4c3` — `harden final-only phase2 phase3 surfaces`
- `paper_claim_graph/db/phase1_repo.py`
  - `load_claim_surface_by_paper()` 改为强制读取 `phase1d.final_claims/final_evidences/final_entities`。
  - 删除 phase2/phase3 对 raw `claims/evidences/entities` 的 fallback，缺失 authoritative final surface 时直接报错阻断。
- `paper_claim_graph/phase3/review_report.py`
  - 明确 review report 只是审计视图；`quality_flags` / `degraded` / reference gaps 不会扩展 authoritative final surface，也不能替代 final gate。
- `paper_claim_graph/phase3/final_report.py`
  - 显式声明 final report 只渲染 authoritative final-claim surface，不把 reviewed/context/warning/degraded 包装成最终结论。

## 4. 本轮实际运行的真实命令
- `python -m compileall paper_claim_graph logs.py validators.py`
- `uv pip install --python "/home/auto-continue/.venv/bin/python" -r requirements.txt`
- `python -m paper_claim_graph.cli --help`
- `python -m paper_claim_graph.cli phase3 --help`
- 多个内联 Python 验证脚本：
  - 验证 final gate / context routing 边界
  - 验证 `_classify_claim_identity()` 对 guideline / cited / current paper 的语义判定
  - 验证 `reviewed_claims` 导出与 `final_claims` 导出已分离
  - 验证 `Phase1Repository.load_claim_surface_by_paper()` 缺失 `phase1d` authoritative surface 时直接报错，不再 fallback 到 raw claims
  - 验证 phase3 final report 不泄露 `quality_flags` 标记，且带有 authoritative-final-only guardrail 文案

## 5. 本轮验证结果
- `compileall` 通过，修改后的 Python 文件可编译。
- CLI 入口可正常加载并输出帮助：`--help` 与 `phase3 --help` 均成功。
- 内联验证确认：
  - review pass 与 final gate 已分离；`review_verdict=revise` 仍可通过 final gate，但前提是 gate 明细全部通过。
  - 只有语义上属于 `cited/guideline/speculative` 的对象会进入 context layer；缺证据或 gate 失败对象不会被改名塞进 context。
  - `guideline` / `cited study alias` / `current study alias` 的 `claim_role` 与 `source_scope` 判定按语义而不是 chunk 来源。
  - phase2/phase3 读取 phase1 surface 时，若 authoritative final surface 缺失，会直接抛错阻断，而不是回退到 raw extraction surface。
  - phase3 final report 不包含注入到 route `quality_flags` 的测试标记，证明风险标记不会被当作 final 结论内容继续传播。

## 6. 本轮 commit hash 与回退点说明
- `46bb09a`：第一组改动回退点，聚焦 phase1 review/final/context 边界与 reviewed surface 投影。
- `9cdb4c3`：第二组改动回退点，聚焦 phase2/phase3 authoritative-final-only 消费边界。

## 7. 本轮修复的根因与预期消除的下游症状
- 根因 1：review verdict 和 final release gate 在 phase1 中语义混叠。
  - 预期消除：`verdict=pass/revise` 被直接当 final 放行、`reviewed_claims` 与 `final_claims` 混层、context/final 边界失真。
- 根因 2：phase2/phase3 读取 phase1 数据时允许回退到 raw extraction surface。
  - 预期消除：非 authoritative final claims 被错误建图、进入 cross-paper relation、进入 cluster / matrix / final report。
- 根因 3：报告层未明确声明只消费 authoritative final surface。
  - 预期消除：review/context/warning/degraded 被误读为当前论文正式结论。

## 8. 仍未解决的问题 / 风险 / 缺口
- 本轮完成了最小相关真实入口验证和结构化脚本验证，但还没有在真实 run 数据上完整重跑 `phase1 -> phase2 -> phase3` 全链路。
- 仓库当前环境未直接提供可立即复用的本轮新 run 实例与已验证数据库运行态，因此全链路 CLI 真跑未在本轮完成。
- 用户修改中的 PRD 输入文件 `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md` 保持未提交状态，未纳入本轮代码提交。
