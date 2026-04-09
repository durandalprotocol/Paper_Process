# Card v2 — All-LLM v2/v3 Replan (draft)

## 0. 卡片元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| phase | `feature_plan_draft` |
| mode | `draft` |
| card_dir | `docs/cards/2026-03-30-all-llm-v2-v3-replan` |
| card_path | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v2.md` |
| previous_card | `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v1.md` |
| architecture_selected | `true` |
| selected_option | `Option M2 — Staged hybrid migration to DB-first all-LLM architecture` |
| implementation_state | `draft only; no business code changes implemented yet` |
| PLAN_LOCKED | `false` |
| control_plane_note | `current-phase.json 仍为 plan_locked=false；本卡结论仅表示 draft 产物已达到 plan_locked review 输入完整度，是否推进由主 agent 审核决定` |

## 1. 上游 authority 与 continuity

### 1.1 Binding authorities

1. `human_input_doc/20260328-quality_/architecturePRD-v2.md`
2. `human_input_doc/20260328-quality_/20260328-quality-v3.md`
3. `human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`
4. `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`

### 1.2 当前 draft 的连续性来源（禁止 repo-wide rescan）

本 draft 严格建立在当前 `card_dir` 已有正式产物之上，而不是重新做全仓扫描：

- `architecture-scan-v1.md`
- `architecture-review-v1.md`
- `card-v1.md`
- `prd-alignment-review-v3.md`
- `optimality-review-v3.md`
- `artifacts/repo-map.json`
- `artifacts/dependency-map.json`
- `artifacts/affected-files.json`
- `artifacts/prd-audit-result.json`

### 1.3 当前 draft 的诚实边界

1. 本卡是正式 **draft plan**，不是 execute 结果。
2. 本卡不声称 PostgreSQL / pgvector / FinalClaims / final_output 已存在。
3. 本卡只声明：**Option M2 的迁移顺序、验证目标、Git 管理、cutover 约束、replay 输入与 formal-test 边界已经被正式化**。

## 2. Feature 目标与范围

### 2.1 一句话目标

把当前 file-first `phase0/1/2/3` 仓库，按 `Option M2` 规划为 **PostgreSQL SoT + pgvector + Phase0/1A/1B/1C/1D/2/3 的 staged hybrid migration**，最终产出可接受 `quality-v3` 正式验收的 `FinalClaims / Evidences / Entities / cross-paper relations / comparison matrix / controversy report / review_report / final_output`。

### 2.2 本轮 scope in

- docs / authority reset 与 cutover 约束
- DB foundation / migrations / repositories / snapshot inversion
- pgvector / vector repo / ANN layer
- Phase0 DB-first decomposition
- Phase1A / 1B / 1C / 1D staged migration
- Phase2 final-claim graph migration
- Phase3 review_report / final_output migration
- runner / resume / cutover strategy
- transitional dual-write / file snapshot policy
- replay build 所需输入、validation targets、Git 提交分组 / 回退策略

### 2.3 本轮 scope out

- 任何业务代码实现
- 任何 schema / migration 实际落地
- 任何 PostgreSQL / pgvector 真实运行成功结论
- 任何 replay build 产物
- 任何 formal test 通过结论

## 3. 对齐 PRD（对齐 PRD）

| PRD / authority 要求 | 当前 draft 约束 |
|---|---|
| `architecturePRD-v2` 要求 Phase0 → 1A → 1B → 1C → 1D → 2 → 3 | 迁移顺序显式按该链路拆解，不再允许只保留单一 `phase1/extraction.json` |
| `StorgePRD-v1` 要求 PostgreSQL 是 SoT，JSON 只是 DB snapshot | 先落 DB foundation，再做 runner/resume cutover；所有 snapshot 政策均以 `DB commit -> SELECT -> dump` 为准 |
| `StorgePRD-v1` 要求 pgvector/ANN 与 DB 同库 | vector substrate 作为 Phase1B / 1D 与 Phase2 输入的先决条件，不允许假 ANN 替代 |
| `quality-v3` 要求 FinalClaims / Evidences / Entities / cross-paper / review_report / final_output | Phase1D、Phase2、Phase3 迁移均以这些正式结果面为目标，而不是旧 extraction/graph/report 兼容层 |
| human acceptance contract 禁止继续把 runs/JSON 当 SoT | 仅允许 transitional dual-write 用于 cutover 期间的快照校核；最终业务权威只能在 PostgreSQL |

结论：本 draft 不是“把旧 pipeline 补到能跑”，而是围绕三份 authority + human acceptance contract 输出 **DB-first 全 LLM 架构的正式迁移计划**。

## 4. 当前阶段最优实现（最优实现）

### 4.1 结论

当前阶段最优实现仍然是：

**`Option M2 — Staged hybrid migration to DB-first all-LLM architecture`**

### 4.2 为什么是最优实现

1. 它完整承认架构 delta：SoT、phase boundaries、ANN substrate、FinalClaims、review_report、final_output 都已经改变。
2. 它避免 `M1` 的 file-first 补丁债务：如果继续让 JSON/runs 维持业务主权威，会直接违背 `StorgePRD-v1` 与 human acceptance hard gates。
3. 它避免 `M3` 的 clean-slate 过度破坏：现有 CLI、logs、validators、真实 corpus、cards/workflow discipline 仍有复用价值。
4. 它允许 execute 期按小组提交，但目标仍是完整 architecture cutover，而不是长期保留双主权威。

### 4.3 明确拒绝的次优方案

- **拒绝 M1：** 在当前文件产物链上叠加 ANN / review / final outputs。原因：SoT 与 snapshot 角色仍然错误。
- **拒绝伪 clean-slate：** 另起新仓或大规模平移目录而不复用当前 operator shell。原因：迁移风险高且不必要。
- **拒绝长期 dual-write：** dual-write 只允许作为 cutover 期间短期校核策略，不可成为目标架构。

## 5. 文档优先级表

| 项目 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| README.md 更新计划 | P0 | 已完成 | 已明确需要从旧 file-first authority 重置到 DB-first all-LLM runtime |
| AGENTS.md 更新计划 | P0 | 已完成 | 当前 workflow / phase / replay / execute / test discipline 已与本 draft 对齐 |
| ENVIRONMENT.md 更新计划 | P0 | 已完成 | 已明确 DB / pgvector / snapshot / real-source 边界需要在 execute 中落地 |
| docs/* 更新计划 | P0 | 已完成 | `index/module-dependencies/domain-models/contracts/validation/workflows` 均已入迁移计划 |
| Schema 更新计划 | P1 | 已完成 | 已明确新增/替换 final-claim, review-report, final-output, run-manifest 与 snapshot contracts |
| 代码修改计划 | P1 | 已完成 | 已切分为 DB foundation、runner、Phase0、1A~1D、2、3 与 validators |
| 真实命令测试计划 | P1 | 已完成 | 已区分 execute-scope regression 与 formal-test-only real proofs |
| Replay 构建输入计划 | P1 | 已完成 | 已写入 validation targets 与本卡 §9 |

## 6. 迁移 sequencing（Option M2）

### 6.1 Stage A — docs / authority reset 与 cutover 约束

**目标：** 先把 repo-level authority 从旧 file-first canonical chain 切换到新 authority stack，避免 execute 期间继续引用旧 README/docs 作为错误规范。

执行要求：

1. `README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/contracts.md`、`docs/validation.md`、`docs/workflows.md` 必须先更新为 DB-first + 1A/1B/1C/1D + FinalClaims/final_output 视角。
2. docs 必须显式写明：`runs/` 是 snapshot，不是业务主权威。
3. docs 必须显式写明：replay 只服务 execute 高频回归，formal test 必须使用非 replay 真实数据。
4. docs cutover 完成前，不允许在 execute 报告中声称架构已经正式采用。

### 6.2 Stage B — DB foundation / migrations / repositories / snapshot inversion

**目标：** 落 `meta / phase0 / phase1 / vectors / phase2 / phase3` schema，建立 PostgreSQL SoT。

执行顺序：

1. migration skeleton：schema、enum、基础索引、`meta.runs/meta.papers/run_papers`。
2. repository substrate：`connection.py`、`meta_repo.py`、`phase0_repo.py`、`phase1_repo.py`、`vector_repo.py`、`phase2_repo.py`、`phase3_repo.py`。
3. snapshot inversion：新增统一 `snapshot.py`，所有 JSON 输出改为 **读 DB 后投影**。
4. `run_manifest.py` 从主权威降级为 summary / snapshot metadata，保留调试价值但不再驱动业务真相。

cutover 约束：

- 在此阶段完成前，不允许宣布任何 phase 已 DB-first。
- execute 阶段允许短期保留文件快照写出，但只能来自 DB snapshot。

### 6.3 Stage C — runner / resume / cutover strategy

**目标：** 在 DB foundation 之后尽早让 runner 改由 DB progress 驱动，使后续 Phase0/1A/1B/1C/1D/2/3 的迁移都建立在单一 SoT 控制面之上。

执行顺序：

1. 新 runner/orchestrator 先接管 `run_id` 创建与恢复。
2. 所有 phase status 由 DB 记录，采用 deterministic IDs + `ON CONFLICT DO UPDATE`。
3. 每 phase 完成后统一 snapshot。
4. 只有 DB 记录 `done` 才算完成；文件 snapshot 不得单独构成完成依据。

cutover 约束：

- 这是 **早期基座切换**，不是最终收尾动作。
- 从本阶段开始，后续 phase cutover 都必须挂在 DB-progress runner 之下逐步接管。
- transitional dual-write 若存在，也必须在此 runner 语义下执行 `write DB -> snapshot JSON`，不得反向依赖旧 file-first runner。

### 6.4 Stage D — pgvector / vector repo / ANN layer

**目标：** 为 Phase1B 聚类召回与 Phase1D Top5 review recall 提供统一持久化 ANN substrate。

执行顺序：

1. 启用 pgvector 扩展，建立 `claim_embeddings/chunk_embeddings/table_embeddings/image_embeddings`。
2. 建 `unified_view` 或等效查询层，用于 Top10 / Top5 混合召回。
3. `vector_repo` 统一负责 embedding 写入、ANN 查询、run_id 隔离。
4. 所有 ANN 只能走 DB-backed repo，不允许单独内存索引作为正式路径。

cutover 约束：

- Phase1B / 1D / Phase2 相关 execute 验证，必须建立在真实 pgvector 上。
- 未接入真实 pgvector 前，相关内容只能停留在 blocked 状态，不能被 replay 或 mock 冒充。

### 6.5 Stage E — Phase0 DB-first decomposition

**目标：** 把当前 `text.json/visuals.json/prepared.md` file-first 产物拆为 authority 要求的 `0A/0B/0C/0D/0E` DB-first surfaces。

执行顺序：

1. 0A：`text_blocks/raw_tables/raw_images/block_index`
2. 0B：`clean_texts`
3. 0C：`clean_images`
4. 0D：`clean_tables`
5. 0E：`fused_chunks`

cutover 约束：

- `prepared.md` 不再是 phase1 主输入 authority。
- 如需 transitional snapshot，可保留 `prepared.md` 仅作 debug projection，但不得再被 phase1 正式读取。

### 6.6 Stage F — Phase1A/1B/1C/1D staged migration

#### Phase1A

- 输入：`phase0.fused_chunks`
- 输出：`phase1.raw_claims`
- 目标：宁多勿漏的 L1 宽口径粗提取

#### Phase1B

- 输入：`raw_claims + fused_chunks + clean_tables + clean_images`
- 输出：`supplement_claims / intra_clusters / cross_clusters / cluster_recalls / coverage_gaps`
- 目标：embedding 编码、聚类、覆盖度分析、ANN Top10 recall

#### Phase1C

- 输入：`cross_clusters + recalls + raw/supplement claims`
- 输出：`merged_claims / evidences / entities`
- 目标：L2 归并精炼到可审阅中间结果

#### Phase1D

- 输入：`merged_claims + evidences + entities + pgvector Top5 recall`
- 输出：`review_results / review_notes / final_claims / final_evidences / final_entities`
- 目标：形成 quality-v3 可验收前提下的 FinalClaims 主体

cutover 约束：

1. `schemas/phase1-extraction.schema.json` 不得再作为唯一 phase1 authority。
2. 旧 `extract_claims/extract_evidence/extract_entities` 只能作为可拆分逻辑参考，不得阻碍 1A~1D 正式建模。
3. 没有 `final_claims + review_notes` 时，不允许声称 quality-v3 的最终论点层已经就绪。

### 6.7 Stage G — Phase2 final-claim graph migration

**目标：** 让 Phase2 消费 `FinalClaims / final_evidences / final_entities / cross_clusters`，而不是旧 `extraction.json`。

执行顺序：

1. 建图：Paper / FinalClaim / Evidence / Entity nodes 与 typed edges。
2. 跨论文精判：对 `SIMILAR` claim 对做 `AGREE / CONTRADICT / REFINE / INDEPENDENT`。
3. 置信度传播：以 final evidence set 与 cross-paper relations 为输入。

cutover 约束：

- 未切到 final-claim graph 前，当前 Phase2 只能视为旧架构诊断资产。
- execute 阶段不允许继续使用 `extraction.json` 作为正式 graph authority。

### 6.8 Stage H — Phase3 review_report / final_output migration

**目标：** 补齐 quality-v3 与 architecturePRD-v2 明确要求的最终输出面。

执行顺序：

1. `claim_clusters`
2. `cluster_details`
3. `comparison_matrix`
4. `controversy_report`
5. `review_report`
6. `final_output`

cutover 约束：

- `phase3/report.py` 不能继续只代表 controversy report。
- 没有 `review_report` 与 `final_output` 时，不允许宣称最终输出层对齐 `quality-v3`。

### 6.9 Stage I — Transitional dual-write / file snapshot policy

允许的 transitional 行为：

1. **dual-write 仅限**：写 DB 后，再从 DB dump JSON snapshot 到 `runs/`。
2. 旧 file artifact 若仍需保留，只能作为人工 diff/debug 资产。
3. 任何“先写文件、再补 DB”的路径都是禁止的。
4. 任何“文件和 DB 并列主权威”的长期状态都是禁止的。

## 7. 触点文件 / 函数 / 文档更新项

### 7.1 核心触点

- Docs：`README.md`、`ENVIRONMENT.md`、`docs/index.md`、`docs/module-dependencies.md`、`docs/domain-models.md`、`docs/contracts.md`、`docs/validation.md`
- Runtime：`paper_claim_graph/cli.py`、`paper_claim_graph/run_manifest.py`、`paper_claim_graph/config.py`、`logs.py`
- DB：`paper_claim_graph/db/*`、`migrations/*`
- Phase0：`paper_claim_graph/phase0/*`
- Phase1：`paper_claim_graph/phase1/*` 与新增 `phase1a/*`、`phase1b/*`、`phase1c/*`、`phase1d/*`
- Phase2：`paper_claim_graph/phase2/*`
- Phase3：`paper_claim_graph/phase3/*`
- Validation：`validators.py`、`schemas/*`

### 7.2 旧函数/合同的降级边界

- `run_manifest.py`：从主权威降级为 summary/snapshot metadata
- `phase1-extraction.schema.json`：从唯一 authority 降级为待替换历史合同
- `prepared.md`：从 phase1 主输入降级为 debug-only snapshot/projection（如保留）

## 8. 执行命令与真实测试命令

### 8.1 当前仓库已存在、可在 execute 中持续复用的真实命令

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
```

### 8.2 execute-scope 最小相关回归命令（在对应改动组完成后执行）

1. docs/validators 相关组：上述三条命令。
2. DB foundation 组：新增非交互 migration/connection 命令后，必须把真实命令写回 execute-report 与 git-management；当前尚未实现，故本卡仅锁定“必须为真实命令，不得用 pytest 占位”。
3. runner / phase / snapshot 组：必须用真实 CLI 入口跑最小 paper 子集；命令名称可在 execute 实现时确定，但必须写回正式产物，且不可用伪命令占位。

### 8.3 formal-test-only 真实命令边界

formal test 阶段必须使用 **非 replay 真实数据**，并围绕真实 PostgreSQL / pgvector / FinalClaims / final_output 产物执行；在这些入口真正存在前，本卡不伪造命令、不伪造通过结论。

## 9. Replay build 输入（供后续 replay_build 使用）

1. **回归目标：** 为 execute 阶段高频验证 DB snapshot 正确性、runner resume 幂等性、Phase0~1D 中间产物结构、Phase2/3 输出结构提供可重复 replay。
2. **真实来源要求：** 只能使用 `paper-assets/*`、真实 PostgreSQL、真实 pgvector、真实 DB snapshot 导出的 run 数据；禁止无来源 mock。
3. **validation target：** 见 `artifacts/validation-targets.json`。
4. **回归边界：** replay 只能证明结构/流程/幂等/快照一致性，不能证明 quality-v3 release gate。
5. **replay 不覆盖项：** FinalClaims 全量完整性、evidence 完备性、entity 归一化正确性、cross-paper 误判/漏判、global no-miss/no-hallucination、release readiness。

## 10. Execute-scope proof vs formal-test-only proof vs blocked-now

| 类型 | 本 draft 允许后续证明的内容 |
|---|---|
| execute-scope proof | migration 文件存在；repository / runner / snapshot 流水线通路打通；真实 PostgreSQL/pgvector 可连通；phase status/resume 幂等；JSON 来自 DB snapshot；最小 real-source run 可生成阶段性结果 |
| formal-test-only proof | quality-v3 的逐条否决制验收；FinalClaims 完整性/真实性/数值精确性；Evidence 完备性；Entity 归一化；跨论文关系误判/漏判；最终 comparison matrix / controversy report / review_report / final_output 真实质量 |
| blocked until PostgreSQL/pgvector/FinalClaims/final_output are real | 任何 release gate 结论；任何“架构已 fully adopted”结论；任何 quality-v3 通过结论；任何 final_output 就绪结论 |

## 11. 验收标准

### 11.1 Draft 完成标准

1. 迁移顺序、cutover 约束、dual-write policy、replay 输入、validation targets、Git 管理全部正式化。
2. 明确对齐 PRD 与最优实现论证。
3. 明确 execute / formal-test / blocked 三类证据边界。
4. 明确声明“尚未实现”。

### 11.2 Execute 前硬门槛

1. 主 agent 审核通过最新 `scope=draft` audit。
2. `artifacts/validation-targets.json` 与本卡一致。
3. `git-management-v1.md` 与本卡一致。
4. replay build 输入、真实来源要求、回归边界明确。

## 12. PLAN_LOCKED 校验

| 校验项 | 结果 |
|---|---|
| scan 产物存在 | 通过 |
| 依赖与影响表存在 | 通过 |
| 架构已选定且 review 已完成 | 通过 |
| 功能目标与范围边界明确 | 通过 |
| README / AGENTS / ENVIRONMENT / docs 更新计划明确 | 通过 |
| Schema / 日志 / 校验计划明确 | 通过 |
| `artifacts/validation-targets.json` 已写入且一致 | 通过 |
| `git-management-v1.md` 已写入且一致 | 通过 |
| `prd-alignment-review-v6.md` 已写入且一致 | 通过 |
| `optimality-review-v6.md` 已写入且一致 | 通过 |
| `artifacts/prd-audit-result.json` 已由最新 draft audit 更新且允许推进 | 通过 |
| replay 构建输入、真实来源要求、回归路径明确 | 通过 |
| 执行命令与真实测试边界明确 | 通过 |
| 文档优先级表 P0 完整 | 通过 |
| 未决策项为 0 | 通过 |

结论：**本卡已经达到 PLAN_LOCKED review 输入完整度；是否正式推进到 `plan_locked`，取决于最新 `scope=draft` audit 与主 agent 审核。**

## 13. 正式产物

- `card-v2.md`
- `artifacts/validation-targets.json`
- `git-management-v1.md`
- `prd-alignment-review-v6.md`
- `optimality-review-v6.md`
- `artifacts/prd-audit-result.json`（由最新 `scope=draft` audit 回写）

## 14. 检查点

- [x] 已读取当前 card 目录既有产物
- [x] 已确认 `architecture_selected=true` 与 `selected_option`
- [x] 已填写文档优先级表，且 P0 完整
- [x] 已创建正式 draft card
- [x] 已写入 `artifacts/validation-targets.json`
- [x] 已写入 `git-management-v1.md`
- [x] 已写入 `prd-alignment-review-v6.md`
- [x] 已写入 `optimality-review-v6.md`
- [x] `artifacts/prd-audit-result.json` 已由最新 `scope=draft` audit 回写确认
- [x] 已输出 PLAN_LOCKED 校验结论（最新 audit 已确认可进入 plan_locked review only）
