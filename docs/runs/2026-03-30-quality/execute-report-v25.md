# execute-report-v25

## 1. 本轮输入需求 / PRD
- 用户最新目标：`我有15个论文，不要吊死在一颗树上`。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 上游正式产物：
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\execute-report-v24.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v24.md`
  - `E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v21.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- audit blocker：
  - `AUDIT-V24-prd-cross-paper-goal-still-unmet`
  - `AUDIT-V24-execution-direction-still-misaligned-with-latest-user-goal`
- diagnosis-v21 主计划：执行 `step_1 -> step_5`，把 `26aae9f0-0558-4598-920e-fcfaff352f1a` 明确降级为 3-paper truthful baseline，并把主路径切到 larger-corpus authoritative run。
- 本轮执行目标：
  1. 锁定当前 repo 可直接纳入的 authoritative input inventory。
  2. 用大于 3 篇的 paper scope 创建新 run，而不是继续复用旧 3-paper run。
  3. 从新 scope 真实跑通 phase0 -> phase3，回答更大 corpus 下的 cross-paper truth。
  4. 若新 run 暴露主链 bug，优先修主链再继续跑。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/db/phase0_repo.py`
  - 修复 PostgreSQL JSONB 读取兼容性：当驱动已经把 `payload` 解成 `dict/list` 时，不再对其做 `json.loads(str(...))`。
  - 这是本轮 expanded-scope run 首次真实触发的 phase0 主链阻断点；不修这里，新 run 无法从 DB-first phase0 投影继续到 phase1。
- `paper_claim_graph/cli.py`
  - 对 phase0 snapshot 读取增加同样的 JSONB 容错解码，避免 `phase0-status` / snapshot 读取在 DB 已解码 payload 上再次报 `JSONDecodeError`。
- `docs/runs/2026-03-30-quality/expanded-paper-ids-v25.txt`
  - 锁定本轮 expanded authoritative scope 的 10 个 paper_id，避免再掉回 3-paper run。
- `docs/runs/2026-03-30-quality/authoritative-input-inventory-v25.json`
  - 记录当前 `paper-assets/` inventory：可直接发现 10 篇，较用户 15 篇目标仍缺 5 篇。
- `docs/runs/2026-03-30-quality/authoritative-snapshot-v25.json`
  - 新 10-paper authoritative snapshot。
- `runs/142f6054-e8ac-478f-8102-25afff8c4d75/*`
  - 新 expanded-scope run 的 manifest、phase0/1/2/3 artifacts、logs、reports。
- `docs/runs/2026-03-30-quality/execute-report-v25.md`
  - 本轮正式执行报告。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `./.venv/Scripts/python.exe -c "import uuid; print(uuid.uuid4())"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-create --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --input-root paper-assets --paper-ids-file "docs/runs/2026-03-30-quality/expanded-paper-ids-v25.txt"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --input-root paper-assets --paper-ids-file "docs/runs/2026-03-30-quality/expanded-paper-ids-v25.txt" && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `./.venv/Scripts/python.exe -m py_compile "paper_claim_graph/cli.py" "paper_claim_graph/db/phase0_repo.py"`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase0 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --input-root paper-assets --paper-ids-file "docs/runs/2026-03-30-quality/expanded-paper-ids-v25.txt" && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 142f6054-e8ac-478f-8102-25afff8c4d75`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli authoritative-snapshot --run-id 142f6054-e8ac-478f-8102-25afff8c4d75 --nearest-pair-limit 5 --output "docs/runs/2026-03-30-quality/authoritative-snapshot-v25.json"`
- `./.venv/Scripts/python.exe -c "...compare old 3-paper final-output with new 10-paper final-output and print top selected paper pairs..."`

## 5. 本轮验证结果

### 5.1 3-paper old run 已明确降级为 baseline，不再是主路径
- 旧 run：`26aae9f0-0558-4598-920e-fcfaff352f1a`
- 旧 baseline truth 仍是：`candidate_pair_count=0`、`linked_relation_count=0`、`status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`。
- 本轮主执行对象切到了新 run：`142f6054-e8ac-478f-8102-25afff8c4d75`，`run_manifest.json.papers=10`。

### 5.2 authoritative input inventory
- `paper-assets/` 当前可直接发现并纳入的有效论文数：`10`。
- 本轮 authoritative scope 文件：`docs/runs/2026-03-30-quality/expanded-paper-ids-v25.txt`
- 当前缺口：相对用户 15 篇目标，还缺 `5` 篇；本轮仓库里没有更多可直接 discover 的有效输入目录。

### 5.3 新 run 首次真实暴露的主链 bug 已修掉
- 第一次跑新 run 时，phase0 对所有 paper 都在 DB projection 读取处失败，错误一致为：`JSONDecodeError: Expecting property name enclosed in double quotes: line 1 column 2 (char 1)`。
- 根因：phase0 DB-first 读取把 PostgreSQL 已解码的 JSONB payload 再次 `json.loads(str(...))`，把 Python dict 字符串错误当成 JSON 解析。
- 修复后重跑同一 run，phase0 10/10 全部完成，后续 phase1/2/3 都真实跑通。

### 5.4 新 10-paper authoritative run 的 business truth
- 新 run_id：`142f6054-e8ac-478f-8102-25afff8c4d75`
- `run_manifest.json.papers`：`10`
- `authoritative-snapshot-v25.json.counts`：
  - `final_claim_count=133`
  - `candidate_pair_count=425`
  - `relation_count=425`
  - `linked_relation_count=159`
  - `independent_relation_count=266`
  - `cluster_count=84`
  - `multi_paper_cluster_ratio=0.083`
- `cross_paper_contract.status=linked_cross_paper_synthesis_present`
- 对比旧 3-paper baseline：从 `0/0/0` 直接切到了真实的 linked cross-paper synthesis surface；本轮不再是 zero-surface truth。

### 5.5 新 scope 下最显著的跨论文 surface
- `authoritative-snapshot-v25.json.paper_pair_blocked_reasons` 中 selected_candidate_count 最高的 paper pair：
  - `047df938... <-> 6b096273...`: `105`
  - `047df938... <-> 421d9bad...`: `62`
  - `017e8499... <-> 8600173d...`: `60`
  - `421d9bad... <-> 6b096273...`: `52`
  - `047df938... <-> d93e9a5b...`: `41`
- 结论：在更大 corpus 上，系统已经能回答“cross-paper truth 不是 0，而是存在大量可比 pair 与已链接关系”。

### 5.6 新 run 仍未通过 phase3 gate
- `run-status` 显示：`status=blocked`, `blocked_after_phase=phase3`, `gate_failures=["P3-G01"]`
- 直接原因：虽然已经有 `159` 条 linked relations，但 `multi_paper_cluster_ratio=0.083`，未满足当前 phase3 gate 对多论文 cluster 密度的要求。
- 这不是 scope 没切开的旧问题；scope 已切开，当前 blocker 已转成 **larger-corpus relation/cluster 质量审查问题**。

## 6. 本轮 commit hash 与回退点说明
- 代码与 authoritative run 产物提交：`d74188f` (`switch authoritative run to expanded paper corpus`)
- 回退边界：回退该提交会同时撤销：
  - JSONB phase0 DB-projection 修复
  - 10-paper scope inventory / paper list
  - 新 run `142f6054-e8ac-478f-8102-25afff8c4d75`
  - `authoritative-snapshot-v25.json`

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 修掉了 diagnosis-v21 `root_cause_1/root_cause_3` 的主路径问题：执行范围不再锁死在 3-paper authoritative scope。
- 修掉了 expanded-scope run 真正的工程阻断根因：phase0 DB-first JSONB 投影读取错误，导致新 run 无法 materialize。
- 预期已消除的下游症状：
  - audit 不应再阻断在“为什么还在 3 篇上打转”。
  - “当前 corpus 还是不是 0 surface”现在有新 authoritative artifact 直接回答：**不是**。
  - 后续问题应转向新 larger-corpus relation / cluster correctness，而不是继续怀疑是否切 scope。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 当前 repo 只发现 `10` 篇有效输入，不是用户口中的 `15` 篇；剩余 `5` 篇还未进入当前仓库可执行 inventory。
- 新 run 虽然已出现 `425` candidate pairs / `159` linked relations，但 `phase3 gate` 仍因 `P3-G01` 被阻断；这需要下一轮 audit/diagnosis 去判断是 gate 阈值问题、cluster 组织问题，还是 relation correctness 问题。
- 本轮没有并行处理 `9e4e authority gate` / `d9d5 antiplatelet normalization`；我刻意没有让这些局部 hardening 抢主链。
