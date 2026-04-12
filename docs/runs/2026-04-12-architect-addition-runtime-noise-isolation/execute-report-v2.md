# execute-report-v2

## 1. 本轮输入需求 / PRD
- 用户继续要求收敛 `architect-addition-runtime-noise-isolation`，本轮必须按 `diagnosis-report-v1` 修复 `AUDIT-RUNTIME-001`。
- 本轮正式输入：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`
  - `human_input_doc/2026-04-01-architect-addition/ReportAssemble/index.md`
  - `docs/runs/2026-04-12-architect-addition-runtime-noise-isolation/diagnosis-report-v1.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- diagnosis `fix_order#1/#2/#3`：修 `ArchitectAdditionPipeline.build()` 的 runtime-root 注入缺口，补 builder path 回归测试，再走真实 `run-create + phase0`。
- 对齐 `index.md:21-25,54-57`、`PluginPreprocess/index.md:25-29,47-52`、`PaperParse/index.md:24-29,34-39`：正式 authority 继续留在 `paper-assets/{paper_id}/parse/mineru/`，但运行态 manifest / preprocess PDF 必须脱离 tracked `paper-assets/.runtime/`。

## 3. 本轮实际修改的代码范围
- `server/orchestrator/pipeline.py`
  - `ArchitectAdditionPipeline.build()` 现在在 `paper_assets_root == settings.paper_assets_root` 时统一注入 `settings.paper_assets_runtime_root` 到共享 `PaperAssetWorkspace`。
- `server/stages/paper_parse/service.py`
  - 补齐 repo-relative runtime 路径解析：`normalized_pdf_path` 若落到 repo `.cache/...`，parse service 会先尝试 `workspace.root`，再回退到 `workspace.root.parent`，避免 builder 修复后 parse 路径反而失配。
- `tests/test_upstream_prd_alignment.py`
  - 新增 builder 注入测试：直接断言 `ArchitectAdditionPipeline.build()` 产出的 preprocess / parse workspace 的 `runtime_root` 不再是 `None`。
  - 新增 builder seed-path 测试：直接走 `build() -> seed_upstream_authority()`，断言 `normalized_pdf_path`、`normalized_asset_root`、`parse_manifest_path` 不再落到 `paper-assets/.runtime/`。

## 4. 本轮实际运行的真实命令
- `git status --short --branch && git rev-parse HEAD`
- `python -m unittest tests.test_upstream_prd_alignment`
- `python -m unittest tests.test_upstream_prd_alignment tests.test_phase3_cluster tests.test_phase2_relation_resolution tests.test_phase1_release_fragments`
- `python - <<'PY' ... ArchitectAdditionPipeline.build(paper_assets_root=Path('paper-assets'), repository_mode='postgres') ... intake_service.run(...) ... preprocess_service.run(...) ... parse_service.run(...) ... compare paper-assets/.runtime before/after ... PY`
  - 实际 build-path 运行 id：`b1365aa2-96d8-4d46-a13d-a2f71d209f35`
- `python -m paper_claim_graph.cli run-create --run-id 9057b6aa-3458-42b3-9a37-4da2b9aff9d0 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli phase0 --run-id 9057b6aa-3458-42b3-9a37-4da2b9aff9d0 --input-root paper-assets --paper-limit 5 --paper-concurrency-limit 4 --l1-timeout-sec 45 --visual-timeout-sec 60 --network-worker-limit 64`
- `python -m paper_claim_graph.cli run-status --run-id 9057b6aa-3458-42b3-9a37-4da2b9aff9d0`
- `python -m paper_claim_graph.cli phase0-status --run-id 9057b6aa-3458-42b3-9a37-4da2b9aff9d0`
- `python -c "... compare paper-assets/.runtime before/after ..."`
- `git add server/orchestrator/pipeline.py server/stages/paper_parse/service.py tests/test_upstream_prd_alignment.py && git commit -m "Unify builder runtime workspace routing"`

## 5. 本轮验证结果
- 测试：`tests.test_upstream_prd_alignment` 18/18 通过；扩展回归集 47/47 通过。
- 真实 builder path 验证：
  - `ArchitectAdditionPipeline.build(... paper-assets ...)` 输出：
    - `preprocess_runtime_root=/home/porter/codebase/paper/paper_process/.cache/paper_claim_graph/paper-assets-runtime`
    - `parse_runtime_root=/home/porter/codebase/paper/paper_process/.cache/paper_claim_graph/paper-assets-runtime`
    - 两者都不再是 `None`。
  - 对真实 paper `047df938-9adf-4249-b4ff-f329659c4149` 走 `intake -> preprocess -> parse(local_reuse)` 后：
    - `normalized_pdf_path=/home/porter/codebase/paper/paper_process/.cache/paper_claim_graph/paper-assets-runtime/047df.../preprocess/plugin-prepared/normalized/input.pdf`
    - `runtime_parse_manifest_path=/home/porter/codebase/paper/paper_process/.cache/paper_claim_graph/paper-assets-runtime/047df.../parse/parse-artifact-manifest.json`
    - `parse_status=reused`
    - `paper_assets_dot_runtime_changed_files=[]`
- 真实正式入口 rerun：`9057b6aa-3458-42b3-9a37-4da2b9aff9d0`
  - `run-status`：`invalid_run=false`、`blocked_after_phase=null`、`gate_failures=[]`、`completed_phases=["phase0"]`、`next_phase="phase1"`。
  - `phase0-status`：`authority_mode=structured_preprocess_db_authority`、`formal_db_paper_count=5`、`artifact_path_mismatch_papers=[]`。
  - rerun 前后 `paper-assets/.runtime/` 比对：文件数仍是 `10`，`changed_files=[]`，没有新增或刷新。
  - `git status --short --branch` 在提交后恢复为空工作树。

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`0821ac7` — `Unify builder runtime workspace routing`
- 回退到 `0821ac7^` 会恢复 builder entrypoint 的 `runtime_root=None` 行为，并重新暴露 seed path 写入 `paper-assets/.runtime/` 的风险。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1（diagnosis root_cause_1）：`ArchitectAdditionPipeline.build()` 没有给正式 `paper-assets` root 注入 `settings.paper_assets_runtime_root`。
  - 已修：builder 统一给 preprocess / parse 共享 workspace 注入 runtime root。
- 根因 2（本轮连带发现）：builder 修复后，`PaperParseService` 仍按 `workspace.root / relative_path` 解析 `.cache/...` repo-relative 归一化 PDF，会把新 runtime 路径误判为缺失。
  - 已修：parse service 增加 repo-root fallback，和 preprocess 路径解析保持一致。
- 预期消除：
  - `run-create/seed` 不再继续把 preprocess PDF 和 parse manifest 写到 `paper-assets/.runtime/`；
  - builder path 与 phase0/discover/DB-indexed path 的 runtime routing 合同重新统一；
  - audit blocker `AUDIT-RUNTIME-001` 所指的活动脏写分支被关闭。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 本轮真实正式入口只重跑到 `phase0`，没有重新跑完整 `phase1-3`；当前只证明 runtime-noise 隔离和 phase0 健康未被破坏。
- 仓库里历史遗留的 `paper-assets/.runtime/` 旧文件仍存在；本轮验证的是“不再新增/刷新”，没有清理这些旧残留。
