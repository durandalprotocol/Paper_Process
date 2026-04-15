# execute-report-v10

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v9.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v9.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v9.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：修复唯一 blocker `A4-B3`，让 live L2 成为 relation semantic judgement 的正式主路径；fallback 只保留为异常路径；positive authoritative rerun 继续保留非空 formal relations；negative-control 继续正确。

## 2. PRD 约束确认
- L0 `human_input_doc/2026-04-01-architect-addition/index.md` §全局正式原则/§全局数据流：正式链仍必须经 DB 走 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`，不能用 `runs/` 副本补锅。
- L1 `shared-semantics.md` §降级语义：`degraded` 只能是异常路径，不能继续作为 relation semantic judgement 的默认常态。
- L2 `object-lifecycle-table.md` §ClaimRelationBuild/§ReportAssemble：本轮只修 `cross_paper_relations_cross_paper_relation_judgement` 的正式主路径；confidence/cluster/matrix/controversy/report 继续消费同一 formal relation set，不新增第二套语义层。
- L3 `PSQL-Schema-Registry.md` §`cross_paper_relations_cross_paper_relation_judgement`：provider route / decision_source / degradation trace 继续收纳在已注册 `dimension_comparison` JSONB 内，不扩 schema。
- L4 `static-file-tree.md` §总体约束 1/2、§stage 层：provider 调用与 semantic judge 仍留在 `server/stages/claim_relation_build/`，不改下游层，不加 compat/shim。
- L5 `acceptance-standards.md` §4.1/§8.2/§8.3：relation 必须来自真实语义判定；formal set 不能断链；异常不能静默吞掉。
- L6 `ClaimRelationBuild/index.md` §阶段职责/§正式传递原则：本阶段必须真实完成跨论文 relation 精判，并把结果作为 `ReportAssemble` 唯一正式输入。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模型/并发/§核心任务/§数据流/§失败处理与恢复：初筛后必须先走 L2；只有 provider 异常才允许 fallback，并且要保留 uncertainty/degradation trace。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/provider_gateway.py` | 修改 | 把 L2 provider gateway 从默认 degraded stub 改成真实 live route 解析 + openai-compatible streamed JSON 调用；只有配置缺失/调用异常时才回到 degraded route | L1 `shared-semantics.md` §降级语义；L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模型/并发/§数据流；L4 `static-file-tree.md` §总体约束 1/2 | 440 | ✅ 安全 |
| `server/stages/claim_relation_build/l2_semantic_judgement.py` | 修改 | `judge_claim_pair_semantics()` 先调用 live L2，再做结构化规范化；fallback 后移为 provider degraded/异常路径并保留 degradation trace | L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务 第3点/§失败处理与恢复；L5 `acceptance-standards.md` §4.1/§8.3 | 355 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v10.md` | 新增 | 记录本轮 PRD 约束、代码改动、真实验证、formal ids 与 blocker 收敛状态 | AGENTS.md execute 输出要求 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `provider_gateway.py`
  - 对齐 PRD：L1 `shared-semantics.md` §降级语义；L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §模型/并发/§数据流。
  - 实现方式：gateway 现在先从 `ARCHITECT_ADDITION_L2_*` / repo `credentials.json` 解析 L2 配置，生成 `degraded=false, mode=live-l2-json, request_mode=chat.completions` 的正式 route，并通过 streamed OpenAI-compatible HTTP path 真正消费 `call_l2_json()`；只有配置缺失、HTTP/JSON 失败、无可抽取内容时才抛出 `ProviderCallError` 进入异常降级轨迹。
  - `PRD 未约束此项`：PRD 没有规定唯一 SDK/HTTP surface。我选择 openai-compatible streamed chat path，理由是当前仓内 L2 凭据可通过该 surface 返回真实 JSON 内容，且不新增新的兼容层。

- `l2_semantic_judgement.py`
  - 对齐 PRD：L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务 第3点/§数据流/§失败处理与恢复；L5 `acceptance-standards.md` §4.1/§8.3。
  - 实现方式：semantic judge 现在主路径为 `provider_context.call_l2_json()`，对 provider 输出做 relation/contradiction_type/reasons/flags 规范化，写回 `provider_route / decision_source / model_role`；只有 route degraded 或 provider 调用异常时才转入 `_fallback_semantic_judgement()`，并显式把 `structured_fallback_after_provider_error`、`attempted_live_route`、`semantic_judgement_degraded` 留在 formal trace。
  - 为保证与 L7 初筛边界一致，prompt 明确要求把 `formal_boundary` 当成 authoritative prior：`candidate_same_question` 默认按 same-question 处理，recommendation/result 跨抽象层优先判 `REFINE` 而不是常态 `INDEPENDENT`。

- 下游未改动
  - 对齐 PRD：L6 `ReportAssemble/index.md` §正式传递原则；diagnosis-v9 `fix_order` step 4。
  - 实现方式：本轮没有优先改 `ReportAssemble`；relation formal contract 未变，仍由 corrected relation set 自然驱动 confidence/cluster/matrix/report 重建。

## 5. 文件结构确认
- 本轮只改 `server/stages/claim_relation_build/` 与 `docs/runs/`，符合 L4 阶段层级要求。
- 当前行数：
  - `server/stages/claim_relation_build/provider_gateway.py`：440
  - `server/stages/claim_relation_build/l2_semantic_judgement.py`：355
  - `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v10.md`：待提交版本 < 1000
- 结构结论：全部显著低于 1000 行预算；未新增 test/shim/compat 层。

## 6. 验证结果

### 6.1 编译验证
- 命令：`python -m compileall server/stages/claim_relation_build`
- 关键结果：`provider_gateway.py`、`l2_semantic_judgement.py` 编译通过。
- 覆盖 PRD：L4 文件结构与真实可执行性。
- 未覆盖：不证明 live L2 行为，仍需 provider probe 与 authoritative rerun。

### 6.2 live L2 provider probe（主路径已恢复）
- 命令：`python - <<'PY' ... build_claim_relation_provider_context(); ctx.call_l2_json(...) ... PY`
- 关键结果：route summary 为 `provider_tier=L2 / mode=live-l2-json / request_mode=chat.completions / degraded=False`；同一 probe 成功返回 JSON payload。
- 覆盖 PRD：L7 `candidate pair generation -> L2 semantic relation judgment` 中的 live L2 main path 已存在真实消费者；L1 `degraded` 不再默认常态。
- 未覆盖：只证明 provider surface 可用，不证明整轮 relation formal set。

### 6.3 authoritative positive rerun（formal relation 非空且 provider-driven）
- 命令：`python scripts/rebuild_relation_report_validation.py --source-run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --target-run-id 94567890-1234-4234-8234-1234567890ab`
- 关键输出：`paper_count=5`、`final_claims=17`、`relations=13`、`confidence_scores=17`、`clusters=12`、`matrix_rows=60`、`controversies=0`。
- DB probe：relation type 分布为 `REFINE=6 / INDEPENDENT=7`；`decision_source=provider_l2_semantic_judgement` 共 13 条；`provider_route.degraded=false` 共 13 条；未出现默认 `structured_fallback` 常态化。
- audit 可抽查的 current formal ids：
  - positive relation ids：`443a67c6-65b8-4d55-9fbf-c415bf8f7423` (`REFINE`), `62ea89de-9367-4ee7-9ae4-7c10e9b3b903` (`REFINE`), `c169536d-8ea5-4ff9-8087-0dea8086045e` (`REFINE`), `e6908ca7-cf98-46fb-9586-2eabe13ccde3` (`REFINE`), `eba51da5-201c-4db5-af19-86acc012fcc9` (`REFINE`), `fabdace2-0dba-4c20-a37e-1a8efd6d7603` (`REFINE`)
  - cross-paper cluster id：`baa3f84b-0ae7-4329-87ea-452f518a891d`
  - matrix row ids with non-empty `relation_ids`：`29467d45-a1ee-47de-b049-c2bd5cacfc95`, `81c0fe45-091f-4a0f-b4d3-43a1d293ac7a`, `d7ad8182-1ec6-43dc-8992-9ee2e25f3897`
  - final report id：`4f988073-1b04-4c77-a8a2-c278fe583706`
- 覆盖 PRD：L0/L2/L6/L7 relation -> confidence -> cluster -> matrix -> final report 正式链；L5 §4.1/§8.2/§8.3。
- 未覆盖：不替代 audit 对 relation label 准确性逐对抽查；本轮 positive rerun 出现 `controversies=0`，是否满足主题层语义预期仍需 audit 裁决。

### 6.4 negative-control（未回退）
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 74567890-1234-4234-8234-2234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- DB authoritative 结果：`final_claims=0`、`relations=0`、`clusters=0`、`matrix_rows=0`、`controversies=0`；final report `report_id=57f082d4-c91b-49be-bd5d-aa53b6ae9ba5`，`degraded=true`，`degradation_reason=no_authoritative_final_claims_after_release_gate`。
- 覆盖 PRD：L5 §0.5/§8.2；确认 final gate 与 empty-final negative-control 未回退。
- 未覆盖：不证明正向 relation 语义质量。

## 7. commit 记录
- `5753de4` — `Restore live L2 relation judgement main path`

## 8. 已解决的 blocking issues
- `A4-B3`
  - `ClaimRelationBuildProviderContext.call_l2_json()` 现在有真实消费者且能真实发起 live L2 JSON 调用。
  - provider gateway 默认 route 不再是 `structured-fallback / degraded=true`；正常配置下是 `live-l2-json / degraded=false`。
  - relation rows 不再全量 `decision_source=structured_fallback`；本轮 authoritative positive rerun 中 13/13 relation rows 为 `provider_l2_semantic_judgement`。
  - fallback 仍保留，但已收缩为 route degraded / provider error 的异常路径，并显式留下 degradation trace。

## 9. 未解决的问题
- positive authoritative rerun 现在保持了非空 formal relations，但当前 live L2 judgement 将该样本判为 `REFINE/INDEPENDENT`，导致 `controversies=0`。这不是 diagnosis-v9 指出的唯一 blocker（主路径已恢复且 fallback 不再常态化），但属于 audit 仍应抽查的语义结果面变化。

## 10. 分歧说明
- diagnosis-v9 建议优先修 `provider_gateway + l2_semantic_judgement`，默认不要先改 downstream；本轮执行保持一致，没有优先改 `ReportAssemble`。
- `PRD 未约束此项`：诊断没有规定唯一 provider SDK/HTTP surface。我选择用 repo 已存在的 server-owned L2 凭据走 openai-compatible streamed chat path，并在 semantic judge prompt 中显式绑定 `formal_boundary` prior，以恢复 L2 精判主路径同时维持当前 formal relation 非空。
