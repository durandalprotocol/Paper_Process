# execute-report-v11

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v10.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v10.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v10.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：修复 `A4-B4`；优先补当前主题上游 authoritative input，明确把 `scripts/rebuild_relation_report_validation.py` 降格为 targeted validation，并给出真正可审计的 authoritative positive run。

## 2. PRD 约束确认
- L0 `human_input_doc/2026-04-01-architect-addition/index.md` §全局正式原则/§全局数据流：full acceptance 必须来自同一 run 的正式对象链，`runs/` 只做调试副本。
- L1 `shared-semantics.md` §当前正式集合语义/§禁止混淆：`final_claims` 是 authoritative final set，不能拿 targeted validation 或其他旁路对象偷换。
- L2 `object-lifecycle-table.md` §PaperIntake/§FinalClaimExtract/§ClaimRelationBuild/§ReportAssemble：`paper_contents_content_acquisition` 是上游正式内容状态对象；`final_claims_semantic_deduplication -> cross_paper_relations -> final_reports` 是正式链路。
- L3 `PSQL-Schema-Registry.md` §`paper_contents_content_acquisition`、§`run_paper_links_paper_retrieval`、§`final_reports_final_report_assembly`：audit 必须能看到 `source_basis / fetch_status / pdf_object_key` 与正式 report 对象的一致状态。
- L4 `static-file-tree.md` §总体约束 1/3、§5 runs 与 docs 层：脚本继续留在 `scripts/`；`runs/` 只保留 targeted validation summary/report 渲染，不承接 authoritative analysis tables。
- L5 `acceptance-standards.md` 总则、§0.5、§7.1、§7.2、§8.2、§8.4：warning 或 targeted validation 不能替代 full acceptance；full report 必须来自真实 current run active set。
- L6 `PaperIntake/index.md` §阶段职责/§放行条件：每篇论文必须明确区分 `full_text_ready`、`abstract_only_ready` 或失败态。
- L7 `PaperIntake/PaperIntake-content-acquisition.md` §核心任务/§幂等设计/§质量要求：`paper_contents_content_acquisition` 与 `run_paper_links_paper_retrieval` 必须真实回写 `source_basis/content_status`，且 fallback 必须可解释。
- L7 `PaperParse/PaperParse-mineru-structured-extraction.md` §核心任务 1、§失败处理与恢复：只有 `full_text_ready + 真实 PDF` 才能进入 parse；abstract-only 路径应明确是 `not_applicable`。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `scripts/rebuild_relation_report_validation.py` | 修改 | 将 synthetic rebuild 固定为 in-memory targeted validation：不再为 target run 落正式 analysis tables，只写 debug summary 并显式标注不可用于 full acceptance | L0 `index.md` §全局正式原则；L4 `static-file-tree.md` §5 runs 与 docs 层；L5 `acceptance-standards.md` 总则/§8.2 | 321 | ✅ 安全 |
| `server/orchestrator/pipeline.py` | 修改 | 为 `run-topic` 输出增加 `validation_scope=full_chain_authoritative_run` 与 `upstream_authoritative_input_summary`，让 audit 直接看到当前主题 authoritative input 的 `source_basis/content_status/parse_status` 分布 | L6 `PaperIntake/index.md` §放行条件；L7 `PaperIntake-content-acquisition.md` §核心任务 4-5/§质量要求；L0 `index.md` §全局数据流 | 382 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v11.md` | 新增 | 记录本轮 A4-B4 修复边界、真实验证、positive authoritative run 证据与 commit | AGENTS.md execute 输出要求 | 95 | ✅ 安全 |

## 4. PRD 对齐说明
- `scripts/rebuild_relation_report_validation.py`
  - 对齐 PRD：L0 `index.md` §数据库是唯一正式转递源/§全局数据流；L4 `static-file-tree.md` §5 runs 与 docs 层；L5 `acceptance-standards.md` 总则/§8.2。
  - 实现方式：脚本仍保留 `ClaimRelationBuild -> ReportAssemble` targeted regression 价值，但 source run 的 `final_claims/final_evidences/entity_*` 只在内存中复用；target run 只落 `runs/{run_id}/debug/targeted-relation-report-validation.json` 和渲染副本 `final_report.txt`，不再写 target run 的 authoritative analysis tables，因此不能再被误认成 full acceptance。
  - 这直接封住了 diagnosis-v10 `ROOT_CAUSE_2` 中的“clone 他 run formal objects 到 target run DB”边界偷换。

- `server/orchestrator/pipeline.py`
  - 对齐 PRD：L6 `PaperIntake/index.md` §放行条件；L7 `PaperIntake-content-acquisition.md` §核心任务 4-5/§质量要求；L7 `PaperParse-mineru-structured-extraction.md` §核心任务 1/§失败处理与恢复。
  - 实现方式：`run-topic` 现在显式返回 `validation_scope=full_chain_authoritative_run` 与 `full_chain_authoritative_input=true`，并把本 run 的 `source_basis/content_status/parse_status/provider/pdf_object_key_present` 聚合成 `upstream_authoritative_input_summary`。这样 audit 可以直接核对当前主题是否真的出现 `full_text_ready + pdf_object_key_present`，而不是只能从 debug 副本推断。
  - `PRD 未约束此项`：PRD 没规定 orchestrator CLI 输出必须如何命名 summary 字段。我选择把 authoritative input summary 暴露在 `run-topic` JSON 中，理由是它不新建旁路对象，只提升 audit 对正式状态的可见性。

## 5. 文件结构确认
- `scripts/rebuild_relation_report_validation.py`：321 行，位于 `scripts/`，符合 L4 对 targeted 脚本层约束。
- `server/orchestrator/pipeline.py`：382 行，位于 `server/orchestrator/`，只负责 run 级编排与结果摘要，未混入 provider/SQL 细节。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v11.md`：95 行。
- 结论：本轮改动文件均显著低于 1000 行预算，未新增 compat/shim/test 层。

## 6. 验证结果

### 6.1 编译验证
- 命令：`python -m compileall server/orchestrator/pipeline.py scripts/rebuild_relation_report_validation.py`
- 关键结果：两处改动编译通过。
- 覆盖 PRD：L4 文件结构与可执行性。
- 未覆盖：不证明 authoritative positive run，需结合 6.3/6.4。

### 6.2 targeted validation 降格验证
- 命令 1：`python scripts/rebuild_relation_report_validation.py --source-run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --target-run-id f1b7d7e0-6cb3-49d0-9ff5-d0cb5719e8d1`
- 关键输出：`validation_scope=targeted_relation_report_validation`、`full_acceptance_eligible=false`、`full_chain_authoritative_input=false`、`persists_authoritative_analysis_tables=false`、`validation_summary_path=.../runs/f1b7d7e0-.../debug/targeted-relation-report-validation.json`。
- 命令 2：DB probe
  - `select count(*) from phase1.final_claims_semantic_deduplication where run_id='f1b7d7e0-...'`
  - `select count(*) from phase2.cross_paper_relations_cross_paper_relation_judgement where run_id='f1b7d7e0-...'`
  - `select count(*) from phase3.final_reports_final_report_assembly where run_id='f1b7d7e0-...'`
- 关键结果：三个正式表计数均为 `0`；说明 targeted validation 不再把 synthetic source final objects 落成 target run authoritative DB 对象。
- 覆盖 PRD：L0/L4/L5 对“targeted validation 不能冒充 full acceptance”的边界要求。
- 未覆盖：不审查 source run 语义标签准确性；那仍属于 targeted validation 范围外。

### 6.3 当前主题 authoritative positive run
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键输出：
  - `validation_scope=full_chain_authoritative_run`
  - `upstream_authoritative_input_summary.source_basis_counts={"full_text": 2, "abstract_only": 8}`
  - `content_status_counts={"full_text_ready": 2, "abstract_only_ready": 8}`
  - `parse_status_counts={"reused": 2, "not_applicable": 8}`
  - `analysis_table_counts.final_claims_semantic_deduplication=25`
  - `analysis_table_counts.cross_paper_relations_cross_paper_relation_judgement=20`
  - `analysis_table_counts.controversy_reports_controversy_report_writing=1`
  - `analysis_table_counts.final_reports_final_report_assembly=1`
- 覆盖 PRD：L6/L7 `PaperIntake` 与 `PaperParse` 的 authoritative input 要求；L0/L2/L5 对 full-chain authoritative positive run 的要求。
- 未覆盖：audit 仍应抽查这些 final claims / relations / controversy 的语义准确性，不应只看数量。

### 6.4 authoritative DB 回链抽样
- 命令：Python DB probe 查询 `phase1/phase2/phase3` 正式表。
- 关键结果：run `9ea099cc-e6d2-47ef-9d71-df4a8727434f` 中
  - `final_claims=25`
  - `relations=20`
  - `controversies=1`
  - `final report=(32da0b4a-76d7-45c5-8874-93042421a6f9, degraded=false, degradation_reason=null)`
  - 抽查 ids：`final_claim_id`=`ef9b9e88-c95b-4edf-88b3-59b6e0d88721`,`8b5d76d4-2a38-4aee-9832-6e80b82658db`,`3cd8f256-7e56-47a3-8e7c-ef88b577e7af`；`relation_id`=`e5b9ab2a-bd20-4aeb-87a5-91d3e3fa8b06`,`c99598c4-bd14-41a9-8c41-57d44e12d0fe`,`5d3d26cf-6500-42f5-8971-b3f85ca39b19`；`controversy_id`=`484a53d0-8bca-4d2b-86c6-f2c3d97c10e3`。
- 覆盖 PRD：L2 formal object lifecycle、L5 §7/§8 的同一 active set 回链要求。
- 未覆盖：不替代 audit 对 report sentence 级无幻觉检查。

## 7. commit 记录
- `d7aed4c` — `Guard targeted validation against full acceptance misuse`

## 8. 已解决的 blocking issues
- `A4-B4`
  - 当前主题已给出真正的 full-chain authoritative positive run：`9ea099cc-e6d2-47ef-9d71-df4a8727434f`。
  - 该 run 的上游 authoritative input 不再默认全是 `abstract_only`：10 篇中有 2 篇 `full_text_ready + pdf_object_key_present + parse_status=reused`。
  - 同一 run 已形成 `final_claims=25 / relations=20 / controversies=1 / final_report(degraded=false)` 的非空正式对象链。
  - `scripts/rebuild_relation_report_validation.py` 已被显式降格为 targeted validation，fresh target run `f1b7d7e0-...` 不再持久化 authoritative analysis tables，因此不能再被当成 full acceptance 证据。

## 9. 未解决的问题
- 现有工作树中仍存在本轮未提交的历史生成物（如部分 `paper-assets/*/content.json`、`.cache/`、`.codex`、`execute-report-v10.md` 修改）。这些不是本轮 A4-B4 修复所必需的正式代码改动，因此未纳入本次 commit；audit 若需要可忽略这些与本轮无关的脏状态。

## 10. 分歧说明
- diagnosis-v10 要求优先修 `ROOT_CAUSE_1`（当前主题上游 authoritative input）并封住 `ROOT_CAUSE_2`（synthetic validation 冒充 acceptance）。本轮执行与诊断方向一致，没有偏离。
- 与 audit-v10 的直接对齐：不再把 `scripts/rebuild_relation_report_validation.py` 生成物当 `full_acceptance`，并单独补出当前主题 authoritative positive run，避免 targeted validation 与 full acceptance 混写。
