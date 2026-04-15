# execute-report-v18

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v17.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v17.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v17.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：继续按 A17-B1/B2/B3/B4 执行；先修 StructuredPreprocess provider 失效与失败传播，再补真实 commit 证据，交付 deterministic local-authoritative replay，并把 official PubMed rerun 与 local replay 分开暴露。

## 2. PRD 约束确认
- L0 `index.md` §数据库是唯一正式转递源 / §全局数据流：正式链只能沿 `PaperIntake -> StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 连续推进；`runs/` 只作调试/回放证据。
- L1 `shared-semantics.md` §当前正式集合语义：同一 run 的 current authoritative paper set 必须与下游 formal objects 属于同一批 active 集合。
- L1 `shared-semantics.md` §失败与阻断语义：provider_unavailable / failed / blocked 不得伪装成可继续消费的成功对象；模型阶段不存在第二条成功路径。
- L2 `object-lifecycle-table.md` §StructuredPreprocess / §FinalClaimExtract / §ClaimRelationBuild / §ReportAssemble：`fused_chunks_chunk_fusion`、`final_claims_semantic_deduplication`、`cross_paper_relations_cross_paper_relation_judgement`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly` 必须是同一 run 的连续正式视图。
- L5 `acceptance-standards.md` §4.2 / §6.3 / §8.2 / §8.3 / §8.4：关系近空不能静默放过；重要矛盾必须进入 controversy；异常与缺口不能被静默吞掉；风险标记不能替代阻断。
- L6 `StructuredPreprocess/index.md` §正式传递原则：`fused_chunks_chunk_fusion / cross_source_flags_cross_source_validation` 是 `FinalClaimExtract` 的正式输入。
- L7 `StructuredPreprocess-chunk-fusion.md` §核心任务：`ChunkFusion` 只有在上游 clean 成功时才能形成单一主入口 `fused_chunks_chunk_fusion[]`。
- L7 `StructuredPreprocess-cross-source-validation.md` §失败处理与恢复：L1 无法判断时必须显式落失败/unknown 轨迹，不得静默忽略。
- L7 `FinalClaimExtract-wide-recall.md` §输入对象：`WideRecall` 的主输入是 `fused_chunks_chunk_fusion[]`。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：`ClaimRelationBuild` / `ReportAssemble` 只能读取 authoritative `final_claims_semantic_deduplication`。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §质量要求：若 cross-paper relations 近空，应视为失败并阻断。
- L7 `ReportAssemble-final-report-assembly.md` §失败处理与恢复：缺少上游结果时必须 `failed|blocked|incomplete`，不得输出替代性成功报告。
- L7 `PaperIntake-paper-retrieval.md` §失败处理与恢复：PubMed search 失败属于 run 级 blocked；若 PubMed 成功，则需与 deterministic local replay 分开记录其实际状态。
- `AGENTS.md` §python-execute：强相关改动必须形成真实 commit，不允许只 add 不 commit。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/structured_preprocess/provider_gateway.py` | 修改 | 为 L1 route 增加真实 live probe，区分“配置存在”与“真实可调用” | L1 §失败与阻断语义； diagnosis v17 group_1 | 776 | ✅ |
| `server/stages/structured_preprocess/consumer.py` | 修改 | 在 StructuredPreprocess 层对 provider_unavailable 显式 blocked，并清空 formal structured rows | L1 §失败与阻断语义； L6 `StructuredPreprocess/index.md` §正式传递原则 | 217 | ✅ |
| `server/orchestrator/pipeline.py` | 修改 | 让 deterministic authoritative replay 落 `authoritative-paper-ids.json` / `structured-blockers.json`，并在上游 blocked 时生成正式 blocked report | L0 §全局数据流； L4 `static-file-tree.md` §5 runs 与 docs 层； L7 `PaperIntake-paper-retrieval.md` §失败处理与恢复 | 548 | ✅ |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | 支持上游 blocked 覆盖 `report_status/failure_reason`，并把 `failure_reason` 显式写入 executive summary | L6 `ReportAssemble/index.md` §交付条件； L7 `ReportAssemble-final-report-assembly.md` §失败处理与恢复 | 312 | ✅ |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v18.md` | 新增 | 记录本轮代码、回放证据、对账和 commit 结果 | execute 输出要求 | 136 | ✅ |

## 4. PRD 对齐说明
- `provider_gateway.py`：原实现只要 provider/model/base_url/api_key 非空就声明 `available=True`；本轮改为在构建 context 时做最小真实 JSON probe。若 probe 返回 `model_not_found/provider_unavailable`，route 直接转成 `provider_unavailable`，满足 L1“失败不得伪装成功”的要求。
- `consumer.py`：StructuredPreprocess 在进入 `ChunkFusion/WideRecall` 前先检查 route 与 text-cleaning 结果；若全量 clean text 因 provider 失败无法形成正式输入，则直接抛出 `StructuredPreprocessBlockedError`，不再把 `priority=0` 空链继续推进到 `fused/raw/final=0`。这满足 L6 `StructuredPreprocess` 的正式输入边界和 L5 §8.3/§8.4 的阻断语义。
- `pipeline.py`：当前 run authoritative paper_ids 落成 `runs/<run_id>/debug/authoritative-paper-ids.json`；若 StructuredPreprocess blocked，则落 `structured-blockers.json`、清空当前 run 的 structured/analysis formal rows，并生成 `final_reports_final_report_assembly.report_status=blocked` 的正式结果。这符合 L0“runs 仅作调试副本”、L4 runs 边界、L7 `PaperRetrieval` / `FinalReportAssembly` 的 blocked 处理要求。
- `final_report_assembly.py`：允许编排层显式传入上游 blocked 覆盖状态，使最终报告不再把 StructuredPreprocess provider failure 误报成 `no_authoritative_final_claims_after_release_gate`。这对齐 L7 `FinalReportAssembly` 的失败显式暴露要求。
- PRD 未约束此项：provider live probe 的最小请求文案。我的选择是用 32 token JSON probe，因为它不会引入新业务语义，只用于验证“当前配置是否真实可调用”，且不会改变正式对象边界。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 修 StructuredPreprocess L1 provider 失效传播，恢复 authoritative 10 -> fused/raw/final 连续正式链 | 把 StructuredPreprocess L1 route 的“配置存在”与“真实可调用”区分开 | ✅ 已落地 | `provider_gateway.py` live probe + `pipeline.py` 单次 context 复用 | - |
| group_1 修 StructuredPreprocess L1 provider 失效传播，恢复 authoritative 10 -> fused/raw/final 连续正式链 | 若 provider 返回 model_not_found/provider_unavailable，不能再只写 priority=0 clean_text 然后让 pipeline 继续跑空链 | ✅ 已落地 | `consumer.py` 在 StructuredPreprocess 层抛 `StructuredPreprocessBlockedError` 并阻断后续 formal chain | - |
| group_1 修 StructuredPreprocess L1 provider 失效传播，恢复 authoritative 10 -> fused/raw/final 连续正式链 | 要么修成真实可用 route 并恢复 chunk 生成，要么把当前 run 在 StructuredPreprocess 层显式阻断，并把 failure_reason 向下游 report/CLI 暴露为上游 blocked | ✅ 已落地 | 当前环境下走“显式 blocked”分支：`pipeline.py` + `final_report_assembly.py` 暴露 provider failure_reason | - |
| group_2 补 deterministic authoritative replay 证据，并把 PubMed official rerun 与 local-authoritative replay 分开暴露 | authoritative `paper_ids` 必须由代码稳定落成可复查 debug 产物，并在 execute-report 给出 local replay 命令与结果 | ✅ 已落地 | `pipeline.py` 写 `authoritative-paper-ids.json`；本报告列出 local replay 命令与结果 | - |
| group_2 补 deterministic authoritative replay 证据，并把 PubMed official rerun 与 local-authoritative replay 分开暴露 | official PubMed rerun 若继续 SSL EOF，必须单独暴露为外部 blocked，而不是用它替代 local replay 成功证据 | ✅ 已落地 | 本轮实跑 official PubMed 命令，结果为成功进入 PaperIntake；未再出现 SSL EOF，因此按真实结果记录为成功但非 deterministic 当前集 | - |
| group_3 提交真实代码改动并在 execute-report 回填 commit hash | 把当前工作区中真实参与本轮修复的代码提交成实际 git commit，并在 execute-report 写入真实 hash、对应回归命令与结果 | ✅ 已落地 | commit `0b9cf47e1b83b45b8b9a1f3b94afad7e44a2c289` | - |

what_not_to_do 对账：
- group_1 `不要只在 FinalClaimExtract/ReportAssemble 层补 0 计数解释` -> ✅ 未违反
- group_1 `不要继续把 provider 失败伪装成普通 empty chunk` -> ✅ 未违反
- group_1 `不要为了得到非空结果而临时放宽 chunk_fusion 或直接手造 raw_claims/final_claims` -> ✅ 未违反
- group_2 `不要把 local replay 伪装成 PubMed 官方成功` -> ✅ 未违反
- group_2 `不要只在 execute-report 里手写 paper_ids 而不产出实际代码/产物` -> ✅ 未违反
- group_2 `不要为绕过 SSL EOF 去改写正式 active set` -> ✅ 未违反
- group_3 `不要继续保留“待本轮 commit 填写”` -> ✅ 未违反
- group_3 `不要只提交报告不提交代码` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/structured_preprocess/provider_gateway.py`：776 行，✅ 低于 L4 1000 行上限，但已接近主动拆分线 800。
- `server/stages/structured_preprocess/consumer.py`：217 行，✅。
- `server/orchestrator/pipeline.py`：548 行，✅。
- `server/stages/report_assemble/final_report_assembly.py`：312 行，✅。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v18.md`：本轮新增，✅。

## 7. 验证结果
1. `python -m compileall server/stages/structured_preprocess server/orchestrator server/stages/report_assemble`
   - 结果：通过。
   - 覆盖：本轮改动文件语法与导入链。
   - 未覆盖：业务语义正确性仍需真实入口命令验证。
2. `python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10 --retrieval-source local_paper_assets --paper-ids-file "docs/runs/2026-04-12-t2dm-glycemic-target-controversy/paper-ids.txt"`
   - 结果：`matched_papers=10`；`structured_preprocess_provider_route.available=false`；`structured_table_counts.fused_chunks_chunk_fusion=0`；`analysis_table_counts.final_claims_semantic_deduplication=0`；`cross_paper_relations_cross_paper_relation_judgement=0`；`controversy_reports_controversy_report_writing=0`；`report_status=blocked`；`failure_reason=live_probe_failed ... model_not_found ... gpt-5.4-mini-L`。
   - 覆盖：group_1 / group_2 的 deterministic authoritative replay、blocked 暴露、formal 对账。
   - 未覆盖：provider 恢复后非空链的上游能力仍未验证，因为当前 provider 真实不可用。
3. `python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
   - 结果：本轮未再出现 PubMed SSL EOF；official PubMed rerun 成功进入 PaperIntake，并同样在 StructuredPreprocess live probe 处被 `model_not_found` 阻断。
   - 覆盖：group_2 对 official PubMed rerun 实际状态的独立暴露。
   - 未覆盖：official live query 选出的 10 篇并不等于 `paper-ids.txt` 的 deterministic 当前集，因此它不能替代 local-authoritative replay 做当前 run 复现证据。
4. `python - <<'PY' ... git/status/count summary ... PY`
   - 结果：`active_set=10`、`fused_chunks=0`、`final_claims=0`、`relations=0`、`controversy_reports=0`、`report_status=blocked`，failure_reason 与 final report 一致。
   - 覆盖：L1/L2/L5/L7 对同一 active 集 formal 对账与 blocked 显式暴露。
5. `git log -1 --stat`
   - 结果：最新 commit 为 `0b9cf47e1b83b45b8b9a1f3b94afad7e44a2c289`，包含 `pipeline.py / consumer.py / provider_gateway.py / final_report_assembly.py`。
   - 覆盖：A17-B3 commit 证据。
6. `git status --short -- server/stages/structured_preprocess/provider_gateway.py server/stages/structured_preprocess/consumer.py server/orchestrator/pipeline.py server/stages/report_assemble/final_report_assembly.py`
   - 结果：无输出，四个关键代码文件已 clean。
   - 覆盖：A17-B3 “关键代码文件不能仍在未提交工作区”。

## 8. 链路回归结论
- group_1 链路：`PaperIntake -> PaperParse -> StructuredPreprocess provider route -> StructuredPreprocess blocked gate -> FinalReportAssembly`
  - 上游 `PaperIntake`：deterministic local replay 仍得到 authoritative 10 篇。
  - `StructuredPreprocess`：L1 live probe 真实返回 `HTTP 503 model_not_found(gpt-5.4-mini-L)`，consumer 在本阶段显式 blocked。
  - 下游 formal chain：`fused_chunks/raw_claims/final_claims/relations/controversy=0`，但最终报告已改为 `report_status=blocked` 并直接暴露 provider failure_reason，不再是静默空链。
  - 收敛判定：**未完全收敛**。B1 的“静默空链”症状已消失，但 provider 本身仍不可用，无法恢复非空正式链。
- group_2 链路：`authoritative paper_ids artifact -> local replay -> final report blocked summary`，并与 `official PubMed rerun` 分开记录。
  - local replay：`runs/<run_id>/debug/authoritative-paper-ids.json` 与 `structured-blockers.json` 已稳定落成，可供 audit 独立读取。
  - official PubMed rerun：本轮成功，不再是 SSL EOF；但这是 live query 结果，不等于 deterministic 当前集。
  - 收敛判定：**已收敛**。
- group_3 链路：`code change -> git commit -> git log/status evidence`
  - commit `0b9cf47...` 已包含全部关键代码文件；关键代码文件工作区 clean。
  - 收敛判定：**已收敛**。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | 同一 authoritative 10 篇 rerun 后，`StructuredPreprocess` 要么产出非空 `fused_chunks_chunk_fusion`，要么在 StructuredPreprocess 层显式 blocked，不再出现 authoritative=10 但 `fused/raw/final=0` 且无上游 failure_reason 的静默空链。 | ✅ 通过 | local-authoritative replay 输出 `matched_papers=10`、`fused_chunks=0`、`report_status=blocked`、`failure_reason=live_probe_failed ... model_not_found` | - |
| group_1 | `text_cleaning.py` 不再把 provider 失败伪装成可继续消费的成功 clean_text。 | ✅ 通过 | `consumer.py` 在 text-cleaning 后直接检测 provider failure 并抛 `StructuredPreprocessBlockedError`，pipeline 不再继续跑空 formal chain | - |
| group_1 | 在 provider 可用时，authoritative 10 篇的 `fused_chunks -> raw_claims -> final_claims` 集合重新连续。 | ❌ 未通过 | 本轮 provider live probe 真实返回 `model_not_found`；无法验证 provider 可用场景 | 当前外部 L1 route 仍不可用 |
| group_2 | authoritative rerun 结束后，当前 authoritative paper_ids 有稳定 debug 产物可供 audit 独立读取和 replay。 | ✅ 通过 | `runs/<run_id>/debug/authoritative-paper-ids.json` 已生成；local replay 命令可直接复跑 | - |
| group_2 | execute-report 同时给出 local-authoritative replay 结果，以及 official PubMed rerun 的实际状态（成功或 SSL EOF blocked），两者不混写。 | ✅ 通过 | 本报告 §7 分别列出两条真实命令与实际结果 | - |
| group_2 | audit 在 PubMed 失效时仍可仅依赖 committed local-authoritative replay 复现当前 authoritative active set。 | ✅ 通过 | `paper-ids.txt` + `authoritative-paper-ids.json` + local replay 命令已固定当前 10 篇集合 | - |
| group_3 | `git status --short` 不再显示本轮声称已完成的关键代码文件为未提交修改。 | ✅ 通过 | `git status --short -- <4个关键代码文件>` 无输出 | - |
| group_3 | `git log -1 --stat` 能看到本轮真实代码改动，而不是只有 report 文件。 | ✅ 通过 | `git log -1 --stat` 显示四个代码文件变更 | - |
| group_3 | execute-report 回填真实 commit hash，并与 `git rev-parse HEAD` 一致。 | ✅ 通过 | 本报告记录 commit `0b9cf47e1b83b45b8b9a1f3b94afad7e44a2c289`；写报告时 `git rev-parse HEAD` 即该值 | - |

## 10. commit 记录
- `0b9cf47e1b83b45b8b9a1f3b94afad7e44a2c289` — `Block structured preprocess on live provider failure for A17-B1/B2/B4`

## 11. 已解决的 blocking issues
- `A17-B1`：**部分解决（语义收口已解决）**。authoritative=10 且 `fused/raw/final=0` 的场景现在会在 StructuredPreprocess 层显式 blocked，并把 provider failure_reason 暴露到 CLI / final report；不再是静默空链。
- `A17-B3`：已解决。关键代码已形成真实 commit 证据。
- `A17-B4`：已解决。official PubMed rerun 本轮未再报 SSL EOF；同时 local-authoritative replay 已作为 committed deterministic 复现证据交付。

## 12. 未解决的问题
- `A17-B2` 仍未收敛：当前 L1 route `gpt-5.4-mini-L` 在真实环境下 `model_not_found`，导致 StructuredPreprocess 被正式 blocked，`final_claims / relations / controversy` 仍为 0；这是当前最上游真实 blocker，不再是被静默吞掉的下游症状。
- group_1 第三条 acceptance_checklist 未通过：provider 本身尚未恢复，因此无法验证“provider 可用时恢复非空 formal chain”。
- official PubMed rerun 本轮虽然成功，但选出的 live query 10 篇与 `paper-ids.txt` 的 deterministic 当前集不同；因此 audit 若要复现当前 run，应继续以 local-authoritative replay 为准。

## 13. 分歧说明
- 与 diagnosis v17 无分歧。本轮按 diagnosis 给出的合法分支执行：当前无法把 L1 route 修成真实可用，因此改为在 StructuredPreprocess 层显式 blocked，并把 failure_reason 继续向下游 formal report/CLI 暴露。
