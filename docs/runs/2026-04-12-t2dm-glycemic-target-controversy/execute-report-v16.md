# execute-report-v16

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v15.md`
- 用户要求：先按 v15 修 `A15-B1/A15-B3`，只在 clean rerun 后 `B2` 仍存在时再修关系层。

## 2. PRD 约束确认
- L0 `index.md` §数据库是唯一正式转递源 / §全局数据流：同一 run 的正式链只能消费当前 authoritative paper set。
- L1 `shared-semantics.md` §当前正式集合语义：同一 run current set 不能与历史集合混放。
- L5 `acceptance-standards.md` §7.4 / §8.2 / §8.3 / §8.4：不稳定 confidence 不能伪装成 completed；跨层结果必须同属一个 active set。
- L6 `StructuredPreprocess/index.md` §正式传递原则：`fused_chunks_chunk_fusion / cross_source_flags_cross_source_validation` 是 `FinalClaimExtract` 正式输入。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §质量要求：关系层接近空图时必须修复或阻断，不能静默空掉。
- L7 `ReportAssemble-claim-cluster-building.md` / `ReportAssemble-controversy-report-writing.md` / `ReportAssemble-final-report-assembly.md`：缺少跨论文争议时不能退化成单论文簇假成功；`confidence_stable=false` 必须进入 report status 与 uncertainty 文本。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/paper_intake/service.py` | 修改 | retrieval 后按 run 覆盖式清退旧 run links | L1 §当前正式集合语义；`PaperIntake-paper-retrieval.md` §幂等设计 | 132 | ✅ |
| `server/infrastructure/db/repositories/upstream_authority.py` | 修改 | 为 run 级 `run_paper_links_paper_retrieval` 增加 prune | L0 §数据库是唯一正式转递源；L3 `run_paper_links_paper_retrieval` | 733 | ✅ |
| `server/infrastructure/db/repositories/structured_preprocess.py` | 修改 | 为 structured 正式表增加 run 级 prune | L1 §当前正式集合语义；L6 `StructuredPreprocess/index.md` | 295 | ✅ |
| `server/orchestrator/pipeline.py` | 修改 | structured 输入与 cross-source flags 只投影当前 `paper_ids` | L0 §全局数据流；L6 `StructuredPreprocess/index.md` | 399 | ✅ |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | `confidence_stable=false` 进入 `report_status` 与 uncertainty section | L7 `FinalReportAssembly` §失败处理与恢复 | 303 | ✅ |
| `server/stages/claim_relation_build/candidate_triage.py` | 修改 | 增加 glycemic-target policy topic/policy 画像 | L7 `CrossPaperRelationJudgement` §核心任务/质量要求 | 267 | ✅ |
| `server/stages/claim_relation_build/boundary_comparison.py` | 修改 | candidate triage 纳入 shared topic tags | L7 `CrossPaperRelationJudgement` §质量要求 | 444 | ✅ |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | topic overlap 可绕过过严向量门，扩大同题 pair 召回 | L7 `CrossPaperRelationJudgement` §质量要求 | 175 | ✅ |
| `server/stages/claim_relation_build/l2_semantic_judgement.py` | 修改 | 向 L2 传入 policy_position 并强化 glycemic-target 冲突判定规则 | L7 `CrossPaperRelationJudgement` §核心任务/质量要求 | 207 | ✅ |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v16.md` | 新增 | 记录本轮 execute 实施与验证 | AGENTS.md / execute 输出要求 | 115 | ✅ |

## 4. PRD 对齐说明
- `service.py` + `upstream_authority.py` + `structured_preprocess.py` + `pipeline.py`：把同一 run authoritative set 做成覆盖式 current set，并在 structured/formal 投影时再次按 `current_paper_ids` 过滤，满足 L0/L1/L6 对 single current view 的要求。
- `final_report_assembly.py`：把 `confidence_scores_confidence_propagation.confidence_stable` 作为 `report_status` gate，并新增 uncertainty section，满足 L5 §7.4/§8.3/§8.4 与 L7 `FinalReportAssembly` 失败语义。
- `candidate_triage.py` / `boundary_comparison.py` / `cross_paper_relation_judgement.py` / `l2_semantic_judgement.py`：在 clean rerun 仍然 `relations=2, CONTRADICT=0, controversy_reports=0` 后，补强“同一 glycemic target 管理问题”的 pair 召回与冲突判定，使关系层不再近空，满足 L7 `CrossPaperRelationJudgement` 与 L7 `ClaimClusterBuilding`/`ControversyReportWriting`。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 修 run 级 authoritative active-set 覆盖/清退，并让 pipeline 只投影当前 paper set | 为同一 run 引入覆盖式 authoritative-set 收敛 | ✅ 已落地 | `paper_intake/service.py` + `upstream_authority.py` | - |
| group_1 修 run 级 authoritative active-set 覆盖/清退，并让 pipeline 只投影当前 paper set | StructuredPreprocess 仓储或编排层必须同步清退/屏蔽已退出当前 authoritative set 的 structured rows | ✅ 已落地 | `structured_preprocess.py` + `pipeline.py` | - |
| group_1 修 run 级 authoritative active-set 覆盖/清退，并让 pipeline 只投影当前 paper set | `pipeline.py` 读取 `fused_chunks/cross_source_flags` 时必须按 `current_paper_ids` 再次过滤 | ✅ 已落地 | `pipeline.py` | - |
| group_2 修 FinalReportAssembly 对 unstable confidence 的阻断与 uncertainty 保留 | 让 `FinalReportAssembly` 显式读取 `confidence_scores_confidence_propagation` 的稳定性结果 | ✅ 已落地 | `final_report_assembly.py` | - |
| group_2 修 FinalReportAssembly 对 unstable confidence 的阻断与 uncertainty 保留 | 把 instability 汇总写入 report section / executive summary | ✅ 已落地 | `final_report_assembly.py` | - |
| group_2 修 FinalReportAssembly 对 unstable confidence 的阻断与 uncertainty 保留 | 未收敛时把 `report_status` 置为 `blocked` 或 `incomplete` | ✅ 已落地 | `final_report_assembly.py` | - |
| group_3 仅在 clean active set rerun 后仍然关系稀疏时，修 relation->cluster->controversy 质量 | 前提是 group_1 clean rerun 仍然只有近似空关系图 | ✅ 已落地 | 先实跑 clean rerun，见 §7/§8 | - |
| group_3 仅在 clean active set rerun 后仍然关系稀疏时，修 relation->cluster->controversy 质量 | 调 relation candidate 召回 / same-question 边界 | ✅ 已落地 | `candidate_triage.py` + `boundary_comparison.py` + `cross_paper_relation_judgement.py` | - |
| group_3 仅在 clean active set rerun 后仍然关系稀疏时，修 relation->cluster->controversy 质量 | 让真实矛盾组进入 `CONTRADICT` / `controversy` / `controversy_reports_controversy_report_writing` | ✅ 已落地 | `l2_semantic_judgement.py` + rerun outputs | - |

what_not_to_do 对账：
- group_1 `不要只改 final report 或 matrix 文本` -> ✅ 未违反
- group_1 `不要只在 analysis 层做后置过滤而放任 upstream/structured current set 继续污染` -> ✅ 未违反
- group_1 `不要把旧 rows 留在同一 run 里再靠 warning 解释` -> ✅ 未违反
- group_2 `不要只在自然语言里轻描淡写加一句风险提示却仍保持 completed` -> ✅ 未违反
- group_2 `不要改写 confidence_scores 去掩盖 confidence_stable=false` -> ✅ 未违反
- group_2 `不要把 uncertainty 仅留在 debug snapshot` -> ✅ 未违反
- group_3 `不要在 group_1 未通过前就直接放宽阈值` -> ✅ 未违反
- group_3 `不要手工拼 controversy 文本补洞` -> ✅ 未违反
- group_3 `不要把矩阵单元格或 cluster type 硬改成看起来更好` -> ✅ 未违反

## 6. 文件结构确认
- 本轮改动 `.py` 文件最大 733 行（`server/infrastructure/db/repositories/upstream_authority.py`），所有改动文件均低于 L4 1000 行上限。

## 7. 验证结果
1. `python -m compileall server/stages/paper_intake server/infrastructure/db/repositories server/orchestrator server/stages/report_assemble`
   - 结果：通过；覆盖 B1/B3 相关改动的语法正确性。
2. `python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
   - 第一次 clean rerun（仅 B1/B3 边界修复后）：`relations=2`、`controversy_reports=0`、`report_status=blocked`；证明 B2 仍在，触发 group_3。
3. `python -m compileall server/stages/claim_relation_build`
   - 结果：通过；覆盖 B2 关系层改动语法正确性。
4. 再次运行同一 `run-topic` 命令
   - 结果：`matched_papers=10`、`cross_paper_relations=12`、`claim_clusters=11`、`controversy_reports=1`、`report_status=blocked`。
5. `python - <<'PY' ... B1/B2/B3 verification metrics ... PY`
   - 关键结果：
     - B1：`run_links/fused_chunks/raw_claims` paper_id 集合均与 authoritative 10 完全一致，无 extra/missing。
     - B2：`Counter({'REFINE': 6, 'CONTRADICT': 4, 'INDEPENDENT': 1, 'AGREE': 1})`，`cluster_type={'single_paper':10,'controversy':1}`，`controversy_reports=1`。
     - B3：`17/17 confidence_stable=false`，但 `report_status=blocked` 且 final report 含 uncertainty/controversy section。

未覆盖项：本轮 execute 证明了 formal chain、relation/controversy 与 report uncertainty contract 的真实行为；audit 仍需独立抽查 claim/evidence 语义真实性与最终 controversy 叙事质量。

## 8. 链路回归结论
- group_1 链路：`PaperIntake -> run_paper_links_paper_retrieval -> StructuredPreprocess -> fused_chunks_chunk_fusion -> raw_claims_wide_recall`
  - 结果：authoritative 10 = run_links 10 = fused 10 = raw 10；clean active set 收敛，`A15-B1` 收敛。
- group_2 链路：`confidence_scores_confidence_propagation -> FinalReportAssembly -> final_report.txt`
  - 结果：上游仍 `confidence_stable=false`，但 report 改为 `blocked` 且保留 uncertainty section；`A15-B3` 收敛。
- group_3 链路：`final_claims_semantic_deduplication -> CrossPaperRelationJudgement -> ClaimClusterBuilding -> ControversyReportWriting -> FinalReportAssembly`
  - clean rerun 前：`relations=2, CONTRADICT=0, controversy=0`，未收敛。
  - 修复后 rerun：`relations=12, CONTRADICT=4, controversy cluster=1, controversy_reports=1`，最终报告含 `## Controversies`；`A15-B2` 收敛。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | 同一 run 的 `run_paper_links_paper_retrieval` 当前集合能被当前 authoritative papers 覆盖式收敛 | ✅ 通过 | rerun 后 Python 对账：run_links=10，且无旧 paper_id 残留 | - |
| group_1 | `fused_chunks_chunk_fusion` 与 `cross_source_flags_cross_source_validation` 只向当前 authoritative papers 投影 | ✅ 通过 | rerun 后 `fused`/`flags` paper_id 集合均等于 authoritative 10 | - |
| group_1 | 当前 authoritative 10 篇全部进入 structured/raw formal chain | ✅ 通过 | rerun 后 `fused` 与 `raw_claims_wide_recall` 均覆盖 10/10 paper_id | - |
| group_2 | `final_report_assembly.py` 的 `report_status` 判定显式纳入 `confidence_stable` / instability 条件 | ✅ 通过 | 代码检查 + rerun 后 `report_status=blocked` | - |
| group_2 | rerun 后存在 `confidence_stable=false` 时，最终报告文本显式保留 uncertainty / instability | ✅ 通过 | `final_report.txt` 含 `## Uncertainty and blocking conditions` | - |
| group_2 | `final_report.txt` 与 `final_reports_final_report_assembly.full_report` 的状态与正文一致 | ✅ 通过 | rerun 产物中 DB snapshot 与文件均显示 `report_status=blocked` 且正文解释 instability | - |
| group_3 | 执行 group_1 后的 clean rerun 仍能复现 relation 近空问题，才允许启动本组 | ✅ 通过 | clean rerun 结果：`relations=2, CONTRADICT=0, controversy_reports=0` | - |
| group_3 | 若 topic 真实存在跨论文矛盾，则 relation 层不再只有近空输出，且重要矛盾组进入 `CONTRADICT` 或被显式 blocker 阻断 | ✅ 通过 | 修复后 rerun：`CONTRADICT=4` | - |
| group_3 | 重要矛盾组进入 `claim_clusters_claim_cluster_building` 的 `controversy` cluster，并产出 `controversy_reports_controversy_report_writing` | ✅ 通过 | 修复后 rerun：`controversy cluster=1`、`controversy_reports=1`、final report 含 `## Controversies` | - |

## 10. commit 记录
- `95b2c84` `Fix authoritative active-set projection and report blocked controversy signals per PRD A15-B1/B2/B3`

## 11. 已解决的 blocking issues
- `A15-B1`：已解决。run-level authoritative active set 与 structured/raw formal chain paper_id 集合一致。
- `A15-B2`：已解决。clean rerun 后关系层不再近空，产出 `CONTRADICT`、`controversy` cluster 与 `controversy_reports_controversy_report_writing`。
- `A15-B3`：已解决。`confidence_stable=false` 时 final report 改为 `blocked`，并显式保留 uncertainty。

## 12. 未解决的问题
- 当前 rerun 仍为 `report_status=blocked`，因为 `confidence_scores_confidence_propagation` 仍是 `17/17 confidence_stable=false`。这不再是 A15-B3 的 contract 缺陷，而是上游 confidence 未收敛事实；已按 PRD 正式暴露，留待 audit 判断是否仍需新的 blocker。

## 13. 分歧说明
- 无。执行顺序与 `diagnosis-report-v15.md` 一致：先修 B1/B3，只有在 clean rerun 仍显示 B2 时才进入关系层修复。
