# execute-report-v29

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v28.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v28.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v28.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：继续执行，不等待确认；目标仍是 query `2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理` 的 true full_acceptance authoritative run。

## 2. PRD 约束确认
- L0 `index.md` §全局数据流 / §全局正式表分层：必须先修 `StructuredPreprocess` 正式输入层，不得绕过 `StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 正式主链。
- L1 `shared-semantics.md` §失败与阻断语义：provider 不可用只能显式记录为 `failed/blocked/provider_unavailable`，不能伪装成 phase1 成功输出。
- L2 `object-lifecycle-table.md` §StructuredPreprocess / §FinalClaimExtract：`fused_chunks_chunk_fusion` 是 `FinalClaimExtract` 正式输入；未形成 phase1 正式对象前，下游不能声称收敛。
- L3 `PSQL-Schema-Registry.md` §StructuredPreprocess / §FinalClaimExtract：run 级验证必须看 `clean_texts_text_cleaning`、`fused_chunks_chunk_fusion`、`final_release_checks_review_application`、`final_claims_semantic_deduplication` 等正式表是否真实落库。
- L4 `static-file-tree.md` §单文件行数预算 / §service-orchestrator 层：provider gateway 逻辑继续留在 `server/stages/structured_preprocess/provider_gateway.py`，不新增兼容层；单文件仍需 <1000 行。
- L5 `acceptance-standards.md` §0.5 / §1.9 / §8.2 / §8.4：没有 same-chain final 对象就不能用代码推理关闭 final gate 与 deliverable blocker；风险标记不能替代阻断。
- L6 `StructuredPreprocess/index.md` §正式传递原则 / §放行条件：text/table/image 三路必须真实进入 DB，`fused_chunks_chunk_fusion` 才能成为稳定正式输入。
- L7 `StructuredPreprocess-text-cleaning.md` §模型/并发 / §失败处理与恢复：L1 失败要显式记录，但不能因为单一 transport mode 假阴性把整轮 run 永久判死。
- L7 `StructuredPreprocess-chunk-fusion.md` §质量要求：`fused_chunks_chunk_fusion` 是后续分析唯一主入口；未恢复前不得抢修下游症状。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/structured_preprocess/provider_gateway.py` | 修改 | 为 openai-compatible L1/OCR route 增加 `chat.completions` / `responses` fallback，probe 成功后固化成功 mode，probe 全部失败时显式暴露 multi-mode exhausted 事实 | L6 `StructuredPreprocess/index.md` §放行条件；L7 `StructuredPreprocess-text-cleaning.md` §失败处理与恢复；L4 `static-file-tree.md` §service-orchestrator 层 | 847 | ⚠️ 接近预算 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v29.md` | 新增 | 记录本轮实现、验证、回归、commit 与未收敛项 | execute 输出要求 | 112 | ✅ 安全 |

## 4. PRD 对齐说明
- `provider_gateway.py`：对 openai-compatible L1/OCR route 不再只信单一 `request_mode`；实际调用与 eager probe 都会按 `preferred -> alternate` 顺序尝试 `chat.completions/responses`，符合 diagnosis-v28 `group_1` 与 L7 `TextCleaning` 的“失败要显式记录，但不能让单次 preflight 假阴性提前杀死整轮 run”。
- `provider_gateway.py`：probe 成功时会把 route 的 `request_mode/request_path/transport_surface` 固化为真实可用 mode；probe 失败时把 `attempted_request_modes` 和 `multi_fallback_exhausted` 暴露到 route summary。这样保持 L0/L1 要求的 fail-closed 语义，但把“transport mode 假阴性”与“真实 provider outage”区分开来。
- `provider_gateway.py`：实际 `call_l1_json/call_ocr_json` 与 probe 共用同一 fallback 逻辑，避免 probe 用一个 mode、正式调用又退回旧 mode 的分层漂移；该选择是对 diagnosis-v28 根因 2 的直接落地，PRD 未规定具体 fallback 机制，但该实现不改变任何正式对象命名或消费边界。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `加固 StructuredPreprocess L1 provider gateway` | 把 StructuredPreprocess 的 openai-compatible L1 route 改成和现有 L2 gateway 同级别的健壮调用 | ✅ 已落地 | `provider_gateway.py:_request_mode_attempts()`、`_call_openai_chat_json()` 为 openai-compatible route 增加双 mode attempt loop | - |
| group_1 `加固 StructuredPreprocess L1 provider gateway` | 不要只用单一 `request_mode` 做 eager probe | ✅ 已落地 | `provider_gateway.py:_probe_l1_route()` 现在显式尝试 `chat.completions` 与 `responses` | - |
| group_1 `加固 StructuredPreprocess L1 provider gateway` | 应在真正声明 `provider_unavailable` 前尝试等价 transport mode/fallback | ✅ 已落地 | `provider_gateway.py:_probe_l1_route()` 只有在 fallback 全部失败后才标记 `provider_unavailable` | - |
| group_1 `加固 StructuredPreprocess L1 provider gateway` | 并把 probe 失败与实际模块调用失败区分记录 | ✅ 已落地 | probe 失败现在记录 `live_probe_failed: ... across request modes`；实际调用仍由 `call_l1_json/call_ocr_json` 返回真实调用异常 | - |
| group_1 `加固 StructuredPreprocess L1 provider gateway` | 保持 fail-closed 语义，但不要让一次 preflight 假阴性直接把整轮 same-chain run 的 10 篇 paper 全部压成 0-output | ⚠️ 部分落地 | 代码已消除单 mode preflight 假阴性；fresh run `0c95405a...` 证明在双 mode 都失败后才 fail-close | 当前 provider 仍真实不可达，phase1 仍为 0-output |
| group_2 `在 phase1 真正恢复后，用同链 authoritative rerun 关闭 execute-v28 的 run-level未证实项` | 这一组的前提是 group_1 之后 fresh run 真正进入 phase1 | ✅ 已落地 | 已执行 fresh full_acceptance run `0c95405a-a008-4dd6-88bf-98a2eb922270` 做同链验证 | - |
| group_2 | 若 rerun 已到达 ReviewApplication / SemanticDeduplication，就按 run 级事实核对 execute-v28 的 gate 修复是否真的收敛 | ✅ 已落地 | fresh run 未到达 phase1，故按 run 级事实明确记录未收敛，而非继续脑补下游成功 | - |
| group_2 | 若 rerun 仍卡在 provider 层，则本组不得凭代码想象继续改下游 | ✅ 已落地 | 本轮未继续修改 `review_application.py` / `semantic_deduplication.py` / relation / report 下游 | - |

what_not_to_do 对账：
- group_1 `不要绕过 StructuredPreprocess 直接复用旧 runs 或旧 phase1 结果` -> ✅ 未违反
- group_1 `不要把 blocked report 伪装成成功 deliverable` -> ✅ 未违反
- group_1 `不要放宽 final-gate 或下游 report 逻辑来掩盖 phase1 未执行` -> ✅ 未违反
- group_2 `不要在 same-chain rerun 未到达 ReviewApplication 前继续修改 ReviewApplication/Relation/Report 下游症状` -> ✅ 未违反
- group_2 `不要用 bounded rerun 代替 full_acceptance authoritative run` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/structured_preprocess/provider_gateway.py`：847 行，⚠️ 接近预算，但仍符合 L4 `<1000` 约束。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v29.md`：112 行，✅ 安全。

## 7. 验证结果
1. `python -m py_compile "server/stages/structured_preprocess/provider_gateway.py" "server/stages/structured_preprocess/consumer.py" "server/orchestrator/pipeline.py"`
   - 结果：通过。
   - 覆盖：provider gateway 改动后的语法与导入链。
   - 未覆盖：不代表 live provider 可用。
2. `python - <<'PY' ... build_structured_preprocess_provider_context() ... print(ctx.l1_route_summary()) ... PY`
   - 结果：返回 `request_mode=multi_fallback_exhausted`，`attempted_request_modes=['chat.completions','responses']`，`reason=live_probe_failed: ... across request modes ...`。
   - 覆盖：证明 route summary 已不再把同一故障伪装成单一 `chat.completions` mode；probe 与 fallback 区分被真实执行。
   - 未覆盖：provider 仍不可达，未形成 phase1 正式对象。
3. `python - <<'PY' ... ctx.call_l1_json(...) ... PY`
   - 结果：真实最小外部请求仍失败，异常为 `live_probe_failed: OpenAI-compatible provider call failed across request modes: chat.completions ... | responses ...`。
   - 覆盖：满足“涉及外部依赖必须做最小真实请求”要求，并证明当前剩余 blocker 已收敛为真实 provider outage，而不是单 mode 假阴性。
   - 未覆盖：不证明 full chain 可交付。
4. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 0c95405a-a008-4dd6-88bf-98a2eb922270 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 结果：fresh same-chain authoritative run 已执行；`runs/0c95405a.../debug/structured-blockers.json` 显示 10/10 blockers 现在是 `request_mode=multi_fallback_exhausted` 且附带 `attempted_request_modes=['chat.completions','responses']`；`authoritative-topic-acceptance-summary.json` 仍显示 phase1 / final / relation / controversy 全 0；`final_report.txt` 仍为 blocked 占位。
   - 覆盖：group_1 run-level rerun；group_2 前提核查；L5 对 same-chain run 的真实证据要求。
   - 未覆盖：未进入 `ReviewApplication` / `SemanticDeduplication`，因此不能验证 A28-B2/A28-B3 收敛。

## 8. 链路回归结论
- group_1 / StructuredPreprocess provider gateway
  - `build_structured_preprocess_provider_context -> _probe_l1_route`：✅ 已真实尝试 `chat.completions` 与 `responses` 双 mode。
  - `provider route summary -> structured-blockers.json`：✅ blocker 证据已升级为 `multi_fallback_exhausted + attempted_request_modes`，不再是旧的单 mode 假阴性表达。
  - `StructuredPreprocess formal outputs`：❌ fresh run `0c95405a...` 仍无 `clean_texts_text_cleaning` / `fused_chunks_chunk_fusion`。
  - 收敛判定：⚠️ 根因 2（单 mode fallback 缺失）已修复并经真实请求验证；根因 1 仍收敛为真实 provider outage，整条链路未收敛。
- group_2 / downstream authoritative verification
  - `StructuredPreprocess -> FinalClaimExtract`：❌ `fused_chunks_chunk_fusion=0`，未进入 `FinalClaimExtractService.run` 的可验证路径。
  - `ReviewApplication / SemanticDeduplication`：❌ `review_results_review_application=0`、`final_release_checks_review_application=0`、`final_claims_semantic_deduplication=0`。
  - `ClaimRelationBuild / ReportAssemble deliverable`：❌ `cross_paper_relations=0`、`controversy_reports=0`，`final_report.txt` 仍是 blocked placeholder。
  - 收敛判定：❌ 未收敛；当前不能关闭 A28-B2/A28-B3。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | `server/stages/structured_preprocess/provider_gateway.py` 对 openai-compatible L1 route 不再只依赖单一 `request_mode` 的 eager live probe；代码中存在实际 fallback/重试分支，且 probe 失败不会在未尝试替代 mode 前直接把 route 永久改写为 `provider_unavailable`。 | ✅ 通过 | 代码检查 + 实际 route summary：`_request_mode_attempts()` / `_call_openai_chat_json()` / `_probe_l1_route()`；真实输出显示 `attempted_request_modes=['chat.completions','responses']` | - |
| group_1 | fresh same-chain authoritative run 不再在 `structured-blockers.json` 中出现 10/10 papers 同一条 `live_probe_failed ... request_mode=chat.completions` 的统一阻断。 | ✅ 通过 | `runs/0c95405a.../debug/structured-blockers.json` 现为 `request_mode=multi_fallback_exhausted`，并记录双 mode attempts | - |
| group_1 | fresh same-chain authoritative run 至少进入 StructuredPreprocess 正式产物层，产生非 0 的 `clean_texts_text_cleaning` 或 `fused_chunks_chunk_fusion` 计数。 | ❌ 未通过 | `runs/0c95405a.../debug/authoritative-topic-acceptance-summary.json` phase1 计数仍全 0 | 当前 provider 在双 mode 下都真实不可达 |
| group_2 | fresh same-chain authoritative run 中 `review_results_review_application`、`final_release_checks_review_application`、`final_claims_semantic_deduplication` 均大于 0。 | ❌ 未通过 | `authoritative-topic-acceptance-summary.json` 中三者均为 0 | 上游 phase1 未恢复 |
| group_2 | fresh same-chain authoritative run 至少形成 1 条 `cross_paper_relations_cross_paper_relation_judgement` 与 1 条 `controversy_reports_controversy_report_writing`，且 final report 不再只是 provider-failure placeholder。 | ❌ 未通过 | 同 summary + `reports/final_report.txt`：relations=0、controversies=0、`report_status=blocked` | 上游 phase1 未恢复 |
| group_2 | 若 rerun 到达 ReviewApplication / SemanticDeduplication 后仍存在 gate 或 deliverable 问题，execute-report 必须逐条对账 diagnosis 给出的 acceptance_checklist，不得把问题归咎为旧的 provider blocker。 | ✅ 通过 | 本报告已逐条对账；同时明确 fresh rerun 并未到达 ReviewApplication，因此没有伪装成已验证 | - |

## 10. commit 记录
- `dda688b` `fix structured preprocess provider mode fallback probing`
- 本报告文件将在后续 docs commit 一并提交；本节先记录已完成的代码边界提交。

## 11. 已解决的 blocking issues
- 尚无 audit blocker 被 authoritative run 级别完全关闭。
- 但 `A28-B1` 的上游歧义已被消除：当前 fresh run 与最小真实请求都证明失败不是“只在 `chat.completions` 下的 transport-mode 假阴性”，而是 `chat.completions + responses` 双 mode 均不可达的真实 provider outage。

## 12. 未解决的问题
- `A28-B1`：fresh run `0c95405a...` 仍在 StructuredPreprocess probe 前被真实 provider outage 阻断，phase1 正式对象仍为 0。
- `A28-B2`：没有 post-v29 same-chain run 到达 `ReviewApplication` / `SemanticDeduplication`，run-level convergence 仍未建立。
- `A28-B3`：仍无 true full_acceptance authoritative deliverable；final claims / relations / controversies 继续为 0，final report 仍是 blocked placeholder。
- `server/stages/structured_preprocess/provider_gateway.py` 现为 847 行，接近 L4 预算。

## 13. 分歧说明
- 与 diagnosis-v28 无实质分歧。本轮严格先修 group_1 根因，并在同链 fresh run 后停止继续下游改动，因为 fresh run 仍被真实 provider outage 阻断。继续修改 `ReviewApplication/Relation/Report` 会违反 diagnosis-v28 `group_2` 的前提约束与 L0 正式数据流。
