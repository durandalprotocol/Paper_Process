# execute-report-v7

## 1. 输入来源
- diagnosis 主计划：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v6.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v6.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v6.md`
- 本轮 blocking issue：`A4-B3 relation/confidence/cluster/matrix/controversy still relies on heuristic semantic judgment and produces invalid agreement/contradiction/controversy formal objects`

## 2. PRD 约束确认
- L0 `index.md` §数据库是唯一正式转递源、§全局数据流：本轮只修 `final_claims/final_evidences/entity_registry -> graph -> relation -> confidence -> cluster -> matrix -> controversy -> final report` 正式链，不用 runs/脚本替代正式对象。
- L3 `PSQL-Schema-Registry.md` §`cross_paper_relations_cross_paper_relation_judgement` / §`confidence_scores_confidence_propagation`：relation 必须写出可传播的 `dimension_comparison`；confidence 必须依据正式 relation payload 解释传播。
- L5 `acceptance-standards.md` §4.1/§4.3/§4.4：relation 不能再由 shared outcome / token overlap / polarity 启发式直接充当语义判断。
- L5 `acceptance-standards.md` §5.3：confidence 必须能点名 relation id、传播强度、下降原因。
- L5 `acceptance-standards.md` §6.2/§6.3/§6.4/§8.2：matrix/controversy 必须是 relation formal set 的可回链视图，不能再出现 `stance_basis=null` 或假 controversy。
- L6 `ClaimRelationBuild/index.md` §正式传递原则 + L6 `ReportAssemble/index.md` §交付条件：下游视图只能消费当前 relation/confidence active formal set。
- L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务/§质量要求：先过滤明显无关 pair，再做 semantic relation judgement；解释必须可复核。
- L7 `ClaimRelationBuild-confidence-propagation.md` §核心任务：按 edge 权重和 relation 传播，不允许缺失字段落默认主路径。
- L7 `ReportAssemble-comparison-matrix-building.md` §核心任务/§质量要求：每个 matrix cell 必须保留可回链 basis。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/claim_relation_build/cross_paper_relation_judgement.py` | 修改 | 把 relation candidate 与 same-question judgement 改为 authoritative comparable surface + formal basis 强度判定，并写出 `basis_strength/question_fit/overlap_score/basis_evidence` | L5 §4.1/§4.3/§4.4；L7 `ClaimRelationBuild-cross-paper-relation-judgement.md` §核心任务/§质量要求 | 452 | ✅ 安全 |
| `server/stages/claim_relation_build/confidence_propagation.py` | 修改 | 让 confidence 权重真实消费 relation formal payload，并在 explanation 中点名 relation ids、weight、question signature | L3 `PSQL-Schema-Registry.md` §confidence；L5 §5.3；L7 `ClaimRelationBuild-confidence-propagation.md` | 203 | ✅ 安全 |
| `server/stages/report_assemble/comparison_matrix_building.py` | 修改 | 移除 `side_map` 缺省 stance 主路径，改为 relation-path basis 生成 stance，并正式写出 `stance_basis` | L5 §6.2/§8.2；L7 `ReportAssemble-comparison-matrix-building.md` | 203 | ✅ 安全 |
| `server/stages/report_assemble/controversy_report_writing.py` | 修改 | 让 controversy resolution 聚合全部 contradiction relation 的 formal basis，而不是取第一条模板理由 | L5 §6.3/§6.4；L7 `ReportAssemble-controversy-report-writing.md` | 182 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v7.md` | 新增 | 记录本轮正式执行、验证与 audit 复核对象 | L0 `index.md` §数据库是唯一正式转递源；L5 §8.1/§8.2 | 0* | ✅ 安全 |

`*` 本文件行数以最终写入结果为准，不进入程序源码预算风险。

## 4. PRD 对齐说明
- `cross_paper_relation_judgement.py`
  - 对齐要求：L7 规定 relation 必须是 candidate 初筛后再做 semantic judgement；L5 禁止把 shared outcome/token overlap 当正式语义裁决。
  - 实现方式：本轮把 `relation_authority_included=false` 的 recommendation/population-profile triage claim 从 authoritative denominator 排除；只对 `authoritative_pair + comparable_surface + explicit_same_question + non-generic question_signature` 的 pair 进入 formal relation；`dimension_comparison` 现在显式写 `basis_strength/question_fit/overlap_score/basis_evidence/left_authority/right_authority`。
  - 结果：错误 relation `88508a72-...`、`c4bd44e5-...` 已不再生成。

- `confidence_propagation.py`
  - 对齐要求：L3/L7 要求 confidence 真实消费 relation formal payload，而不是缺失字段默认权重。
  - 实现方式：`_relation_weight()` 改为使用 `overlap_score + basis_strength + question_fit` 计算语义传播强度；`score_explanation` 明确输出 relation id、weight、question signature。

- `comparison_matrix_building.py`
  - 对齐要求：L7 要求 matrix cell 必须能回链到 claim mapping；L5 禁止 null basis。
  - 实现方式：每个 paper × cluster row 都写 `stance_basis`，其中包含 `anchor_claim_id / claim_paths / relation_ids / path_claim_ids`；无 member claim 时也写出 `basis_type=no_member_claim_for_paper`，不再返回 null。

- `controversy_report_writing.py`
  - 对齐要求：L7/L5 要求 controversy 必须建立在真实 contradiction group 上，resolution 需要给出可审查差异。
  - 实现方式：resolution 改为聚合全部 contradiction relation 的 `semantic_anchor + basis_evidence + difference_reasons`；当本轮 positive run 已不存在真实 contradiction group 时，正式 controversy 对象计数为 0，而不是继续保留假 controversy。

## 5. 文件结构确认
- 本轮代码改动全部位于 L4 允许的 `server/stages/...` 层，未新增兼容层、测试层或非法目录。
- 被修改源码文件均远低于 1000 行硬上限；最大文件 `cross_paper_relation_judgement.py` 为 452 行。

## 6. 验证结果

### 6.1 语法/装配验证
- 命令：`python -m compileall server scripts`
- 结果：通过。
- 覆盖：本轮 relation/confidence/report 代码可被真实解释执行。
- 未覆盖：不证明 formal 语义正确性，仍需 DB run 验证。

### 6.2 negative-control verification
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 54567890-1234-4234-8234-1234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键输出：`matched_papers=10`；`final_claims_semantic_deduplication=0`；`cross_paper_relations_cross_paper_relation_judgement=0`；`claim_clusters_claim_cluster_building=0`；`comparison_matrix_comparison_matrix_building=0`；`controversy_reports_controversy_report_writing=0`。
- 覆盖 PRD：L5 §0.5/§8.2；证明 abstract-only gate 未放宽，A4-B2 已关闭项未回退。
- 未覆盖：不提供非空 relation 正向语义验证。

### 6.3 authoritative positive verification
- 命令：`python scripts/rebuild_relation_report_validation.py --source-run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --target-run-id 74567890-1234-4234-8234-1234567890ab`
- 关键输出：`paper_count=5`；`final_claims=17`；`relations=2`；`confidence_scores=17`；`clusters=15`；`matrix_rows=75`；`controversies=0`。
- 关键 formal 结果：
  - 旧错误 relation `88508a72-2bdc-415b-bf1b-48dd670870fb`：0 行。
  - 旧错误 relation `c4bd44e5-fd43-41c8-90a0-ecb24e76c5d6`：0 行。
  - 旧错误 cluster `485bae4c-e5da-4381-8022-bf54e42c09cc`：0 行。
  - 新 authoritative relation ids：`8e150301-0bd5-44b0-ad5d-340734f44d72`、`c3ed0fea-4b60-43c8-892a-956a8eb0cc99`。
  - 新 consensus cluster id：`d4031c34-4f97-4012-8927-75fe2857a28b`。
  - 该 cluster 的 matrix rows 具备非空 `stance_basis`，例如：`775db46a-e41d-47e2-a036-29606841e12d`、`d3f87470-d5ba-4124-9b97-c02770ebfd3a`。
  - target claim `d93e9a5b-ccfd-4beb-bb50-9990b9176da3:final:003` 的 confidence row `10fe6400-a652-4e11-bcee-34e36e42763a` 已在 `score_explanation` 中点名 relation ids、weights、question signatures。
- 覆盖 PRD：L5 §4.1/§4.3/§4.4/§5.3/§6.2/§8.2；L7 relation/confidence/matrix 模块要求。
- 未覆盖：当前 topic 本身仍是 abstract-only，所以上述 positive run 证明的是 formal 实现链，不是当前 topic 的最终研究结论。

## 7. commit 记录
- `0423a61` — `Rebuild A4-B3 relation semantics for formal report chain`

## 8. 已解决的 blocking issues
- `A4-B3`
  - 已修主根因：relation 不再把 triage reviewable recommendation / population-profile claim 混入 authoritative denominator，也不再仅靠 shared outcome / token overlap 判同题。
  - 已修下游症状：confidence 已消费正式 relation payload；matrix 已具备非空 `stance_basis`；旧假 controversy cluster/object 已消失。

## 9. 未解决的问题
- 当前中文 topic run 仍是 `abstract_only` 数据面，因此只能继续作为 negative control，不能直接产出 non-empty authoritative final。
- 本轮 positive run 中真实 controversy 为 0；若 audit 需要检查 controversy 写作路径，只能检查“旧假 controversy 已消失”，不能检查新的 controversy narrative 内容。

## 10. 分歧说明
- diagnosis-v6 允许把现有 `relation_authority_* / relation_semantics` 当作代码证据支持 candidate 初筛，但不能绕过 PRD。
- 本轮实现选择：仅把这些字段用于 authoritative denominator 与 comparable-surface 过滤，真正 relation label 仍由 formal overlap basis、direction、design/evidence/population/intervention 差异共同决定。
- 这样做的理由：它符合 L7 “candidate pair generation -> semantic relation judgment”的两段式要求，同时避免再把 triage claim 混入正式 relation denominator。
