# execute-report-v32

## 1. 输入来源
- diagnosis-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v31.md`
- audit-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v31.md`
- execute-report：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v31.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户要求：继续执行；目标仍是 query `2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理` 的 true `full_acceptance` authoritative run。

## 2. PRD 约束确认
- L0 `index.md:21-24,103-124`：数据库是唯一正式转递源；模型失败只能显式 `failed/blocked/provider_unavailable/incomplete`，不得伪造成功。
- L1 `shared-semantics.md:40-46,123-128`：失败标记只能表达失败；不得把 blocked/context 伪装成正式成功链路。
- L4 `static-file-tree.md:28-31,217-220`：provider 调用留在 `server/stages/structured_preprocess/`；`pipeline.py` 只做 run 级衔接与 blocked 判断。
- L6 `StructuredPreprocess/index.md:48-58`：只有 text/table/image 三路真实入库后，`fused_chunks_chunk_fusion` 才能成为 `FinalClaimExtract` 正式输入。
- L7 `StructuredPreprocess-text-cleaning.md:106-110`：L1 失败 node 不得写成成功 clean text。
- L7 `StructuredPreprocess-chunk-fusion.md:107-110,119-125`：缺一路时只能显式保留缺口；`fused_chunks_chunk_fusion` 必须是单一正式主入口。
- L5 `acceptance-standards.md:311-321`：异常与缺口不能被静默吞掉；风险标记不能替代阻断。
- diagnosis-v31 `fix_order`：先做 group_1（去掉 run-level 单次 probe 放大量），再做 group_2（缩小 `/responses` 解析疑点）；只有 same-chain 真触达下游后才允许验证/修改 review/dedup/relation/report。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/structured_preprocess/provider_gateway.py` | 修改 | 将 L1 eager live probe 改为可选诊断开关；补充 `/responses` 输出提取兼容面与 payload 形态失败摘要 | L4 `static-file-tree.md:28-31,217-220`；L6 `StructuredPreprocess/index.md:53-58`；L5 `acceptance-standards.md:311-321` | 927 | ⚠️ 接近预算 |
| `server/orchestrator/pipeline.py` | 修改 | 显式关闭 run-level eager probe，保留 blocker fail-close 语义 | L4 `static-file-tree.md:217-220`；L1 `shared-semantics.md:40-46` | 712 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v32.md` | 新增 | 记录本轮代码修改、真实验证、fresh rerun 与 blocker 收敛情况 | execute 输出要求；diagnosis-v31 `execute_plan` | 140 | ✅ 安全 |

## 4. PRD 对齐说明
- `provider_gateway.py`：把 `build_structured_preprocess_provider_context()` 中的 eager probe 改成默认不执行，仅保留为显式诊断开关，满足 diagnosis-v31 group_1 对“不要把单次 run-level probe 当整轮 admission gate”的要求；实际 per-paper 失败仍在 `TextCleaning`/`consumer` 中显式落成 blocked，符合 L1/L5 的 fail-closed 语义。
- `provider_gateway.py`：`_extract_response_text()` 继续只在拿到真实文本时才返回成功；对 `output[*].content[*].text` 一类已证实 schema 补兼容，对 `output=[]` 仍抛错，并带 `payload_shape(...)` 摘要，符合 L0/L5“不发明成功、异常不能被吞掉”的要求。
- `pipeline.py`：未删除 `structured_blockers` 后的 fail-close；仅显式声明 `probe_l1_route=False`，因此仍符合 L0/L1/L5 对 blocked 语义的要求。A31-B2/A31-B3 仍未抢修下游代码。
- PRD 未约束 provider SLA、run-level preflight 粒度、或 `/responses` 具体 schema；本轮实现选择是“缩小 repo-owned 放大量与解析歧义，但不弱化 gate”，理由是这正是 diagnosis-v31 group_1/group_2 指向的 repo-owned 控制面问题。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 `去掉 run-level 单次 probe 对整轮 phase1 的放大量，但保持 PRD 要求的 fail-closed 语义` | 把 eager live probe 从 “整轮 run admission gate” 改成 “诊断/提示信息” | ✅ 已落地 | `provider_gateway.py` 给 `build_structured_preprocess_provider_context()` 增加 `probe_l1_route=False` 默认值；`pipeline.py` 显式以 `probe_l1_route=False` 构建 context | - |
| group_1 `去掉 run-level 单次 probe 对整轮 phase1 的放大量，但保持 PRD 要求的 fail-closed 语义` | 或至少改成不会因为一次 probe 翻车就让所有 paper 在任何实际 L1 调用前全 blocked | ✅ 已落地 | fresh run `7435c5ab-50cd-4f4c-8328-ba9aafb96cc6` 中 `structured-blockers.json` 仅剩 3 个 paper blocker，且 `provider_route.available=true`、失败来自真实 request-mode 调用，不再是 10/10 `live_probe_failed` 前置拦截 | - |
| group_1 `去掉 run-level 单次 probe 对整轮 phase1 的放大量，但保持 PRD 要求的 fail-closed 语义` | 保留 paper 级真实失败记录；若实际 per-paper 调用失败，仍必须显式 blocked，不得伪造成功 | ✅ 已落地 | 未改 `consumer.py` fail-close；fresh run `structured-blockers.json` 与 `final_report.txt` 仍显式记录 3 篇 paper 的 provider failure | - |
| group_2 `缩小 openai-compatible /responses 解析疑点：兼容可证明的文本 schema，并在无文本时记录 payload 形态而不是模糊失败` | 检查 `_extract_response_text()` 是否遗漏当前 provider 的实际文本字段；若存在已证实 schema，则补兼容 | ✅ 已落地 | `provider_gateway.py` 新增对 `output[*].content[*].text` / 嵌套 `text` 的提取 | - |
| group_2 `缩小 openai-compatible /responses 解析疑点：兼容可证明的文本 schema，并在无文本时记录 payload 形态而不是模糊失败` | 若 payload 仍无文本，则保留失败，但把 payload 形态摘要写入 failure reason/debug | ✅ 已落地 | `provider_gateway.py` 新增 `_summarize_response_payload_shape()`；fresh blocker reason 已出现 `payload_shape(status=completed, output_len=0, choices_len=0)` | - |
| group_3 `在 phase1 真正可复跑后，关闭 ReviewApplication / SemanticDeduplication 的 same-chain 证据缺口` | 前提是 group_1 后 fresh rerun 已真实进入 FinalClaimExtract；只有真实触达后暴露下游代码缺陷，才修改 review/dedup | ⚠️ 部分落地 | 已执行 fresh rerun 并核查 `review_results/final_release_checks/final_claims` 仍为 0；未改下游代码 | `pipeline.py` 仍按 PRD 在 3 个 `structured_blockers` 存在时 fail-close；same-chain 未真实触达 review/dedup |
| group_4 `在 same-chain final set 恢复后，关闭 relations / controversies / final report 的 authoritative 交付缺口` | 只有 group_3 后已形成 authoritative final set 时，才核对/修改 relation/report | ⚠️ 部分落地 | 已执行 fresh rerun 并核查 relations/clusters/controversies/report 仍未形成 authoritative deliverable；未改下游代码 | 上游 `final_claims_semantic_deduplication=0`，按 diagnosis-v31 和 PRD 不允许抢修 relation/report |

what_not_to_do 对账：
- `不要删除 fail-closed` -> ✅ 未违反
- `不要在 provider 真实失败时伪造 clean_texts/fused_chunks` -> ✅ 未违反
- `不要把 structured_blockers 清空来强行放行下游` -> ✅ 未违反
- `不要把空 output=[]、无文本 payload 当成功` -> ✅ 未违反
- `不要修改 downstream review/dedup/relation/report code unless fresh same-chain rerun actually reaches those stages` -> ✅ 未违反

## 6. 文件结构确认
- `server/stages/structured_preprocess/provider_gateway.py`：927 行，⚠️ 接近 L4 主动拆分提醒线，但未超 1000 行硬上限；本轮未新增目录/兼容层。
- `server/orchestrator/pipeline.py`：712 行，✅ 安全。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v32.md`：140 行，✅ 安全。

## 7. 验证结果
1. `python -m py_compile server/stages/structured_preprocess/provider_gateway.py server/orchestrator/pipeline.py server/stages/structured_preprocess/consumer.py`
   - 结果：通过。
   - 覆盖：本轮代码改动的语法正确性。
   - 未覆盖：不覆盖 provider 真实行为。
2. `python - <<'PY' ... _extract_response_text(...) ... PY`
   - 关键输出：
     - `output_text OK {"probe":"ok"}`
     - `choices_message_content OK {"probe":"ok"}`
     - `responses_output_content_text OK {"probe":"ok"}`
     - `responses_empty_output ERR Unable to extract text from provider payload. payload_shape(status=completed, output_len=0, choices_len=0)`
   - 覆盖：diagnosis-v31 group_2 acceptance_checklist 第 1/2 条；证明 repo 兼容已证实 schema，且无文本 payload 仍显式失败。
   - 未覆盖：不证明 provider 线上一定持续返回该成功 schema。
3. `python - <<'PY' ... build_structured_preprocess_provider_context(); ctx.call_l1_json(...) ... PY`
   - 关键输出：`route_summary ... available=True ... request_mode='chat.completions'`；随后 `call_ok {'probe': 'ok'} {'request_mode': 'chat.completions', 'attempted_request_modes': ['chat.completions', 'responses']}`。
   - 覆盖：group_1 后 run 级 context 不再因 preflight 直接翻成 unavailable；真实 L1 最小调用可成功。
   - 未覆盖：不证明 10 篇 paper 全部稳定成功。
4. `python - <<'PY' ... _post_json(... '/responses' ...) ... PY`
   - 关键输出：真实 `/responses` 返回 `status='completed'`, `model='gpt-5.4-mini-2026-03-17'`, `output=[]`。
   - 覆盖：group_2 acceptance_checklist 第 2/3 条；证明当前外部 provider 仍会返回不可消费空 payload，repo 现在会把形态写进失败信息。
   - 未覆盖：不证明 provider 何时恢复非空 output。
5. `python scripts/run_authoritative_topic_acceptance.py --source-run-id 0d6165cf-d8c2-4340-871c-f623b8d387f2 --target-run-id 7435c5ab-50cd-4f4c-8328-ba9aafb96cc6 --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --mode full_acceptance`
   - 关键输出：fresh authoritative run 已真实执行；summary 显示全链 authoritative run；`structured-blockers.json` 仅 3 个 blocker，不再是 10/10 同形 `live_probe_failed`。
   - 覆盖：group_1 acceptance_checklist 第 1/3 条；也为 group_3/group_4 提供前提核查证据。
   - 未覆盖：由于 `structured_blockers` 仍非空，未触达 review/dedup/relation/report same-chain 正式执行。
6. `python - <<'PY' ... PostgresStructuredPreprocessRepository().count_rows_by_table(run_id); PostgresAnalysisRepository().count_rows_by_table(run_id) ... PY`
   - 关键输出：fresh run `7435c5ab-50cd-4f4c-8328-ba9aafb96cc6` 的 `clean_texts_text_cleaning=176`、`clean_tables_table_structuring=4`、`clean_images_image_understanding=6`、`fused_chunks_chunk_fusion=20`、`cross_source_flags_cross_source_validation=30`；analysis 下游正式表仍为 0，仅 `final_reports_final_report_assembly=1` blocked report。
   - 覆盖：L3 对正式表真实落库验证；证明 phase1 recovery 已可复现，但下游 same-chain authoritative deliverable 仍不存在。
   - 未覆盖：不覆盖 final claim 内容质量，因为 same-chain final set 仍未形成。

## 8. 链路回归结论
- group_1 / `build_structured_preprocess_provider_context -> StructuredPreprocessConsumer.run -> TextCleaning/TableStructuring/ImageUnderstanding -> ChunkFusion`
  - `build_structured_preprocess_provider_context`：✅ 通过；route summary 保持 `available=true`，不再被 eager probe 预先打成 unavailable。
  - paper 级真实执行：✅ 通过；fresh run 已形成 `clean_texts=176`、`fused_chunks=20`、`cross_source_flags=30`。
  - blocker 保留：✅ 通过；仍有 3 篇 paper 在真实 request-mode 调用后被显式记录为 provider failure。
  - 收敛判定：✅ group_1 收敛，A31-B1 中“fresh rerun 10/10 probe-blocked、phase1 recovery 不可复现”的 repo-owned 放大量已消失。
- group_2 / `responses payload -> _extract_response_text -> blocker diagnostics`
  - schema 提取：✅ 通过；对 `output_text`、`choices[*].message.content`、`output[*].content[*].text` 均可提取。
  - 空 payload 失败：✅ 通过；`output=[]` 仍失败且写出 `payload_shape(...)`。
  - 外部结论：⚠️ 未完全收敛到 full success；真实 `/responses` 仍可能返回空 output，属外部 provider payload 不可消费，而非 repo 仍只会模糊失败。
- group_3 / `fused_chunks_chunk_fusion -> FinalClaimExtract -> ReviewApplication -> SemanticDeduplication`
  - 上游输入：✅ 有 same-chain `fused_chunks_chunk_fusion=20`。
  - orchestrator gate：❌ 未通过；`pipeline.py` 仍按 PRD 在 3 个 `structured_blockers` 存在时 fail-close。
  - `review_results/final_release_checks/final_claims`：❌ 全为 0。
  - 收敛判定：❌ 未收敛；未暴露新的 repo-owned review/dedup 代码缺陷证据。
- group_4 / `final_claims -> ClaimRelationBuild -> ReportAssemble`
  - `final_claims_semantic_deduplication`：❌ 0。
  - `cross_paper_relations / claim_clusters / controversy_reports`：❌ 0。
  - `final_report.txt`：❌ 仍为 blocked placeholder。
  - 收敛判定：❌ 未收敛；A31-B3 继续存在。

## 9. acceptance_checklist 对账

| group | check 原文 | 验证状态 | 验证证据 | 未通过原因 |
|---|---|---|---|---|
| group_1 | fresh rerun 中即使 preflight 仍不稳定，也不再因为单次 run-level probe 直接把 10/10 papers 在进入任何实际 `TextCleaning/TableStructuring/ImageUnderstanding` 调用前全部判成同形 `live_probe_failed`。 | ✅ 通过 | fresh run `7435c5ab-50cd-4f4c-8328-ba9aafb96cc6` 的 `structured-blockers.json` 仅 3 个 blocker，且 `provider_route.available=true`；失败原因来自实际 `chat.completions/responses` 调用，不再有 run-level `live_probe_failed` | - |
| group_1 | fresh rerun 能在同一链路上形成非 0 `clean_texts_text_cleaning` 或 `fused_chunks_chunk_fusion`，且这些对象来自真实 paper 级执行，不是旧 run 复用伪装。 | ✅ 通过 | DB 计数：`clean_texts_text_cleaning=176`、`fused_chunks_chunk_fusion=20`；同一 run 的 `structured-blockers.json` 和 summary 均为 `7435c5ab-50cd-4f4c-8328-ba9aafb96cc6` | - |
| group_1 | 若某些 paper 实际失败，失败原因仍被显式保留在 `structured-blockers.json` / blocked report 中，而没有被吞掉。 | ✅ 通过 | `structured-blockers.json` 记录 3 个 paper blocker；`final_report.txt` 仍 `report_status: blocked` 且保留 failure_reason | - |
| group_2 | 对代表性 payload，`_extract_response_text()` 能提取 `output_text`、`choices[*].message.content`、以及 execute 证明存在的 provider 有效文本字段；对无文本 payload 仍明确失败。 | ✅ 通过 | 直接调用 `_extract_response_text()` 的 4 组样例输出见 §7.2 | - |
| group_2 | 当 `/responses` 仍无可消费文本时，failure reason/debug 至少包含 payload 形态摘要，而不是只有笼统 `Unable to extract text from provider payload.`。 | ✅ 通过 | fresh run `structured-blockers.json:6,27` 已包含 `payload_shape(status=completed, output_len=0, choices_len=0)` | - |
| group_2 | 若真实 provider 仍返回空/无文本 payload，execute-report 必须把该结论明确写成外部 provider payload 不可消费，而不是宣称 parser 已修好即可放行。 | ✅ 通过 | 本报告 §4/§7/§8 明确区分“repo 兼容面已补”与“provider 仍返回空 output” | - |
| group_3 | fresh same-chain authoritative run 中 `review_results_review_application`、`final_release_checks_review_application`、`final_claims_semantic_deduplication` 均大于 0。 | ❌ 未通过 | DB 计数与 summary 均显示三表为 0 | `pipeline.py` 仍因 3 个 `structured_blockers` 按 PRD fail-close |
| group_3 | 每条 `final_claims_semantic_deduplication` 都可反查到 `final_release_checks_review_application.ready_for_final=true` 且 mandatory checks passed。 | ❌ 未通过 | 无可抽查 row；`final_claims_semantic_deduplication=0` | same-chain final set 未形成 |
| group_3 | 若 fresh run 已触达 review/dedup 但仍有 blocker，execute-report 必须按 execute 文档 §5.7 逐条对账 diagnosis acceptance_checklist。 | ✅ 通过 | 本报告已逐条对账；同时明确本轮并未真实触达 review/dedup | - |
| group_4 | fresh same-chain authoritative run 至少形成 1 条 `cross_paper_relations_cross_paper_relation_judgement`、1 条 `claim_clusters_claim_cluster_building`、1 条 `controversy_reports_controversy_report_writing`。 | ❌ 未通过 | summary/DB：relations=0、clusters=0、controversies=0 | 上游 authoritative final set 仍不存在 |
| group_4 | `final_reports_final_report_assembly` 不再只是 provider-failure blocked placeholder，而是与 final claims / relations / controversies 同步的 same-chain 正式交付。 | ❌ 未通过 | `runs/7435c5ab-50cd-4f4c-8328-ba9aafb96cc6/reports/final_report.txt` 仍 `report_status: blocked` | 上游 structured blockers 未清零 |
| group_4 | 最终报告中的至少 1 组核心争议可回链到 `cross_paper_relations_cross_paper_relation_judgement` 与 `final_evidences_semantic_deduplication`。 | ❌ 未通过 | 无可抽查 controversy；relations/final evidences 均为 0 | same-chain controversy 输出未形成 |

## 10. commit 记录
- 待本报告写入后提交 1 个自然边界 commit：structured-preprocess control-plane + response telemetry。

## 11. 已解决的 blocking issues
- `A31-B1`：已解决 repo-owned 子问题。fresh rerun 不再被单次 run-level eager probe 放大成 10/10 `live_probe_failed`，且 phase1 正式对象已再次真实落库（`clean_texts=176`、`fused_chunks=20`）。
- diagnosis-v31 `INDEPENDENT_1 / SUB-A31-B1-3`：已解决 repo-owned 解析/telemetry 子问题。空 `/responses` payload 不再只给模糊错误，而会附带 payload 形态摘要。

## 12. 未解决的问题
- `A31-B2`：仍未解决。`pipeline.py` 的 fail-close 语义按 PRD 保留，因此在 3 个 `structured_blockers` 仍存在时，same-chain `ReviewApplication / SemanticDeduplication` 继续未触达。
- `A31-B3`：仍未解决。`final_claims / relations / clusters / controversies` 继续为 0，`final_report.txt` 仍是 blocked placeholder。
- 外部 provider 稳定性仍未收敛：同一路由现在可成功完成最小 L1 调用，但 full_acceptance fresh rerun 仍有 3 篇 paper 在真实 request-mode 调用时失败；其中 `/responses` 仍可能返回 `status=completed, output=[]` 的不可消费 payload。
- 工作树仍存在大量运行态变更（`paper-assets/**`、`.cache/`、`.codex`）；这些不是本轮 commit 内容。

## 13. 分歧说明
- 与 diagnosis-v31 无分歧。本轮严格先执行 group_1/group_2；在 fresh rerun 仍有 `structured_blockers` 时，没有提前修改 review/dedup/relation/report。
