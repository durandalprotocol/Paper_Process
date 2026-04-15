# execute-report-v25

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v24.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v24.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v24.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：按 diagnosis-v24 修 A24-B1/A24-B2/A24-B3；恢复真正 full-chain acceptance 入口；补齐 `RepresentativeClaimWriting` 的 `entity_registry_claim_normalization[]` 输入与严格失败语义；补齐 `ConfidencePropagation` 的 `graph_nodes_graph_construction[]` 输入；真实改代码、跑命令、commit。

## 2. PRD 约束确认
- L0 `human_input_doc/2026-04-01-architect-addition/index.md:21-24,103-115`：正式验收必须沿完整阶段顺序形成同一 run 同步视图；`runs/` 只做调试与核查，不是正式中继。
- L1 `shared-semantics.md:40-45,121-128`：失败/阻断不能伪装成正式成功对象；final/context/gate 不能被 warning 替代。
- L2 `object-lifecycle-table.md:87-90,135-140,146-153`：`entity_registry_claim_normalization` 是 `ClaimRelationBuild / ReportAssemble` 正式输入；`graph_nodes_graph_construction` 是 `ConfidencePropagation` 正式输入；`cluster_details_representative_claim_writing` 是 `FinalReportAssembly` 正式输入。
- L3 `PSQL-Schema-Registry.md:276-280`：`graph_nodes_graph_construction`、`confidence_scores_confidence_propagation`、`cluster_details_representative_claim_writing`、`final_reports_final_report_assembly` 必须继续落到正式 schema。
- L5 `acceptance-standards.md:69-121,265-281,299-321`：final/report 事实句必须忠实、可回链、原子；风险标记不能替代阻断；full acceptance 必须基于同一批活跃结构化结果同步视图。
- L6 `ClaimRelationBuild/index.md:41-44`：阶段必须沿 `final_claims / final_evidences / entity_registry / entity_links` 的正式边界消费声明输入。
- L6 `ReportAssemble/index.md:43-52`：报告层只能消费成功完成的上游正式对象；失败必须公开暴露，不能补造替代结果。
- L7 `ClaimRelationBuild-confidence-propagation.md:25-39,131-132`：`ConfidencePropagation` 正式输入包含 `graph_nodes_graph_construction[]`；图变化后必须整体重算。
- L7 `ReportAssemble-representative-claim-writing.md:26-33,89-103,121-123`：`RepresentativeClaimWriting` 正式输入包含 `entity_registry_claim_normalization[]`；若无法生成高质量 representative，必须写 `representative_generation_failed`，不得拿簇内坏 claim / quote rewrite 伪装成功。
- L7 `ReportAssemble-final-report-assembly.md:27-35,95-110,126-133`：最终报告只消费声明输入；若上游 representative 失败，必须公开暴露该失败。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `scripts/run_authoritative_topic_acceptance.py` | 修改 | 恢复 `full_acceptance` / `bounded_targeted_rerun` 双入口，并补回 bounded path 的正式落库返回链路 | L0 `index.md:103-115`；L5 `acceptance-standards.md:299-321` | 421 | ✅ 安全 |
| `server/stages/claim_relation_build/service.py` | 修改 | 让 `ClaimRelationBuildService.run()` 显式把 `graph_nodes_graph_construction[]` 传给 `build_confidence_outputs()` | L6 `ClaimRelationBuild/index.md:41-44`；L7 `ClaimRelationBuild-confidence-propagation.md:25-32` | 92 | ✅ 安全 |
| `server/stages/claim_relation_build/confidence_propagation.py` | 修改 | 在 confidence 计算/解释中真实消费 `graph_nodes_graph_construction[]` | L7 `ClaimRelationBuild-confidence-propagation.md:25-39` | 683 | ✅ 安全 |
| `server/stages/report_assemble/service.py` | 修改 | 让 `ReportAssembleService.run()` 显式把 `entity_registry_claim_normalization[]` 传给 representative 模块 | L6 `ReportAssemble/index.md:43-52`；L7 `ReportAssemble-representative-claim-writing.md:26-33` | 103 | ✅ 安全 |
| `server/stages/report_assemble/representative_claim_writing.py` | 修改 | 用实体注册层约束 representative 选择，并移除 quote rewrite 成功路径，恢复严格失败语义 | L7 `ReportAssemble-representative-claim-writing.md:89-103,121-123`；L5 `acceptance-standards.md:265-281` | 306 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v25.md` | 新增 | 记录本轮实现、验证、链路回归与未收敛项 | execute 输出要求 | 150 | ✅ 安全 |

## 4. PRD 对齐说明
- `run_authoritative_topic_acceptance.py`
  - 对齐：L0/L5 要求 full acceptance 与 bounded targeted rerun 明确分离，不能再把 bounded rerun 包装成 full acceptance。
  - 落地：脚本保留 `--mode bounded_targeted_rerun` 供诊断工具使用，同时默认 `--mode full_acceptance` 走 `pipeline.run_topic_research()`；bounded path 的 `replace_run_outputs()`/`analysis_table_counts` 返回链路也补回，确保 targeted path 仍然是正式落库而不是悬空对象。
- `claim_relation_build/service.py` + `confidence_propagation.py`
  - 对齐：L7 明确 `ConfidencePropagation` 输入必须包含 `graph_nodes_graph_construction[]`。
  - 落地：caller 传入 `graph_nodes`；callee 在 local score、graph contract bonus、score explanation 中实际读取 claim/paper nodes，而不是只加空形参。
- `report_assemble/service.py` + `representative_claim_writing.py`
  - 对齐：L7 明确 `RepresentativeClaimWriting` 输入必须包含 `entity_registry_claim_normalization[]`，且失败时必须写 `representative_generation_failed`。
  - 落地：caller 传入 `entity_registry`；模块在 representative 选择时校验 claim text 是否满足实体契约；当 claim text 非科学断言或不满足实体契约时直接失败，不再从 `exact_quote/evidence.content` 重写出新的“成功 representative”。这使 4 个 fragment cluster 回到 PRD 要求的失败暴露语义。
- `FinalReportAssembly` 链路
  - 对齐：L6/L7 要求 report 只消费成功完成的上游正式对象，失败必须公开暴露。
  - 落地：本轮未再改 `final_report_assembly.py`；通过 representative 层恢复失败语义，让 final report 继承 `Representative claim unavailable: representative_generation_failed`，不再继承错误 merge sentence。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `把 acceptance 入口从 bounded stage-boundary rerun 恢复为真正的 full_acceptance authoritative path` | 在现有 acceptance 脚本内提供真正的 full_acceptance 路径 | ✅ 已落地 | `scripts/run_authoritative_topic_acceptance.py`：默认模式改为 `full_acceptance`，显式分流到 `_full_chain_authoritative_run()` | - |
| group_1 | target run 必须从同一 run 的 full-chain authoritative pipeline 产出 phase1/phase2/phase3 正式对象与 summary | ⚠️ 部分落地 | 代码已切回 `pipeline.run_topic_research()`；真实命令已启动 full-chain run `1a73dc90-16b0-4cb6-8c15-616fcecca4ff` | 真实 full-chain 命令在本轮验证窗口内持续运行、未完成；因此代码入口已恢复，但产物证据尚未收敛 |
| group_1 | 不得再把 clone source-run phase1 + rerun 后半链的 bounded 路径包装成 full acceptance | ✅ 已落地 | `scripts/run_authoritative_topic_acceptance.py`：bounded mode 明确命名为 `bounded_targeted_rerun`，summary/note 保持 `not full_acceptance` | - |
| group_2 `修复 RepresentativeClaimWriting 的 L7 输入契约与失败语义，阻断坏 representative 进入 final report` | `ReportAssembleService.run()` 按 L7 传 `entity_registry_claim_normalization[]` | ✅ 已落地 | `server/stages/report_assemble/service.py` | - |
| group_2 | 在 representative 生成中引入正式实体层约束 | ✅ 已落地 | `server/stages/report_assemble/representative_claim_writing.py`：`_claim_text_matches_entity_contract()` / `_matches_claim_entity_contract()` | - |
| group_2 | 把 current rewrite 逻辑改成“只有高质量才成功，否则 `representative_generation_failed`” | ✅ 已落地 | `server/stages/report_assemble/representative_claim_writing.py`：删除 `_rewrite_from_exact_quote()` 成功路径；非科学 claim 直接失败 | - |
| group_2 | 对当前 4 个 fragment clusters，优先恢复失败暴露，而不是继续把 parent multi-assertion quote 冒充 representative | ✅ 已落地 | bounded rerun `caad2bb8-7aad-40b1-9497-fc89ce19cc4c` 中 bad sentence 命中为 0，失败记录增至 18 | - |
| group_3 `补齐 ConfidencePropagation 的 graph_nodes 输入契约` | caller 显式传 `graph_nodes_graph_construction[]` | ✅ 已落地 | `server/stages/claim_relation_build/service.py` | - |
| group_3 | callee 真实消费 `graph_nodes_graph_construction[]` | ✅ 已落地 | `server/stages/claim_relation_build/confidence_propagation.py`：读取 claim/paper nodes 并写入 score/explanation | - |
| group_3 | 修复后 target run 仍形成非空 `confidence_scores_confidence_propagation / robustness_checks` | ✅ 已落地 | bounded rerun `caad2bb8-7aad-40b1-9497-fc89ce19cc4c` summary：`confidence=60`、`robustness_checks=3` | - |

what_not_to_do 对账：
- group_1 `不要把 authoritative_stage_boundary_rerun 仅改名为 full_acceptance` -> ✅ 未违反（bounded mode 仍明确输出 `authoritative_stage_boundary_rerun` / `not full_acceptance`）
- group_1 `不要继续让 summary 固定 full_acceptance_eligible=false 后再在 execute-report 口头声称 full_acceptance` -> ✅ 未违反（full_acceptance 与 bounded 模式分别生成不同 summary 字段）
- group_1 `不要引入 replay/shim/旧兼容层` -> ✅ 未违反
- group_2 `不要只给 merged quote 加字符串黑名单` -> ✅ 未违反（直接移除 rewrite 成功路径）
- group_2 `不要继续用 representative_claim_rewritten 掩盖本应失败的情况` -> ✅ 未违反（该成功路径已移除）
- group_2 `不要为了追求 report 看起来更完整而隐藏 representative_generation_failed` -> ✅ 未违反（final report 仍公开失败记录）
- group_3 `不要只改文档或注释` -> ✅ 未违反
- group_3 `不要仅在函数签名里添加 graph_nodes 后完全不消费` -> ✅ 未违反（score/explanation 真实消费）

## 6. 文件结构确认
- `scripts/run_authoritative_topic_acceptance.py`：421 行，✅ 安全。
- `server/stages/claim_relation_build/service.py`：92 行，✅ 安全。
- `server/stages/claim_relation_build/confidence_propagation.py`：683 行，✅ 安全。
- `server/stages/report_assemble/service.py`：103 行，✅ 安全。
- `server/stages/report_assemble/representative_claim_writing.py`：306 行，✅ 安全。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v25.md`：150 行，✅ 安全。

## 7. 验证结果
1. `python -m py_compile scripts/run_authoritative_topic_acceptance.py server/stages/claim_relation_build/service.py server/stages/claim_relation_build/confidence_propagation.py server/stages/report_assemble/service.py server/stages/report_assemble/representative_claim_writing.py server/stages/report_assemble/final_report_assembly.py server/orchestrator/pipeline.py`
   - 结果：通过。
   - 覆盖：代码可加载；本轮改动未破坏解释器级语法。
   - 未覆盖：不等于业务链路完成。
2. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id caad2bb8-7aad-40b1-9497-fc89ce19cc4c --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode bounded_targeted_rerun`
   - 结果：完成。
   - 关键输出：`validation_scope=authoritative_stage_boundary_rerun`、`full_chain_authoritative_input=false`、`confidence_scores_confidence_propagation=60`、`robustness_checks=3`、`cluster_details_representative_claim_writing=26`、`final_reports_final_report_assembly=1`。
   - 覆盖：bounded path 仍被明确标记为非 full acceptance；B2/B3 的真实 code path 被重新执行并落库。
   - 未覆盖：不能替代 A24-B1 的 full-chain acceptance 验证。
3. `python - <<'PY' ...`（搜索 bounded final report / cluster details 中的坏 representative）
   - 结果：bad merged sentence 在 `final_report.txt` 命中 `0`，在 `cluster_details_representative_claim_writing` 命中 `0`；`Representative claim unavailable: representative_generation_failed` 分别命中 `18` / `18`。
   - 覆盖：A24-B2 直接 blocker 已从正式报告链路消失，并回到 PRD 要求的失败暴露语义。
   - 未覆盖：不证明上游 `FinalClaimExtract` fragment 风险已根除，只证明 representative/report 不再把它 rewrite 成成功句子。
4. `python - <<'PY' ...`（静态检查 caller/callee 契约）
   - 结果：`report_service_entity_registry=True`、`representative_uses_entity_contract=True`、`representative_no_quote_rewrite=True`、`claim_service_graph_nodes=True`、`confidence_signature_graph_nodes=True`、`confidence_explanation_graph_nodes=True`、`script_full_acceptance_mode=True`、`script_full_scope_marker=True`。
   - 覆盖：A24-B3 两侧 input contract 已真实落在 caller + callee + implementation，而不是停留在注释层。
5. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 37e53b63-2de4-4014-8557-33b0d4020de6 --query "..." --mode full_acceptance`（900000ms）以及同命令重试（1800000ms）
   - 结果：两次都因超时被终止；随后改用后台命令启动 `target_run_id=1a73dc90-16b0-4cb6-8c15-616fcecca4ff`，在本报告截点仍处于运行中，只生成 `runs/.../debug/retrieval-context.json`。
   - 覆盖：full_acceptance 入口已真实可调用，且不再落到 bounded path。
   - 未覆盖：**本轮尚未取得 A24-B1 要求的 full-chain summary 成功证据**，因此 A24-B1 不能声称已收敛。

## 8. 链路回归结论
- group_1 / A24-B1
  - acceptance entry mode selection：✅ 代码入口恢复为 `full_acceptance` / `bounded_targeted_rerun` 双路径。
  - bounded path naming：✅ bounded rerun summary 明确保持 `authoritative_stage_boundary_rerun` / `full_chain_authoritative_input=false`。
  - full-chain target run execution：⚠️ 已真实触发，但在本轮验证窗口内未跑完；尚无 `full_chain_authoritative_run` summary。
  - 收敛判定：❌ **未收敛**。
- group_2 / A24-B2
  - `ReportAssembleService -> RepresentativeClaimWriting`：✅ caller 显式传 `entity_registry_claim_normalization[]`。
  - representative candidate selection：✅ scientific claim + entity contract 通过才成功；quote rewrite 成功路径已删除。
  - `cluster_details_representative_claim_writing`：✅ 4 个坏 cluster 不再产出 merged sentence，而是回到 `representative_generation_failed`。
  - `final_report.txt`：✅ 官方报告不再继承诊断点名坏句子。
  - 收敛判定：✅ **在 bounded rerun 证据面已收敛。**
- group_3 / A24-B3
  - `ClaimRelationBuildService -> build_confidence_outputs`：✅ caller 传 `graph_nodes_graph_construction[]`。
  - `build_confidence_outputs()`：✅ callee 真实消费 graph nodes 并写入 explanation。
  - `ReportAssembleService -> build_cluster_details`：✅ caller 传 `entity_registry_claim_normalization[]`。
  - `build_cluster_details()`：✅ representative 模块真实消费实体注册层。
  - bounded rerun outputs：✅ `confidence_scores_confidence_propagation=60`、`robustness_checks=3` 非空。
  - 收敛判定：✅ **代码契约与 bounded rerun 证据已收敛。**

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | full acceptance 命令的 summary 必须显示 `validation_scope=full_chain_authoritative_run` 且 `full_chain_authoritative_input=true`。 | ❌ 未通过 | 已两次直接执行 full_acceptance 命令并一次后台启动；截至报告截点尚未生成对应 summary | full-chain run 尚未完成 |
| group_1 | target run 必须在同一 run 下同时形成 phase1、phase2、phase3 正式对象，而不是复用 source-run phase1 authoritative objects。 | ❌ 未通过 | full-chain run `1a73dc90-16b0-4cb6-8c15-616fcecca4ff` 目前仅见 `retrieval-context.json`，尚未形成 phase1/2/3 完整正式对象证据 | full-chain run 尚未完成 |
| group_1 | bounded targeted rerun 若被保留，必须继续明确标识为非 full_acceptance。 | ✅ 通过 | bounded run `caad2bb8-7aad-40b1-9497-fc89ce19cc4c` summary：`validation_scope=authoritative_stage_boundary_rerun`、`full_chain_authoritative_input=false`、note 含 `is not full_acceptance` | - |
| group_2 | `RepresentativeClaimWriting` 代码路径必须显式接入并消费 `entity_registry_claim_normalization[]`。 | ✅ 通过 | `report_service_entity_registry=True`、`representative_uses_entity_contract=True` | - |
| group_2 | 4 个问题 cluster 不得再写出 `Compared to standard group, the use of insulin in combination with multiple oral agents, weight gain, and episodes of severe hypoglycemia was increased significantly more in the intensive treatment group`。 | ✅ 通过 | bounded report / cluster detail 搜索命中均为 `0` | - |
| group_2 | 对无法生成高质量 representative 的 cluster，正式产物必须保留 `representative_generation_failed`，而不是 silent rewrite success。 | ✅ 通过 | bounded `final_report.txt` / `cluster_details_representative_claim_writing` 中 failure 分别为 `18/18` | - |
| group_3 | caller 与 callee 都必须显式接入 `graph_nodes_graph_construction[]`。 | ✅ 通过 | `claim_service_graph_nodes=True`、`confidence_signature_graph_nodes=True` | - |
| group_3 | `graph_nodes_graph_construction[]` 必须被真实消费，而不是签名占位。 | ✅ 通过 | `confidence_explanation_graph_nodes=True`；代码中 local score / explanation 都读取 claim/paper nodes | - |
| group_3 | 修复后 target run 仍要产生非空 `confidence_scores_confidence_propagation` 与 `robustness_checks`。 | ✅ 通过 | bounded summary：`confidence_scores_confidence_propagation=60`、`robustness_checks=3` | - |

## 10. commit 记录
- `d4c8858` `fix A24 acceptance and report contracts`

## 11. 已解决的 blocking issues
- `A24-B2`：已解决。RepresentativeClaimWriting 不再把 fragment final claim rewrite 成错误 representative；正式 report 改为公开 `representative_generation_failed`。
- `A24-B3`：已解决。`ConfidencePropagation` / `RepresentativeClaimWriting` 的 L7 输入契约已在 caller + callee + bounded rerun 输出链路中同时落实。

## 12. 未解决的问题
- `A24-B1`：**仍未解决**。虽然 full_acceptance 入口代码已恢复，但 full-chain authoritative run 在本轮验证窗口内尚未完成，缺少 `validation_scope=full_chain_authoritative_run` 的正式 summary 与同一 run phase1/2/3 完整落库证据。
- 后台 full-chain run `1a73dc90-16b0-4cb6-8c15-616fcecca4ff` 仍在运行；audit/下一轮 execute 需要继续观察其是否完成，或进一步收敛 full-chain 性能/执行窗口问题。
- 工作树中仍存在与本轮无关的 `paper-assets/*`、`.cache/`、`.codex` 改动；不会纳入本轮 commit。

## 13. 分歧说明
- 与 diagnosis-v24 无方向分歧：本轮仍按 `group_1 -> group_2 -> group_3` 顺序执行。
- 唯一差异是 `group_2` 里我选择**移除 quote rewrite 成功路径**而不是继续保留“faithful rewrite”分支。理由：L7 只要求“无法生成高质量 representative 时必须失败”，并未要求保留 rewrite 成功路径；当前直接 blocker 正是该路径制造的错误事实句，因此按 L1/L5/L7 先恢复严格失败语义更符合 PRD。
