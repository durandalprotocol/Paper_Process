# execute-report-v1

## 1. 本轮输入需求 / PRD
- 用户要求：按 `human_input_doc/2026-04-01-architect-addition/` 全新 PRD 继续项目，不继承旧 runs 业务产物，新产物只写入 `docs/runs/2026-04-12-architect-addition-prd-refresh/`。
- 本轮直接读取：`index.md`、`acceptance-standards.md`、`object-lifecycle-table.md`、`PSQL-Schema-Registry.md`、`shared-semantics.md`。

## 2. 本轮重点目标与输入来源
- 重点目标：先修阻断当前代码库真实回归的根问题——缺少可选 provider SDK 时，Phase1/CLI 模块在 import 阶段直接崩溃，导致无法执行 PRD 对齐测试与入口验证。
- 输入来源：`acceptance-standards.md` 的逐条否决制要求不能靠 warning/degraded 掩盖失败；当前实现连本地验证入口都无法启动，因此必须先把 optional provider 依赖改成运行时显式报错，而不是导入时崩溃。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - 将 `openai` SDK 改为可选导入；仅在真实 embedding live route 被调用时才报错。
- `paper_claim_graph/providers/openai_compatible.py`
  - 将 `openai` SDK 改为可选导入；未安装时返回明确 `ProviderCallError`。
- `paper_claim_graph/providers/gemini_native.py`
  - 将 `google-genai` SDK 改为可选导入；未安装时返回明确 `ProviderCallError`。
- `tests/conftest.py`
  - 为 pytest 注入仓库根目录，保证 `paper_claim_graph` / `server` 包可直接导入。

## 4. 本轮实际运行的真实命令
- `pytest tests/test_phase1_release_fragments.py tests/test_upstream_prd_alignment.py`
  - 初次失败：`ModuleNotFoundError: No module named 'paper_claim_graph' / 'server'`
- `PYTHONPATH=. pytest tests/test_phase1_release_fragments.py tests/test_upstream_prd_alignment.py`
  - 失败定位到根因：`ModuleNotFoundError: No module named 'openai'`
- `PYTHONPATH=. pytest tests/test_phase2_relation_resolution.py tests/test_phase0_structured_normalization.py`
  - 同样失败于 `openai` 导入
- 修复后：`pytest tests/test_phase1_release_fragments.py tests/test_upstream_prd_alignment.py`
  - 结果：`26 passed`
- 修复后：`pytest tests/test_phase2_relation_resolution.py tests/test_phase0_structured_normalization.py`
  - 结果：`5 passed`
- `python -m paper_claim_graph.cli --help`
  - 结果：CLI 正常输出命令列表，入口导入恢复可用
- `python -m pytest tests/test_phase1_release_fragments.py -q`
  - 失败：当前 `python` 解释器无 `pytest` 模块；未作为回归结论使用

## 5. 本轮验证结果
- Phase1 release/context 相关回归通过。
- Upstream PRD alignment 测试通过。
- 相邻 Phase0/Phase2 回归通过。
- CLI 入口 `python -m paper_claim_graph.cli --help` 可正常启动。

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`d3bef9541ff5b42c88790bc6e4da82bbdad0e43e`
- 回退点：回退到该 commit 之前即可恢复到“provider SDK 缺失时 import 直接崩溃”的旧行为；保留该 commit 则仓库在无可选 SDK 环境下仍能完成非 live 路径验证。

## 7. 本轮修复的根因与预期消除的下游症状
- 根因：把可选 live provider SDK (`openai` / `google-genai`) 当成模块级硬依赖，污染了本地测试、CLI 导入、非 live 回归路径。
- 已修复后预期消除的下游症状：
  - pytest 收集阶段因 provider SDK 缺失直接中断
  - `paper_claim_graph.cli` 非 live 入口无法启动
  - PRD 对齐验证无法在最小环境执行

## 8. 仍未解决的问题 / 风险 / 缺口
- 工作区仍有未提交运行态脏改动，不属于本轮提交：`.opencode/runtime/current-phase.json`
- 工作区仍有大量未跟踪 `.cache/paper_claim_graph/embeddings/*.json` 缓存文件，不属于本轮提交。
- 本轮只先收敛“验证入口不可用”的根因；尚未开始逐项审查新 PRD 对 FinalClaimExtract / ClaimRelationBuild / ReportAssemble 结果面的更深层语义差距。
