# execute-report-v1

## 1. 本轮输入需求 / PRD
- runtime: `.opencode/runtime/current-phase.json`
- prior task reports:
  - `docs/runs/2026-04-09-phase0-legacy-cleanup/execute-report-v1.md`
  - `docs/runs/2026-04-09-phase0-legacy-cleanup/audit-report-v1.md`
  - `docs/runs/2026-04-09-phase0-status-semantics/execute-report-v1.md`
  - `docs/runs/2026-04-09-phase0-status-semantics/audit-report-v1.md`
- PRD / control docs:
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/StructuredPreprocess/index.md`

## 2. 本轮重点目标与对应输入来源
- 处理上一轮 audit 留下的非阻断后续项：补一条真实 `phase0` 样本，证明 live `exact_match` / `legacy_name_normalized` 的可得性边界。
- 保持 PRD 边界不变：DB formal rows 仍是唯一正式 authority；snapshot / `runs/` 只作为 debug projection；不能通过放宽 authority 或静默吞错来“制造样本”。

## 3. 本轮实际修改的代码范围
- 无代码修改。
- 新增执行产物：`docs/runs/2026-04-09-phase0-alignment-sample-proof/execute-report-v1.md`

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git log --oneline -5`
- `python -m paper_claim_graph.cli phase0-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `python -m paper_claim_graph.cli phase0-status --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `python -m paper_claim_graph.cli phase0 --run-id 7f6de0ff-5c75-4b05-926c-f0d0de6fe001 --paper-id 43f27450-d478-44c8-a971-ab65e99e00b4 --paper-concurrency-limit 1`
- `python -m paper_claim_graph.cli phase0-status --run-id 7f6de0ff-5c75-4b05-926c-f0d0de6fe001`
- `python - <<'PY' ...`（扫描 `runs/*/run_manifest.json` + `meta.run_snapshots`，统计 live phase0 alignment 分类）

## 5. 本轮验证结果
- 新真实 run `7f6de0ff-5c75-4b05-926c-f0d0de6fe001` 单篇 paper `43f27450-d478-44c8-a971-ab65e99e00b4` 跑通 `phase0`，`phase0-status` 真实输出为：
  - `authority_mode=structured_preprocess_db_authority`
  - `formal_db_paper_count=1`
  - `snapshot_paper_count=1`
  - `artifact_path_alignment=exact_match`
  - `artifact_paths_match=true`
  - `historical_debug_projection_partial_papers=[]`
  - `legacy_name_normalized_papers=[]`
- 历史 run `142f6054-e8ac-478f-8102-25afff8c4d75` 仍真实落在 `historical_debug_projection_partial`：snapshot 只有 3 条主 debug artifact，manifest 有 12 条文件路径。
- 对全部本地 manifest + DB phase0 snapshot 的真实扫描结果：
  - `exact_match=51`
  - `legacy_name_normalized=0`
  - `historical_debug_projection_partial=23`
  - `mismatch=0`
- 因此本轮得到的精确边界是：
  - `exact_match` 已经可以通过真实 live `phase0` run 直接获得。
  - 当前仓库可见的真实数据里没有 `legacy_name_normalized` 样本；现有数据只分成“snapshot 与 manifest 完全一致”或“历史 snapshot 只保留 3 个主文件，因而落到 partial”。

## 6. 本轮 commit hash 与回退点说明
- 文档提交：待本轮提交后补充。
- 回退边界：删除 `docs/runs/2026-04-09-phase0-alignment-sample-proof/execute-report-v1.md` 并回退到上一提交即可撤销本轮执行文档。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 本轮没有改代码；修的是“证据缺口”。
- 现在已有真实 live `exact_match` 样本，不再只能靠 direct classifier case 证明 exact-only 语义。
- 同时把 `legacy_name_normalized` 的当前边界说清：若不单独回填历史 snapshot 或制造旧 alias-only snapshot 数据，现有真实数据面里拿不到该状态。

## 8. 本轮仍未解决的问题 / 风险 / 主动承认的缺口
- 本轮没有产出真实 `legacy_name_normalized` 样本。
- 原因不是 CLI 分类逻辑不可达，而是当前真实数据面不存在“snapshot 与 manifest 仅别名不同、且没有 optional gap”的 run/paper 组合。
- 若后续必须补这类 live 证据，只能单独做历史 snapshot 数据回填 / 重投影，或保留一批只含 legacy alias 的历史 snapshot 作为审计样本；这已经超出本轮 evidence-only scope。
