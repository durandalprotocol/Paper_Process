# execute-report-v1

## 1. 输入来源
- 用户需求：启动 `topic-level-controversy-overlay` 的第一轮最小实现；在不改 formal acceptance chain 的前提下，为 report interpretation 增加 derived topic-level overlay。
- diagnosis-report：无。
- audit blocking issues：无 carried-forward blocker。
- runtime：`.opencode/runtime/current-phase.json`

## 2. PRD 约束确认
- L0 `human_input_doc/2026-04-01-architect-addition/index.md` §全局正式原则/§全局数据流：正式链仍必须是 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，`runs/` 只能保存渲染副本和调试产物，overlay 不能变成平行正式中继。
- L1 `shared-semantics.md` §共享字段主名/§禁止混淆：formal `relation` 继续只用 `relation` 主名表达；本轮不引入新的 formal relation taxonomy，也不改 `claim_a_id / claim_b_id` 语义。
- L2 `object-lifecycle-table.md` §ClaimRelationBuild/§ReportAssemble：`cross_paper_relations_cross_paper_relation_judgement`、`claim_clusters_claim_cluster_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly` 仍是 formal outputs；topic overlay 只能作为 derived report interpretation，不重写这些 formal 对象语义。
- L3 `PSQL-Schema-Registry.md` §`cross_paper_relations_cross_paper_relation_judgement`/§`final_reports_final_report_assembly`：schema 未注册单独 topic overlay 表；因此本轮把 additive topic metadata 收纳到已注册的 `dimension_comparison` JSONB 和 `final_reports_final_report_assembly.full_report / matrix_ref` 中，不改 formal表结构。
- L4 `static-file-tree.md` §总体约束 1/2、§stage 层：新增代码仅放在 `server/stages/report_assemble/` 阶段目录下，按稳定职责拆成 `topic_group_building.py` 与 `topic_tension_writing.py`，不加 compat/shim/test 层。
- L5 `acceptance-standards.md` §4.1-4.4、§6.1-6.4、§7.1-7.5、§8.2：formal relation、cluster、controversy、final report 必须继续保持同一 authoritative set；overlay 不能改变 formal controversy meaning，也不能参与 pass/block。
- L6 `ClaimRelationBuild/index.md` §正式传递原则 与 L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模块定位/§数据流：relation layer 仍只输出 AGREE / CONTRADICT / REFINE / INDEPENDENT；topic overlay 只能是附加 trace。
- L6 `ReportAssemble/index.md` §正式传递原则/§交付条件 与 L7 `ReportAssemble-claim-cluster-building.md`、`ReportAssemble-controversy-report-writing.md`、`ReportAssemble-final-report-assembly.md`：report 侧可以基于 formal clusters、formal relations 和 final report assembly 做 derived rendering，但不能重写 cluster membership、controversy cluster type 或 final gate semantics。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | 在 formal `dimension_comparison` 内增加 additive `topic_*` overlay fields，不改 formal same-question judgment 和 relation taxonomy | L3 §`cross_paper_relations_cross_paper_relation_judgement`；L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §输出对象/§数据流 | 829 | ⚠️ 接近预算 |
| `server/stages/report_assemble/topic_group_building.py` | 新增 | 基于 formal clusters + topic overlay relation edges 生成 derived topic tension groups | L4 §总体约束 2/§stage 层；L7 `ReportAssemble-claim-cluster-building.md` §核心任务/§下游消费者 | 174 | ✅ 安全 |
| `server/stages/report_assemble/topic_tension_writing.py` | 新增 | 把 derived topic groups 渲染成 final report 的 additive section 与 refs | L4 §总体约束 2；L7 `ReportAssemble-final-report-assembly.md` §核心任务 5/6 | 81 | ✅ 安全 |
| `server/stages/report_assemble/service.py` | 修改 | 在 formal controversy build 之后、final report 之前接入 derived topic group build | L6 `ReportAssemble/index.md` §阶段职责/§正式传递原则 | 119 | ✅ 安全 |
| `server/stages/report_assemble/final_report_assembly.py` | 修改 | executive summary 增加 `topic tension groups: N`；final report 增加 `## Topic-level tensions` derived overlay section | L7 `ReportAssemble-final-report-assembly.md` §核心任务 1/4/5；L5 §7.1/§8.1 | 251 | ✅ 安全 |
| `docs/runs/2026-04-14-topic-level-controversy-overlay/execute-report-v1.md` | 新增 | 记录本轮 PRD 对齐、验证、commit 与风险 | AGENTS.md execute 输出要求 | 113 | ✅ 安全 |

## 4. PRD 对齐说明
- `cross_paper_relation_judgement.py`
  - 对齐要求：L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模块定位/§输出对象要求 formal 输出继续是 AGREE / CONTRADICT / REFINE / INDEPENDENT；L5 §4.1 要求 relation label 与真实 formal semantic relation 一致。
  - 实现方式：在 `apply_semantic_judgement()` 之后追加 `_apply_topic_overlay()`，只往 `dimension_comparison` 增加 `topic_same_topic / topic_signature / topic_reasons / topic_tension`，不触碰 `same_question`、`formal_boundary` 裁决逻辑和 `relation` 结果。
  - `PRD 未约束此项`：PRD 未注册单独 topic overlay JSON shape。我选择把 topic overlay 保存在已注册 `dimension_comparison` JSONB 内，因为 L3 已允许该字段承载附加结构化比较信息，且不会扩 schema。

- `topic_group_building.py`
  - 对齐要求：L7 `ReportAssemble-claim-cluster-building.md` §核心任务要求 cluster 仍由 formal relations 建立；用户约束要求“build derived topic groups from formal clusters + topic edges”。
  - 实现方式：以 formal cluster 为节点，保留 formal controversy cluster 原义不变；再仅使用 relation 中 `topic_tension=true` 的 additive edges 组装 connected components，输出派生 topic groups 供 report rendering 使用，不回写 formal cluster membership。
  - `PRD 未约束此项`：PRD 没有定义 topic group 的独立 formal object。我选择让它只在 service 内生成并立即交给 final report rendering，避免发明新的 formal 表。

- `topic_tension_writing.py` + `final_report_assembly.py`
  - 对齐要求：L7 `ReportAssemble-final-report-assembly.md` §模块定位说明 final report 不能创造新的 formal analysis fact，只能编排已有上游对象；用户约束要求 final report 渲染 `topic tension groups: N` 和 `## Topic-level tensions`。
  - 实现方式：在 executive summary 中公开 topic overlay group 数；在正文追加 `## Topic-level tensions`，并在每组内显式回链 `cluster ids / relation ids / final claim ids / paper ids`，同时写明“Derived overlay only; formal clusters remain unchanged.”。
  - 这满足 L5 §7.1/§8.1：新增文字都能回链到 formal cluster / relation / claim ids，没有把 overlay 当成新的 formal verdict。

- `service.py`
  - 对齐要求：L6 `ReportAssemble/index.md` §阶段职责/§正式传递原则。
  - 实现方式：topic overlay build 被放在 report stage 内部，位于 formal clusters/details/controversies 之后，final report 之前；formal returned outputs 仍是既有 registered outputs，没有新增平行正式链。

## 5. what_to_fix 覆盖对账
- 本轮无 diagnosis-report，故无 `execute_plan / what_to_fix / what_not_to_do` 对账项。

## 6. 文件结构确认
- 本轮只修改 `server/stages/claim_relation_build/`、`server/stages/report_assemble/` 与当前 run 文档目录，符合 L4 `static-file-tree.md` §stage 层/§runs 与 docs 层。
- 行数确认：
  - `server/stages/claim_relation_build/cross_paper_relation_judgement.py`：829（⚠️ 接近 800，未超 1000；本轮改动仍保持单一职责为 relation judgement）
  - `server/stages/report_assemble/service.py`：119
  - `server/stages/report_assemble/final_report_assembly.py`：251
  - `server/stages/report_assemble/topic_group_building.py`：174
  - `server/stages/report_assemble/topic_tension_writing.py`：81
- 结构结论：未新增 test/mock/shim/compat 层；新增模块均为稳定单职责拆分，符合 L4。

## 7. 验证结果

### 7.1 Python 编译验证
- 命令：`python -m compileall server/stages/claim_relation_build/cross_paper_relation_judgement.py server/stages/report_assemble/service.py server/stages/report_assemble/final_report_assembly.py server/stages/report_assemble/topic_group_building.py server/stages/report_assemble/topic_tension_writing.py`
- 关键结果：五个 touched modules 全部编译通过。
- 覆盖 PRD：L4 文件结构与真实可执行性；确认新增 stage-local modules 无语法错误。
- 未覆盖：不证明 final report 渲染行为，仍需真实 relation/report rebuild。

### 7.2 真实 relation/report rebuild（closest real validation entrypoint）
- 命令：`python scripts/rebuild_relation_report_validation.py --source-run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --target-run-id 3f6f3643-53b0-4b2f-befe-6a6fd0b7fbb1`
- 关键输出：`paper_count=10`、`final_claims=24`、`relations=10`、`clusters=17`、`matrix_rows=170`、`controversies=0`；final report path=`runs/3f6f3643-53b0-4b2f-befe-6a6fd0b7fbb1/reports/final_report.txt`。
- 覆盖 PRD：L0/L2/L6/L7 formal chain 仍是 `final_claims -> relations -> clusters -> controversy_reports -> final_reports`；overlay 未改变 formal controversy count 和 formal cluster rebuild 结果。
- 未覆盖：该脚本是 targeted validation，不是 full acceptance authoritative rerun；不能替代 audit 的全链路验收。

### 7.3 report rendering spot-check
- 命令：`grep` / `read` 检查 `runs/3f6f3643-53b0-4b2f-befe-6a6fd0b7fbb1/reports/final_report.txt`
- 关键结果：
  - line 8：`- topic tension groups: 1`
  - line 325：`## Topic-level tensions`
  - line 326：`### Topic tension group 1`
  - line 329：cluster ids `57eaaa96-fbef-44ff-a8e3-e988eb327c9a, fcbc8f0c-004f-46db-8c50-eb605174fe77`
  - line 330：relation ids `159681fc-138f-4703-bfb1-35f37126516d, 6562e474-3f41-4248-9927-d15f45cb8689`
  - line 331：final claim ids trace 非空；line 332：paper ids trace 非空。
- 覆盖 PRD：L5 §7.1/§8.1；新增 overlay section 的每个陈述都可回链到 formal claim / cluster / relation / paper ids。
- 结论：overlay rendered **non-empty**。
- 未覆盖：不对 topic grouping 的“最优解释性”做最终裁决，audit 仍需独立审查 grouping 质量。

### 7.4 formal semantics unchanged spot-check
- 命令：内联 Python 调用 `ClaimRelationBuildService` + `build_claim_clusters()` + `build_topic_tension_groups()` 统计 overlay 与 formal objects。
- 关键结果：`relations=10`、`topic_tension_relations=1`、`cluster_count=17`、`controversy_clusters=0`、`topic_groups=1`。
- 覆盖 PRD：说明 topic overlay 只增量增加 derived groups；formal `controversy_clusters` 仍为 `0`，没有被 overlay 重写。
- 未覆盖：不证明 relation label 本体准确性，audit 仍需按 L5 §4.1 逐对抽查。

## 8. commit 记录
- `6f1f179` — `Add derived topic-level tension overlay`

## 9. 已解决的 blocking issues
- 无上轮 carried-forward blocker。
- 本轮新增目标已落地：
  - relation 层已有 additive `topic_*` overlay fields；
  - report 层已能从 formal clusters + topic edges 生成 derived topic groups；
  - final report 已渲染 `topic tension groups: N` 与 `## Topic-level tensions`；
  - overlay rendered non-empty，且从 report 行文可回链到 formal cluster/relation/claim ids。

## 10. 未解决的问题
- `cross_paper_relation_judgement.py` 当前 829 行，接近 L4 建议拆分阈值；本轮仍未超过 1000，且 topic overlay 只增加一小段稳定逻辑，但后续若 relation 规则继续膨胀，应优先把 overlay/boundary helpers 进一步拆出。
- `topic_signature` 在缺少 formal shared outcome 名称时会退到 `entity:{registry_id}` 锚点，保证 traceability 优先；PRD 未要求 topic overlay 的自然语言命名，因此当前实现更偏结构化可回链，而非最终可读性最优。

## 11. 分歧说明
- 无 diagnosis-report，因此不存在与 diagnosis 修复方向的分歧。
- `PRD 未约束此项`：是否为 topic overlay 新增独立 formal对象/表。我的选择是**不新增 formal对象**，只在既有 relation JSONB 与 final report 渲染层承载 derived overlay，因为用户与 L2/L3/L6 约束都要求保留 formal acceptance chain、不改 formal controversy meaning、overlay 仅 additive/derived。
