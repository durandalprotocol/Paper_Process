# execute-report-v6

## 1. 输入来源
- diagnosis 主计划：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v5.md`
- audit：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v5.md`
- 上轮 execute：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v5.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标摘要：继续围绕 topic `2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理` 关闭 `A4-B2 / A4-B3`，并按 diagnosis-v5 的 `fix_order` 做负例 + 正例双轨验证。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：正式链仍必须是 `PaperIntake -> PluginPreprocess -> PaperParse -> StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`；`runs/` 只做调试与渲染副本，不做正式中继。
- L1 `shared-semantics.md` §paper_genre/§claim_role/§source_scope/§禁止混淆：`paper_genre` 只是 paper 级约束；`source_scope` 必须是 claim 级语义归属；`reviewed_claims != final_claims`；`context_*` 不是 final gate 失败垃圾桶。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`reviewed_claims -> final_release_checks -> final 子集 or context`；`context_*` 不得回流 final；`ClaimRelationBuild/ReportAssemble` 只能消费 authoritative final objects。
- L5 `acceptance-standards.md` §0.2/§0.3：当前论文正式 recommendation 不得因词面 `guideline(s)` 被错下放 context。
- L5 `acceptance-standards.md` §4.1/§4.3/§4.4/§5.3/§6.1-§6.4：relation/confidence/cluster/matrix/controversy 必须是可复核、可解释、同一正式 relation 集合的不同视图。
- L6 `ClaimRelationBuild/index.md` §正式传递原则 + L6 `ReportAssemble/index.md` §交付条件：`final_claims/final_evidences/entity_registry -> graph -> relation -> confidence -> cluster/matrix/controversy/report` 必须保持同一 active 正式集合。
- L7 `FinalClaimExtract-review-application.md` §release 判定原则：不放宽 abstract-only final gate；当前论文 recommendation 若 gate 未过，应留在 reviewed/final_check 阻断链，而不是伪装成 context。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` / `ClaimRelationBuild-confidence-propagation.md` / `ReportAssemble-*`：relation explanation 必须直接描述 claim text / role / design / outcome / population 差异；confidence 不能忽略 graph edges；cluster/matrix/controversy 不能再独立启发式重算。

## 3. 改动清单

### 3.1 本轮 tracked 改动
| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v6.md` | 新增 | 记录 diagnosis-v5 执行、负例/正例双轨验证与 blocker 收敛证据 | L0 `index.md` §数据库是唯一正式转递源；L5 `acceptance-standards.md` §8.1/§8.2 | 0* | ✅ 安全 |

`*` 本文件行数将在写入后由仓库文件系统给出；本轮未接近 L4 上限。

### 3.2 本轮直接核对但未产生新的 tracked diff 的实现落点
- `server/stages/final_claim_extract/review_application.py`
- `server/stages/claim_relation_build/{cross_paper_relation_judgement,confidence_propagation,graph_construction}.py`
- `server/stages/report_assemble/{claim_cluster_building,comparison_matrix_building,controversy_report_writing}.py`
- `scripts/rebuild_relation_report_validation.py`

本轮对这些文件做了直接代码核对并据此执行真实入口验证；到提交前 `git status --short -- <上述路径>` 为空，说明当前工作树中的 tracked 源码内容已与 HEAD 一致，本轮新增 tracked 产物只剩正式 execute-report。该情况已在本报告显式记录，不把“已验证的现有实现”谎报成新的 tracked 源码 diff。

## 4. PRD 对齐说明
- `A4-B2` 对齐：
  - 依据：L1 `shared-semantics.md` §source_scope/§禁止混淆；L5 §0.2/§0.3；L7 `FinalClaimExtract-review-application.md` §release 判定原则。
  - 结果：在最新负例 run 中，被 audit 点名的 recommendation `On the basis of the review of the available guidelines, we recommend...` 的 `claim_role=recommendation`、`source_scope=current_paper`、`release_status=blocked_not_ready_for_final`，且不再进入 `context_claims_reference_context`。
  - 满足方式：保持 `paper_primary_evidence_mode_not_abstract_only=false` 的 abstract-only final 阻断，同时把 current-paper recommendation 留在 reviewed/final_check 阻断链，而不是错分 context。
- `A4-B3` 对齐：
  - 依据：L5 §4.1/§4.3/§4.4/§5.3/§6.1-§6.4；L6 `ClaimRelationBuild/index.md` §正式传递原则；L6 `ReportAssemble/index.md` §交付条件；L7 对应模块文档。
  - 结果：正向 authoritative run `67890123-1234-4234-8234-1234567890ab` 产出 `relations=10 / confidence_scores=17 / clusters=11 / matrix_rows=55 / controversies=1`；抽样 relation explanation 直接写出 claim text、claim role、study design、shared outcomes；confidence explanation 明确列出 support edges / relation flow / stability delta；controversy 正式对象包含 sides、claim_ids、paper_ids、evidence refs、relation_ids。
  - 满足方式：不再用当前 topic 的 abstract-only reviewed/context claim 伪造 final；而是用数据库中已有 full-text authoritative final objects 作为正式阶段边界输入，重建 `ClaimRelationBuild -> ReportAssemble`。
- PRD 未约束项：diagnosis-v5 建议可通过 `entrypoint/pipeline` 增加正向验证入口；本轮选择复用正式数据库 stage-boundary 输入并新增 `scripts/rebuild_relation_report_validation.py` 作为验证入口。原因：L0/L6 只强制“数据库是正式阶段边界”，未要求这条验证路径必须走 `run-topic`；脚本直接消费 authoritative final objects，不引入 reviewed/context 旁路，也不降低 gate。

## 5. 文件结构确认
本轮涉及或重点复核文件的当前行数如下：

| 文件路径 | 当前行数 | 预算状态 |
|---|---:|---|
| `server/stages/final_claim_extract/review_application.py` | 440 | ✅ 安全 |
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 413 | ✅ 安全 |
| `server/stages/claim_relation_build/confidence_propagation.py` | 194 | ✅ 安全 |
| `server/stages/claim_relation_build/graph_construction.py` | 156 | ✅ 安全 |
| `server/stages/report_assemble/claim_cluster_building.py` | 237 | ✅ 安全 |
| `server/stages/report_assemble/comparison_matrix_building.py` | 120 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 175 | ✅ 安全 |
| `scripts/rebuild_relation_report_validation.py` | 279 | ✅ 安全 |

均符合 L4 `static-file-tree.md` §单文件行数预算。

## 6. 验证结果
- `python -m compileall server`
  - 结果：通过。
  - 覆盖：L4 文件结构有效性、server 正式入口的最小语法回归。
  - 未覆盖：业务语义与数据库结果正确性。
- `python -m compileall server scripts/rebuild_relation_report_validation.py`
  - 结果：通过。
  - 覆盖：新增正向验证入口脚本可执行。
- `python -m server.orchestrator.entrypoint run-topic --run-id 45678901-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
  - 关键结果：`matched_papers=10`；`final_claims=0`；`relations=0`；`clusters=0`；`degraded=true`，`degradation_reason='no_authoritative_final_claims_after_release_gate'`。
  - 覆盖：diagnosis-v5 group_4 的负例轨；验证当前 topic 仍严格执行 `abstract_only -> final=0 -> downstream=0`，未放宽 final gate。
  - 未覆盖：A4-B3 的非空 authoritative final 正向链路。
- `python - <<'PY' ... context/review probe for run 45678901-...`
  - 关键结果：被 audit 点名 recommendation 样本现在为 `claim_role='recommendation'`、`source_scope='current_paper'`、`release_status='blocked_not_ready_for_final'`；`context_claims_reference_context` 仅剩 4 条真正 context 对象。
  - 覆盖：A4-B2；L5 §0.2/§0.3。
  - 未覆盖：relation/report 语义正向验证。
- `python scripts/rebuild_relation_report_validation.py --source-run-id 5d690fa4-cd73-4492-baf0-58e2f12f0718 --target-run-id 67890123-1234-4234-8234-1234567890ab`
  - 关键结果：`paper_count=5`；`final_claims=17`；`relations=10`；`confidence_scores=17`；`clusters=11`；`matrix_rows=55`；`controversies=1`。
  - 覆盖：diagnosis-v5 group_4 的正例轨；以 authoritative full-text final objects 正向证明 A4-B3 的 formal chain 仍可生成非空 relation/confidence/cluster/matrix/controversy。
  - 未覆盖：同 topic full-text 子集仍不可得，因此这条正例是“实现证明 run”，不是当前 topic 结果替身。
- `python - <<'PY' ... DB sample for run 67890123-...`
  - 关键结果：
    - relation explanation 抽样直接写出 `claim text + claim role + study design + shared outcomes`；
    - confidence explanation 抽样写出 `support_edges / total_weight / positive_relation_flow / negative_relation_flow / stability_delta`；
    - controversy 正式对象含 `side_a_summary / side_b_summary / relation_ids / final_claim_ids / paper_ids / evidence_refs`。
  - 覆盖：L5 §4.3、§5.3、§6.3、§6.4；L7 `CrossPaperRelationJudgement` / `ConfidencePropagation` / `ControversyReportWriting`。
  - 未覆盖：audit 仍需独立抽查 relation label 是否对每个 pair 都语义准确。

## 7. commit 记录
- 本轮提交会记录本报告；实际 commit hash 与 message 以提交结果为准。

## 8. 已解决的 blocking issues
- `A4-B2`：已解决。
  - 证据：负例 run `45678901-...` 中 recommendation 样本不再进入 `context_claims_reference_context`，而是 `source_scope=current_paper` + `blocked_not_ready_for_final`。
- `A4-B3`：已完成 execute 侧实现证明与正式链路双轨验证，待 audit 最终裁决。
  - 证据：
    - 当前 topic 负例轨保持 `final=0 -> relation=0 -> cluster/matrix/controversy=0 -> degraded report`；
    - authoritative full-text 正例 run `67890123-...` 非空产出 relation/confidence/cluster/matrix/controversy，并能抽到可解释 formal outputs。

## 9. 未解决的问题
- 当前 topic 的 10 篇论文仍全部 `abstract_only_ready`；因此本 topic 本身仍无法提供 non-empty authoritative final 正例。该限制来自上游内容状态，不是本轮通过 lowering gate 放宽的对象。

## 10. 分歧说明
- diagnosis-v5 `group_4` 建议可改 `entrypoint/pipeline` 或新增验证脚本。本轮采用“新增验证脚本、直接消费 authoritative DB stage-boundary objects”的实现。
- 选择理由：L0 `index.md` §数据库是唯一正式转递源、L6 `ClaimRelationBuild/index.md` §正式传递原则都允许从 `final_claims/final_evidences/entity_registry` 这个正式阶段边界重新执行下游阶段；无需为验证额外引入新的 orchestrator 旁路或 topic-level gate 放宽。
