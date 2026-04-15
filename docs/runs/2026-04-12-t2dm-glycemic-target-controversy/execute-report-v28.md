# execute-report-v28

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v27.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v27.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v27.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：继续执行，不等待确认；目标仍是 query `2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理` 的 true full_acceptance authoritative run。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则 / §全局数据流：继续只改正式主链，不在 `runs/` 引入旁路修复。
- L1 `shared-semantics.md` §失败与阻断语义 / §禁止混淆：`ready_for_final` 不能与 failed mandatory gate 并存；`reviewed_claims_review_application` 不能伪装成 `final_claims_semantic_deduplication`。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`final_release_checks_review_application` 是唯一 final/context gate trace；`SemanticDeduplication` 只能消费真正 final-eligible reviewed 子集。
- L3 `PSQL-Schema-Registry.md` §关键表字段：本轮只在既有 `ready_for_final/checks/final_claims/.../cross_paper_relations/.../final_reports...` 正式字段内修正语义，不发明新对象名。
- L4 `static-file-tree.md` §单文件行数预算：改动仍留在既有阶段文件内，所有变更文件 <1000 行；`claim_normalization.py`/`review_application.py` 继续接近预算但未超线。
- L5 `acceptance-standards.md` §0.5 / §1.9 / §8.4：failed mandatory gate 不得进 final；风险标记不能替代阻断。
- L5 `acceptance-standards.md` §1.2 / §0.3：当前论文 authoritative final 不能被 paper-level 粗糙门槛整体压死；final/context 分流必须按 claim 语义完成。
- L7 `FinalClaimExtract-wide-recall.md` §质量要求：过滤 malformed fragment，避免把坏句子送进主链。
- L7 `FinalClaimExtract-merge-refinement.md` §失败处理与恢复 / §质量要求：merge anchor 应优先 publishable、保限定条件、不能把条件不同或 malformed claim 粗暴保留为主表达。
- L7 `FinalClaimExtract-claim-normalization.md` §质量要求：规范化后文本不能保留无意义 section label 噪声。
- L7 `FinalClaimExtract-review-application.md` §release 判定原则：`needs_recall=true` 或证据不足不得 ready for final；release gate 应按 claim-level 语义判定，而不是被 paper-level blanket veto 压死。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：dedup 只消费 gate-passed 子集，并应防御上游 gate 失真。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/review_application.py` | 修改 | 把 `claim_evidence_level_not_abstract_only` 纳入 `ready_for_final`，并移除对 `paper_primary_evidence_mode=abstract_only` 的 blanket veto | L5 §0.5/§1.9/§8.4；L7 `ReviewApplication` §release 判定原则 | 969 | ⚠️ 接近预算 |
| `server/stages/final_claim_extract/semantic_deduplication.py` | 修改 | 对 `final_release_checks_review_application` 做 mandatory gate defensive recheck，拒绝消费 gate failed reviewed claim | L2 对象流转约束；L7 `SemanticDeduplication` §输入与输出边界 | 197 | ✅ 安全 |
| `server/stages/final_claim_extract/merge_refinement.py` | 修改 | merge anchor 改为优先 publishable + authoritative section，而不是简单取最长句 | L7 `MergeRefinement` §质量要求 | 216 | ✅ 安全 |
| `server/stages/final_claim_extract/wide_recall.py` | 修改 | 新增对带内嵌 `In summary,` 的 fused fragment 过滤，阻断 malformed claim 进入 raw layer | L7 `WideRecall` §质量要求 | 431 | ✅ 安全 |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 清理 `Conclusions` / `STATEMENT 3:` 等 section label 噪声，避免规范化文本保留非论断前缀 | L7 `ClaimNormalization` §质量要求 | 822 | ⚠️ 接近预算 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v28.md` | 新增 | 记录本轮实现、验证、回归、commit 与未收敛项 | execute 输出要求 | 163 | ✅ 安全 |

## 4. PRD 对齐说明
- `review_application.py`：`ready_for_final` 现在显式包含 claim-level `claim_evidence_ready`；同时保留 `needs_recall/atomicity/provenance/exact_quote/source_scope/claim_role` gate，符合 L5 `final gate 不允许被失败标记绕过` 与 L7 `ReviewApplication` release contract。
- `review_application.py`：`paper_primary_evidence_mode_ready_for_final` 不再把 `abstract_only` 论文整体压死；现在只把 `full_text_blocked` 视为 paper-level 阻断，而 claim-level证据仍由 `claim_evidence_level_not_abstract_only` 控制，符合 diagnosis-v27 对“不要把 paper-level mode 当 blanket veto”的要求。
- `semantic_deduplication.py`：dedup 增加 mandatory final-gate defensive recheck，避免上游再出现 `ready_for_final=true` 但 mandatory check failed 时仍被 authoritative final 消费，符合 L2/L7 边界。
- `merge_refinement.py`：anchor 选择优先 publishable、非 parallel bundle、且 section 更 authoritative 的句子，避免 8351 这类把 `INTRO` fused fragment 当 merged 主表达，符合 L7 `merge 后文本必须更清晰，不得更模糊`。
- `wide_recall.py`：对内嵌 `In summary,` 的 discourse collision 直接视为 fragment，避免把 `However ... In summary ...` 混句送入 raw claims，符合 L7 `WideRecall` 对基本结构化质量的要求。
- `claim_normalization.py`：规范化 surface 清除 `Conclusions`、`STATEMENT n:` 前缀，避免 final/report 层把 section label 当 claim 正文的一部分；PRD 未单独规定具体清洗 regex，我选择在 normalization 层做通用 section-label 去噪，因为它不改变 claim ownership/gate，仅减少非语义前缀噪声。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 修正 ReviewApplication final gate 契约 | 把 `review_application.py` 的 `ready_for_final` 计算改成真正覆盖所有 mandatory final-gate 条件，尤其是 `claim_evidence_level_not_abstract_only` | ✅ 已落地 | `review_application.py:354-384` 把 `claim_evidence_ready` 纳入 `ready_for_final` | - |
| group_1 | 不要让 failed check 只记录在 `checks` 里却仍可放行 | ✅ 已落地 | 同上；`semantic_deduplication.py` 再做 mandatory gate defensive recheck | - |
| group_1 | 若需要，`semantic_deduplication.py` 再做一层 defensive recheck，拒绝消费任何 gate failed reviewed claim | ✅ 已落地 | `semantic_deduplication.py:_mandatory_final_gate_passed()` | - |
| group_2 恢复多篇论文 current-paper findings 完整性 | 避免生成类似 `However, intensive glycemic control in the short In summary ...` 这类 malformed current-paper claim | ✅ 已落地 | `wide_recall.py:_looks_like_fragment()` 新增 discourse-collision 过滤；离线回放不再生成该 raw claim | - |
| group_2 | 把 current-paper findings 的原子化与 role/scope 判定修回 PRD 要求 | ⚠️ 部分落地 | `merge_refinement.py` 改 merge anchor 优先级；`claim_normalization.py` 清理 section prefix；`review_application.py` 保留 claim-level gate | 真实 full run 因 provider live probe 失败未能跑到 phase1，无法完成 authoritative run 级闭环验证 |
| group_2 | 不要让 paper-level `paper_primary_evidence_mode` 或粗糙 `needs_recall` 启发式把本应进入 authoritative final 的 current-paper findings 整批压进 blocked/context | ✅ 已落地 | `review_application.py` 取消 `paper_primary_evidence_mode == structured_full_text` blanket veto，仅保留 `full_text_blocked` 阻断；`needs_recall` 逻辑未被放宽 | - |
| group_3 恢复 relation/cluster/controversy | 在 phase1 final set 恢复后，确保 relation 层真实枚举跨论文 candidate pairs 并对 near-zero relation 结果留下显式 failure 轨迹 | ❌ 未落地 | - | diagnosis-v27 fix_order 明确要求 group_3 在 phase1 recovery 后再做；本轮两次 fresh full run 均在上游 live probe 处失败为 0-output，未形成可验证的 phase1 recovered input。继续改 group_3 会变成脱离正式输入面的推测式修补，违反 L0 数据流与 diagnosis fix_order。 |
| group_4 representative/report | 在上游 final set 恢复后，优先从 cluster 成员中选择 publishable/scientific representative | ❌ 未落地 | - | 同上；在 authoritative final set 未恢复且 fresh run 未进入 phase1 时，先改 representative 选择会变成绕过上游根因的下游补丁。 |

what_not_to_do 对账：
- group_1 `不要仅在 report 或 quality_flags 层解释 abstract_only 风险` -> ✅ 未违反
- group_1 `不要保留 ready_for_final=true + failed mandatory check 的组合` -> ✅ 未违反（代码已消除此组合；fresh run 因 provider failure 未能再次 authoritative 验证）
- group_1 `不要让 dedup 继续盲信不完整 gate` -> ✅ 未违反
- group_2 `不要靠 query 关键词白名单硬编码当前题目` -> ✅ 未违反
- group_2 `不要把本应进入 final 的 current-paper findings 继续改名成 context 逃避完整性验收` -> ✅ 未违反
- group_2 `不要简单放宽所有 abstract_only claim 进 final` -> ✅ 未违反（仍要求 `claim_evidence_level_not_abstract_only`）
- group_3 `不要通过强行把 single-paper claims 拼成 controversy 来造结果` -> ✅ 未违反
- group_4 `不要把 placeholder 换个文案继续展示` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/final_claim_extract/review_application.py`：969 行，⚠️ 接近预算。
- `server/stages/final_claim_extract/semantic_deduplication.py`：197 行，✅ 安全。
- `server/stages/final_claim_extract/merge_refinement.py`：216 行，✅ 安全。
- `server/stages/final_claim_extract/wide_recall.py`：431 行，✅ 安全。
- `server/stages/final_claim_extract/claim_normalization.py`：822 行，⚠️ 接近预算。

## 7. 验证结果
1. `python -m py_compile server/stages/final_claim_extract/{review_application.py,semantic_deduplication.py,merge_refinement.py,wide_recall.py,claim_normalization.py}`
   - 结果：通过。
   - 覆盖：语法、导入链、修改文件基础可执行性。
   - 未覆盖：不等于 authoritative chain 行为正确。
2. `python - <<'PY' ... build_wide_recall_outputs(...) ...`（基于 `runs/7c24.../debug/structured-snapshot.json` 的离线回放）
   - 结果：`offline malformed raw claims 0`；新 `wide_recall.py` 不再生成 8351 的 `However ... In summary ...` raw claim。
   - 覆盖：group_2 对 malformed raw claim 的抑制逻辑。
   - 未覆盖：不是 fresh authoritative run；未覆盖 L2 review / final gate / relation / report。
3. `python - <<'PY' ... build_merge_refinement_outputs(...) ...`（基于 `runs/7c24.../debug/analysis-snapshot.json` 的离线回放）
   - 结果：8351 的目标 merged hit 中出现 `CONCLUSION quote_grounded` 版本：`This prospective cohort study demonstrates that intensive glycemic control was not associated with DR changes...`，说明新 merge anchor 逻辑会优先 authoritative publishable section。
   - 覆盖：group_2 对 merge anchor 选择的修复。
   - 未覆盖：不是 fresh authoritative run；未覆盖 review/relation/report 下游。
4. `python - <<'PY' ... _normalize_claim_surface(...) ...`
   - 结果：`Conclusions ...` -> `This prospective cohort study demonstrates ...`；`STATEMENT 3: ...` -> `We recommend ...`。
   - 覆盖：claim normalization section-label 清理。
   - 未覆盖：不证明 final/report 层一定采用这些文本。
5. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id b3161cea-1311-49d6-8cc1-e1c7c488adf0 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：fresh authoritative run 已执行，但在 live probe 处失败；summary 全链表计数均为 0，`final_report.failure_reason=live_probe_failed: Provider unreachable: [SSL: UNEXPECTED_EOF_WHILE_READING] ...`。
   - 覆盖：真实 full_acceptance run 尝试已发生；外部依赖当前不可用。
   - 未覆盖：未能进入 phase1，因此不能验证本轮代码在 authoritative chain 中的真实收敛效果。
6. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 7b89c4b9-89f4-48f9-ac5e-1d0310d1787a --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：再次 fresh authoritative run；同样 `live_probe_failed`，仍未进入 phase1。
   - 覆盖：证明不是单次偶发 run 抖动。
7. `python - <<'PY' ... review_claim_with_l2(...) ...`
   - 结果：返回 `review_status=provider_failed`，`provider_route.reason=L2 provider unreachable: [SSL: UNEXPECTED_EOF_WHILE_READING] ...`。
   - 覆盖：本轮涉及的外部依赖最小真实请求；当前外部 provider 确实不可用。
   - 未覆盖：无法验证 provider 恢复后 authoritative run 的真实输出质量。

## 8. 链路回归结论
- group_1 / final gate contract
  - `normalized_claims -> review_application ready_for_final`：✅ 代码层已把 `claim_evidence_level_not_abstract_only` 纳入放行布尔式。
  - `final_release_checks -> semantic_deduplication`：✅ 代码层已增加 mandatory gate defensive recheck。
  - authoritative full run 回归：❌ 两次 fresh run 均在 live probe 处失败，未进入可验证阶段。
  - 收敛判定：⚠️ 代码层完成，真实链路未收敛验证。
- group_2 / multi-paper final-claim completeness
  - `fused_chunks -> raw_claims_wide_recall`：✅ 离线回放证明 8351 malformed raw claim 被过滤。
  - `raw_claims -> merged_claims_merge_refinement`：✅ 离线回放证明 8351 conclusion-style claim 会被优先选为 merge anchor。
  - `normalized/review gate -> final_claims`：❌ authoritative full run 未进入 phase1，无法验证 final/context 分流与 final count。
  - 收敛判定：⚠️ 上游代码改善已验证，但 authoritative 链路未收敛验证。
- group_3 / relation-cluster-controversy
  - 未开始 authoritative 验证：上游 phase1 未恢复到可实跑输入，且 fresh run 被 provider live probe 阻断。
  - 收敛判定：❌ 未收敛。
- group_4 / representative-report
  - 未开始 authoritative 验证：上游 phase1 与 group_3 未形成可验证输入。
  - 收敛判定：❌ 未收敛。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | 代码层面 `ready_for_final` 布尔式显式包含 claim-level evidence gate，而不是只在 `checks` 里记录 | ✅ 通过 | 代码检查：`review_application.py` 的 `ready_for_final` 已包含 `claim_evidence_ready` | - |
| group_1 | fresh authoritative run 中不存在 `checks` 含 failed mandatory item 但 `ready_for_final=true` 的记录 | ❌ 未通过 | 两次 fresh run `b3161...` / `7b89...` 均因 `live_probe_failed` 未进入 phase1 | provider 当前不可用，无法完成 run 级验证 |
| group_1 | fresh authoritative run 中 `final_claims_semantic_deduplication` 不再保留 audit-v27 点名的 `abstract_only` failed-gate claim | ❌ 未通过 | 同上 | 同上 |
| group_2 | fresh authoritative run 中不再只剩单 paper 的 2 条 final claims | ❌ 未通过 | 同上 | 同上 |
| group_2 | full-text paper `8351...` 不再把当前论文主 finding 产成 malformed non-atomic bundle claim | ❌ 未通过 | authoritative rerun 未完成；补充离线证据：基于 `structured-snapshot.json` 的 `build_wide_recall_outputs()` 回放已不再产生该 malformed raw claim | authoritative run 未完成，不能按 diagnosis 原口径判通过 |
| group_2 | 新的 final/context 分流不再把 query 主轴相关的 current-paper findings 误下放到 context | ❌ 未通过 | authoritative rerun 未完成 | provider 当前不可用 |
| group_2 | review gate 不再把 paper-level `paper_primary_evidence_mode` 当 blanket veto 去压死 otherwise valid claim-level findings | ✅ 通过 | 代码检查：`review_application.py` 中 `paper_primary_evidence_mode_ready_for_final` 已从 `== structured_full_text` 改为仅阻断 `full_text_blocked` | - |
| group_3 | fresh authoritative run 的 `cross_paper_relations_cross_paper_relation_judgement` 不再为 0 | ❌ 未通过 | authoritative rerun 未完成 | upstream/provider failure |
| group_3 | fresh authoritative run 至少产生 1 个非 `single_paper` cluster | ❌ 未通过 | authoritative rerun 未完成 | upstream/provider failure |
| group_3 | target query 至少形成 1 个 controversy object | ❌ 未通过 | authoritative rerun 未完成 | upstream/provider failure |
| group_3 | 若 relation candidate space 仍为空，系统会留下显式 blocked/failure 轨迹，而不是静默返回空 rows | ❌ 未通过 | 本轮未落地 group_3 代码 | diagnosis fix_order 要求 phase1 recovery 后再做，且当前 authoritative run 未进入 phase1 |
| group_4 | fresh deliverable run 不再出现 `representative_generation_failed` | ❌ 未通过 | authoritative rerun 未完成 | upstream/provider failure |
| group_4 | 若仍存在 representative failure，`report_status` 必须保持 `blocked|failed|incomplete` | ✅ 通过 | 两次 fresh run `final_report.txt` 均为 `report_status: blocked` | - |
| group_4 | final report 的 cluster summary 不再把 malformed placeholder 或垃圾 claim 当主结论文本 | ❌ 未通过 | authoritative rerun 未完成到 cluster generation | upstream/provider failure |

## 10. commit 记录
- `52bffca` `fix final gate and restore multi-paper claim admission`

## 11. 已解决的 blocking issues
- 暂无 blocker 可在 authoritative fresh run 级别宣告完全解决；两次 fresh run 均在 live probe 处失败，未进入可复审的 phase1 authoritative 输出。
- 代码层已完成的直接修复：
  - `A27-B1` 根因代码已修：`ready_for_final` 已纳入 claim evidence gate，dedup 也不再盲信不完整 gate。
  - `A27-B2` 的两个已落地上游点：paper-level blanket veto 已移除；8351 malformed raw/merge anchor 逻辑已修。

## 12. 未解决的问题
- 新阻断：外部 provider 当前不可用。两次 fresh authoritative run 均以 `live_probe_failed: Provider unreachable: [SSL: UNEXPECTED_EOF_WHILE_READING] ...` 结束，导致全链输出计数为 0。
- `A27-B1` / `A27-B2`：虽然代码层与离线回放证据为正向，但缺少 fresh authoritative run 级验证，不能宣告收敛。
- `A27-B3`：本轮未落地 group_3；当前仍无 verified cross-paper relation / cluster / controversy 输出。
- `A27-B4`：本轮未落地 group_4；当前仅能确认 provider failure 场景下 `report_status` 仍诚实 blocked。
- `server/stages/final_claim_extract/review_application.py`（969 行）和 `claim_normalization.py`（822 行）继续接近 L4 预算。
- 工作树仍有与本轮无关的 `paper-assets/*`、`.cache/`、`.codex` 变更，未纳入 commit scope。

## 13. 分歧说明
- 与 diagnosis-v27 无实质分歧。本轮严格按 fix_order 先落 group_1/group_2 根因修复；未继续落 group_3/group_4 的原因不是延后，而是两次 fresh authoritative run 都在 live probe 处失败，无法形成 diagnosis 所要求的“phase1 recovery 后再修下游”的正式验证前提。继续改下游会变成脱离正式输入面的推测式修补，不符合 L0 正式数据流与 diagnosis-v27 fix_order。
