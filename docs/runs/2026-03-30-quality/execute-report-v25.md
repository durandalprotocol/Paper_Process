# execute-report-v25

## 1. 本轮输入需求 / PRD
- 用户目标已切换：旧 `26aae9f0-0558-4598-920e-fcfaff352f1a` 只保留为 3-paper truthful no-overlap baseline；主路径必须切到 larger-corpus expanded run。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游正式产物：`execute-report-v24.md` / `audit-report-v24.md` / `diagnosis-report-v21.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 对应 blocker：
  - `AUDIT-V24-prd-cross-paper-goal-still-unmet`
  - `AUDIT-V24-execution-direction-still-misaligned-with-latest-user-goal`
- diagnosis-v21 主计划：`paper-assets inventory -> 新 run_id -> expanded run_manifest.json.papers -> phase0 -> phase1 -> phase2 -> phase3`
- 本轮重点：
  1. 把 authoritative 主路径切到 expanded run `a8b31a18-b797-46b6-a375-4e9e1e9993d2`。
  2. 锁定当前 repo 实际可直接纳入的 10-paper inventory，并把 10 vs 15 缺口讲清楚。
  3. 修掉新 run 首次暴露的 phase0/phase1 主链阻断。
  4. 按用户新要求把 Phase II / L2 并发提到 64，并在 expanded run 上真实跑 phase2 / phase3。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/db/phase0_repo.py`
  - 修复 JSONB 读取：DB 驱动已返回 `dict/list` 时，不再二次 `json.loads(str(...))`。
- `paper_claim_graph/cli.py`
  - phase0 snapshot 读取改为同样的 JSON-ish 容错解码。
  - 新增 `_ensure_phase0_artifacts_available(...)`，在 phase1 / phase2 前若本地 `papers/<paper>/phase0/*` 缺失，优先从 DB projection 回填再继续主链。
  - phase2 CLI / run-all 增加 `--l2-concurrency-limit`，并写入 run control /日志。
- `paper_claim_graph/phase2/relation_resolution.py`
  - 将 phase2 relation classification / contradiction feedback 改成可并发的 L2 调用路径。
  - 默认并发提升到 `64`（也可通过 `--l2-concurrency-limit` 显式指定）；本轮真实命令使用 `64`。
- `paper_claim_graph/db/run_control.py`
  - resume command 支持回放 `--l2-concurrency-limit`。
- `docs/runs/2026-03-30-quality/execute-report-v25.md`
  - 本轮正式执行报告。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2 --input-root paper-assets --paper-concurrency-limit 1`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2`
- `$env:PAPER_CLAIM_GRAPH_L2_RELATION_PARALLELISM='64'; ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2`
- `./.venv/Scripts/python.exe -m py_compile "paper_claim_graph/cli.py" "paper_claim_graph/db/phase0_repo.py" "paper_claim_graph/db/run_control.py" "paper_claim_graph/phase2/relation_resolution.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2 --l2-concurrency-limit 64 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2 --force`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2`
- `git log -5 --oneline`

## 5. 本轮验证结果

### 5.1 authoritative 主路径已切到 expanded run；旧 3-paper run 仅保留为 baseline
- 旧 baseline：`26aae9f0-0558-4598-920e-fcfaff352f1a`
  - `paper_count=3`
  - `candidate_pair_count=0`
  - `relation_count=0`
  - `linked_relation_count=0`
  - `multi_paper_cluster_ratio=0.0`
  - `cross_paper_contract_status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`
- 新 authoritative 主路径：`a8b31a18-b797-46b6-a375-4e9e1e9993d2`
  - `paper_count=10`
  - `run_manifest.json.papers=10`
  - 旧 3-paper run 不再承担 PRD 主完成路径。

### 5.2 authoritative input inventory 与 10 vs 15 缺口
- 当前 `paper-assets/` 下可直接 discover 的有效论文数是 `10`。
- paper_id 列表：
  - `017e8499-ef4b-4594-a8b9-41f53cb4e00a`
  - `047df938-9adf-4249-b4ff-f329659c4149`
  - `421d9bad-3da5-45d1-80d4-fe7358168e7e`
  - `43f27450-d478-44c8-a971-ab65e99e00b4`
  - `6b096273-6ddd-406f-838d-753be2b99ff0`
  - `8600173d-3f5a-454b-8a18-1616e2f83a74`
  - `9e4e43f4-9eb4-4a00-b531-bce32dac7826`
  - `d314718b-6bec-4967-b2f9-6bf64e6c8ecb`
  - `d93e9a5b-ccfd-4beb-bb50-9990b9176da3`
  - `d9d50700-a37f-4efe-857a-06d0ef06ca1c`
- 与用户 15 篇目标相比，当前 repo 还缺 `5` 篇；本轮没有在仓库里发现额外 5 篇可直接纳入的有效输入目录。

### 5.3 phase0 并发失败根因、修复与验证
- 首次 expanded run 上，phase0 并发执行后 `run_manifest` 对全部 paper 记录为失败；核心错误是 `JSONDecodeError`。
- 根因有两个：
  1. PostgreSQL JSONB payload 已被驱动解成对象时，读取代码仍然 `json.loads(str(...))`。
  2. phase1 / phase2 假定本地 `runs/<run>/papers/<paper>/phase0/*` 必然存在；一旦本地落盘缺失，不能自动从 DB projection 回填。
- 修复后验证：
  - 顺序重跑 `phase0 --paper-concurrency-limit 1`，10/10 papers 均真实写出 phase0 PRD tree 与 `papers/<paper>/phase0/{text.json,visuals.json,prepared.md}`。
  - 后续 `phase1` 在同一 expanded run 上真实跑完。

### 5.4 Phase II / L2 并发已提到 64，并已做真实验证
- 我把 phase2 relation-resolution 改成可并发 L2 调用，并增加 CLI 参数 `--l2-concurrency-limit`。
- 真实加速命令：
  - 首次验证：`$env:PAPER_CLAIM_GRAPH_L2_RELATION_PARALLELISM='64'; ... phase2 ...`
  - 显式入口验证：`... phase2 --run-id a8b31a18-b797-46b6-a375-4e9e1e9993d2 --l2-concurrency-limit 64 --force`
- 真实结果（以最终 force rerun 后产物为准）：
  - `cross_paper_relations.json.route.l2_concurrency_limit=64`
  - `attempted_live_calls=445`
  - `successful_live_calls=445`
  - `candidate_pair_count=453`
  - `relation_count=453`
  - `contradiction_count=1`

### 5.5 新 expanded run 的当前 authoritative 结果
- `phase0`: completed
- `phase1`: completed
- `phase2`: completed
- `phase3`: 真实产物已生成，但 gate 结论 blocked，`run_status.blocked_after_phase=phase3`，`gate_failures=["P3-G01"]`
- 新 run 关键结果：
  - `final-output.summary.paper_count=10`
  - `final-output.summary.claim_count=138`
  - `final-output.summary.evidence_count=138`
  - `final-output.summary.closed_loop_passed=true`
  - `final-output.summary.cross_paper_contract_status=linked_cross_paper_synthesis_present`
  - `claim_clusters.summary.cluster_count=89`
  - `claim_clusters.summary.linked_relation_count=145`
  - `claim_clusters.summary.multi_paper_cluster_ratio=0.022`
  - `final_report.txt` 明确写：`Status: linked_cross_paper_synthesis_present`

### 5.6 为什么 phase3 仍 blocked
- `P3-G01` 不是“没有 cross-paper relation”；相反，新 run 已经出现了 `453` 条 relation、`145` 条 linked relation，并且 `cross_paper_contract_status=linked_cross_paper_synthesis_present`。
- 当前 gate 卡在：`multi_paper_cluster_ratio < 0.3`。本轮 force rerun 后 ratio 仍是 `0.022`，因此 phase3 被 gate 挡下。
- 这说明：expanded run 已经把主路径从“0 relation / 0 synthesis”推进到“有真实 cross-paper synthesis，但 Phase3 质量 gate 仍不达标”。

## 6. 本轮 commit hash 与回退点说明
- 实现边界 commit：`e3246cf` — `fix expanded run phase hydration and phase2 concurrency`
- 该回退点会同时撤销：
  - phase0 DB projection / artifact hydration 修复
  - phase2 L2 并发控制与 CLI/run-control 接口
  - 本轮 expanded run 可继续推进到 phase2/phase3 的实现基础

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修复根因 1：expanded run 的 phase0 DB-first 读取链在 JSONB payload 上不 truthfully 兼容驱动已解码对象。
  - 预期消除下游症状：不再因 `JSONDecodeError` 把 expanded run 卡死在 phase0/phase1 交界。
- 修复根因 2：phase1 / phase2 过度依赖本地 phase0 文件，不会从 DB projection 自恢复。
  - 预期消除下游症状：当本地 phase0 files 缺失时，不必整轮重做才能继续 expanded run。
- 修复根因 3：Phase II / L2 relation classification 之前没有 64 级并发执行面。
  - 预期消除下游症状：expanded-scope run 在 phase2 上不再保守串行，能更快得到 cross-paper surface。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 当前 authoritative expanded run 虽然已经出现 `linked_cross_paper_synthesis_present`，但 `phase3` 仍被 `P3-G01` 阻断；本轮不能宣称 done。
- `multi_paper_cluster_ratio=0.022` 仍远低于当前 phase3 gate 的 `0.3` 期望，这个 gate 与当前 expanded corpus 的真实 business truth 是否匹配，仍需后续 audit 复核。
- 当前 repo authoritative input 上限仍只有 `10` 篇，不是用户目标 `15` 篇；缺失的 `5` 篇仍未接入。
- 旧 3-paper baseline 仍保留用于 regression / truthful no-overlap 对照，但不应再被当作 PRD 主完成路径。
