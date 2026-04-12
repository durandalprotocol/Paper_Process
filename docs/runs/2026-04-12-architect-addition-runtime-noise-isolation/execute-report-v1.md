# execute-report-v1

## 1. 本轮输入需求 / PRD
- 用户目标：隔离运行态噪音，避免 rerun 每次污染工作树，同时不破坏已通过的 5-paper 验收链路。
- 本轮正式输入：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`
  - 通过基线：`docs/runs/2026-04-11-architect-addition-fresh-card-rerun/audit-report-v5.md`、`docs/runs/2026-04-12-architect-addition-p3-g04-closure/audit-report-v1.md`

## 2. 本轮重点目标与对应输入来源
- 对齐 `index.md:21-25,54-57`：数据库是唯一正式转递源，`runs/` 只做调试入口，正式 parse authority 仍应落在 `paper-assets/{paper_id}/parse/mineru/`。
- 对齐 `PluginPreprocess/index.md:25-29,47-52,55-57`：预处理必须防止把文件系统脏状态直接推给 parser，并把 reuse/rerun 决策显式记录为正式信息。
- 对齐 `PaperParse/index.md:24-29,34-39,41-46`：正式 parse bundle 继续定位到 `paper-assets/{paper_id}/parse/mineru/`，但 parse manifest 这类运行态补充物不应继续污染 tracked tree。
- 对齐 `ReportAssemble/index.md:41-52` 与 `acceptance-standards.md:17-23`：不能用忽略正式结果的方式“假装干净”，只能把运行态副产物隔离出去。

## 3. 本轮实际修改的代码范围
- `server/core/settings.py`
  - 新增 `paper_assets_runtime_root`，默认落到已忽略的 `.cache/paper_claim_graph/paper-assets-runtime/`。
- `server/infrastructure/storage/paper_assets.py`
  - 把 parse manifest、plugin preprocess 归一化 PDF 的写入面切到 `runtime_root`；正式 parse bundle 仍保留在 `paper-assets/{paper_id}/parse/mineru/`。
  - 保留 `legacy_parse_manifest_path()` 与回退读取，避免破坏现有正式链路。
- `server/infrastructure/clients/mineru_client.py`
  - `inspect_bundle()` 在 bundle 结构真实完整时自动回填 runtime manifest；不再要求 tracked legacy manifest 先被覆盖才算 structured-ready。
- `server/stages/plugin_preprocess/service.py`
  - 当 runtime root 位于 repo 级 `.cache/` 时，把路径相对化到 repo root，而不是写成绝对路径。
- `paper_claim_graph/cli.py`
  - phase0 发现/加载 paper 时统一通过 `PaperAssetWorkspace(..., runtime_root=...)` 读取 runtime manifest；DB-indexed 路径也会先触发 runtime manifest 回填。
- `.gitignore`
  - 显式忽略 `paper-assets/.runtime/`，兼容旧运行残留。
- `.opencode/runtime/current-phase.json`
  - 从 git 跟踪中移除，保留同路径运行态语义；后续闭环 state 仍在本地同路径读写，但不再污染工作树。
- `tests/test_upstream_prd_alignment.py`
  - 回归：bundle inspection 在缺 runtime manifest 时会自动回填并保持 structured-ready。
  - 新增：runtime root 位于 repo `.cache/` 时，plugin preprocess 输出路径仍保持 repo-relative，不写绝对路径。

## 4. 本轮实际运行的真实命令
- `git status --short --branch`
- `python -m unittest tests.test_upstream_prd_alignment tests.test_phase3_cluster tests.test_phase2_relation_resolution tests.test_phase1_release_fragments`
- `python -m paper_claim_graph.cli --help`
- `python -m paper_claim_graph.cli phase0 --help`
- `python -m paper_claim_graph.cli run-create --help`
- `python -m paper_claim_graph.cli run-create --run-id 03bf04d2-eafa-464d-8369-da65afcde5b2 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli phase0 --run-id 03bf04d2-eafa-464d-8369-da65afcde5b2 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli phase0-status --run-id 03bf04d2-eafa-464d-8369-da65afcde5b2`
- `python -m paper_claim_graph.cli run-status --run-id 03bf04d2-eafa-464d-8369-da65afcde5b2`
- `git diff --stat && git diff --cached --stat`
- `git add .gitignore paper_claim_graph/cli.py server/core/settings.py server/infrastructure/clients/mineru_client.py server/infrastructure/storage/paper_assets.py server/stages/plugin_preprocess/service.py tests/test_upstream_prd_alignment.py && git commit -m "Isolate paper asset runtime noise"`
- `python -m paper_claim_graph.cli run-create --run-id 51712595-51c2-4490-b43d-80ef2683c451 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli phase0 --run-id 51712595-51c2-4490-b43d-80ef2683c451 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 51712595-51c2-4490-b43d-80ef2683c451`
- `git status --short --branch`

## 5. 本轮验证结果
- 单测 / 回归：`45/45` 通过。
- 5-paper 真实入口回归（run `03bf04d2-eafa-464d-8369-da65afcde5b2`）：
  - `phase0-status` 显示 `authority_mode=structured_preprocess_db_authority`、`formal_db_paper_count=5`、`artifact_path_mismatch_papers=[]`。
  - `run-status` 显示 `invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`，5 篇 paper 全部完成 `phase0`。
- 提交后再次真实入口回归（run `51712595-51c2-4490-b43d-80ef2683c451`）：
  - `run-status` 显示 `completed_phases=["phase0"]`、`next_phase="phase1"`、`invalid_run=false`、`gate_failures=[]`。
  - rerun 前后 `git status --short --branch` 都是空工作树；运行过程中未再出现 `paper-assets/.runtime/`、`paper-assets/*/preprocess/`、`.opencode/runtime/current-phase.json` 新脏改。

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`43de621` — `Isolate paper asset runtime noise`
- 回退到 `43de621^` 会恢复：tracked `.opencode/runtime/current-phase.json`、`paper-assets` 树内 runtime 写入、以及缺 runtime manifest 时的旧 inspection 行为。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：parse manifest 与 plugin preprocess 归一化 PDF 写在 repo 内 tracked/可见目录，rerun 会持续制造工作树噪音。
  - 已修：把这类运行态副产物迁到独立 runtime root；正式 parse bundle 仍保留在 PRD 要求的 authority 目录。
- 根因 2：`inspect_bundle()` 依赖 legacy manifest 完整性，导致为了“补齐”结构化就绪状态不得不覆盖 tracked manifest。
  - 已修：当 parse bundle 真实完整时自动生成 runtime manifest，并兼容读取旧 manifest。
- 根因 3：`.opencode/runtime/current-phase.json` 被 git 跟踪，闭环 state 每次更新都会变成工作树脏改。
  - 已修：保留同路径运行态语义，但移出版本控制。
- 预期消除的下游症状：
  - rerun 后不再新增 `paper-assets/.runtime/` 未跟踪噪音；
  - parse/preprocess 的 runtime 回填不再覆盖 tracked authority 文件；
  - execute/audit/diagnosis 闭环更新 state 时不再把工作树打脏。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 本轮真实入口只重跑到 `phase0`；未重新完整跑通 `phase1-3`。我保留了上游基线通过链路，并用相关回归测试 + 5-paper phase0 真实入口确认没有破坏上游 authority handoff，但本轮没有重新产出新的 full 5-paper final report。
- 历史 tracked `paper-assets/*/parse/parse-artifact-manifest.json` 仍留在仓库中作为旧基线文件；当前实现已停止继续覆盖它们，但本轮没有批量迁移或删掉这些历史文件。
