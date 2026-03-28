# Replay Plan v1 — PRD Refactor

## 0. 元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| phase | `replay_build` |
| card_dir | `docs/cards/2026-03-28-prd-refactor` |
| locked card | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| validation bridge | `docs/cards/2026-03-28-prd-refactor/artifacts/validation-targets.json` |
| git management | `docs/cards/2026-03-28-prd-refactor/git-management-v1.md` |
| selected option | `Option B — PRD-aligned clean-slate refactor on top of current infra` |
| product authority | `human_input_doc/architecturePRD.md` |
| quality authority | `human_input_doc/20260328-quality_/20260328-quality.md` |
| replay purpose | `execute 期高频快速回归，不替代 formal test` |
| mcp_required | `false` |

## 1. Replay 目标

1. 为 execute 阶段提供**真实来源、可重复、低上下文成本**的快速回归入口。
2. 把 replay 绑定到当前 locked card，而不是绑定到会话记忆。
3. 用真实 `paper-assets` + 真实历史 `runs/logs/manifests` 建立：
   - 单篇 smoke lane；
   - 三篇结构完整性 lane；
   - 五篇 Phase0 并发/图表压力参考 lane；
   - invalid-run / gate-block telemetry 参考 lane。
4. 明确 replay 只能验证“结构回归 / 路径回归 / telemetry 回归”，**不能**替代质量文档中的正式验收与 release gate。

## 2. Replay 设计原则

1. **只用真实来源**：仅使用 `paper-assets/*`、`runs/*`、对应日志/manifest。
2. **不使用 fake mock**：不造假论文、不造假 provider 输出、不把 legacy `claims/claims.json` 当 canonical source。
3. **以输入为主、以旧输出为辅**：
   - canonical replay 输入以真实 `paper-assets` 为主；
   - 历史 `runs/*` 只作为结构/telemetry/裁剪依据，不作为新架构 goldens。
4. **对齐 locked card 的 Group A-F 节奏**：每组改动都有对应 replay check。
5. **形式化边界明确**：所有质量阈值、3-run consistency、医学重点样本、release gate 结论全部留给 non-replay real tests。

## 3. Replay source sets

| source set | 真实来源 | 用途 | 选择原因 | 主要限制 |
|------------|----------|------|----------|----------|
| `single_paper_live_smoke` | `paper-assets/6b096273-6ddd-406f-838d-753be2b99ff0/*` + `runs/0d52e858-37e8-46ca-966a-a3757d6601b9/*` | Group C/D 单篇快速回归 | 该论文有真实 end-to-end 历史 run，覆盖 phase0~3 | 历史输出是旧 chunk-first 架构，不能当新 canonical goldens |
| `three_paper_structural` | `paper-assets/{017e...,047d...,421d...}/*` + `runs/e5aebae5-c803-4535-a878-0d7bbbfb1c77/*` | Group E 三篇结构完整性 replay | 与 `run-all --paper-limit 3` 对齐，且已有真实 3-paper 历史 run | 历史 run 为 degraded path，不是 live acceptance |
| `phase0_five_paper_live_baseline` | `paper-assets/{017e...,047d...,421d...,43f...,6b09...}/*` + `runs/bf503d9a-d102-446d-8297-83fe4fa5e399/*` + `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/*` | Group C Phase0 并发/图表压力参考 | 同一 5-paper 真实批次存在两组 phase0 历史证据 | 只覆盖 phase0，不覆盖 phase1~3 |
| `invalid_run_reference` | `runs/63aba991-68de-444c-ba3e-fdf0fa74671a/*` | Group E/F invalid-run / blocked-after-phase contract | 真实 manifest 明确 `invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=[P1-G06]` | gate code 与旧 phase1 语义绑定，不能直接复用为新质量阈值 |

## 4. 纸面回归语料选择

### 4.1 单篇 live smoke（默认）

| paper_id | DOI | 特征 | 绑定 replay 作用 |
|----------|-----|------|------------------|
| `6b096273-6ddd-406f-838d-753be2b99ff0` | `10.1097/MD.0000000000047994` | 11 张图、表格丰富、已有真实全流程 run | Group C phase0 canonical assembly smoke；Group D single-paper extraction smoke |

### 4.2 三篇结构完整性 lane（默认 multi-paper）

| paper_id | DOI | 特征 | lane 作用 |
|----------|-----|------|-----------|
| `017e8499-ef4b-4594-a8b9-41f53cb4e00a` | `10.1002/14651858.CD011851.pub3` | 113 images，图表/附录最重 | visual-heavy / concurrency-heavy stress |
| `047df938-9adf-4249-b4ff-f329659c4149` | `10.1016/j.obpill.2026.100254` | 指南型长文，10 images | text-dominant / recommendation-heavy structure |
| `421d9bad-3da5-45d1-80d4-fe7358168e7e` | `10.1016/j.xcrm.2026.102614` | 中等体量、9 images | 中等复杂度平衡样本 |

### 4.3 五篇 Phase0 参考 batch（非默认，每次只在 Phase0/并发相关改动使用）

- `017e8499-ef4b-4594-a8b9-41f53cb4e00a`
- `047df938-9adf-4249-b4ff-f329659c4149`
- `421d9bad-3da5-45d1-80d4-fe7358168e7e`
- `43f27450-d478-44c8-a971-ab65e99e00b4`
- `6b096273-6ddd-406f-838d-753be2b99ff0`

## 5. Replay checks 与 execute 分组映射

| Execute Group | Replay check | 真实入口 | 快速验证什么 | 明确不能证明什么 |
|---------------|--------------|----------|--------------|------------------|
| A | `compile-schema-smoke` | `.venv\Scripts\python.exe -m compileall ...` + `validators.list_schemas()` | import 闭环、schema registry 仍可枚举 | 不证明任何业务质量阈值 |
| B | `provider-summary-surface` | `.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary` | L1/L2-only surface、生效的脱敏 provider 摘要、L3 删除面 | 不证明 live provider readiness / SLA |
| C | `phase0-single-paper-canonicity` | `phase0 --input-root paper-assets --paper-limit 1 ...`（默认绑定 `6b096...`） | `text.json`、`visuals.json`、`prepared.md` 真实输入出数；manifest/logs 记录 timeout / concurrency / source binding | 不证明 Phase0 准确率阈值、token reduction 阈值、医学 hard samples |
| C (视觉/并发改动时附加) | `phase0-five-paper-baseline` | `phase0` on 5 real papers | 多图文输入、并发/图表路径未明显回退 | 不证明 P50/P95 latency、figure recall 98% 等正式指标 |
| D | `phase1-single-paper-closure` | `phase1 --run-id <run_id> --phase1-timeout-sec 120` | `claims/evidences/entities` 闭环、traceability 字段、manifest/log timeout wiring | 不证明 claim accuracy / entity normalization 达标 |
| E | `run-all-three-paper-structure` | `run-all --paper-limit 3 ...`（建议显式按 replay paper ids 执行） | phase2/3 结构完整、graph/report artifact、invalid-run plumbing 未破坏 | 不证明 conflict recall / report consistency / release gate |
| F | `telemetry-contract-check` | 产物级检查 + 真实命令回放 | manifest/logs 中 timeout / retry / concurrency / invalid-run 证据可追踪 | 不证明 retry success rate 99.5% 或 fatal failure <=0.5% |

## 6. 推荐 replay 命令面

> 说明：下列命令全部来自 locked card / validation targets；replay 只改变“选择哪组真实纸面输入”，不引入 mock。

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
.venv\Scripts\python.exe -m paper_claim_graph.cli phase0 --input-root paper-assets --paper-limit 1 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --network-worker-limit 128
.venv\Scripts\python.exe -m paper_claim_graph.cli phase1 --run-id <run_id> --phase1-timeout-sec 120
.venv\Scripts\python.exe -m paper_claim_graph.cli run-all --input-root paper-assets --paper-limit 3 --paper-concurrency-limit 32 --l1-timeout-sec 30 --visual-timeout-sec 45 --phase1-timeout-sec 120 --relation-timeout-sec 90 --feedback-timeout-sec 90 --report-timeout-sec 90 --network-worker-limit 128
```

### 6.1 Replay 执行补充要求

1. 若当前 CLI 只有 `--paper-limit` 而没有 deterministic paper allowlist，execute 需补一个**非业务 authority 型**的 replay 选纸能力（如 `--paper-ids-file` 或等价实现），以便稳定绑定本卡 `artifacts/replay/input-corpus.json`。
2. 该能力只服务 replay 复现，不改变产品 authority。
3. 在 deterministic 选纸能力未就绪前，replay 仍可执行，但要在 execute-report 中明确记录“实际抽到的 paper_ids”。

## 7. Replay 可快速验证什么

1. **结构闭环**：新 canonical outputs 是否真实落盘、路径是否正确、schema 是否可列举。
2. **路径闭环**：`phase0 -> prepared.md -> phase1 -> phase2/3` 的入口命令是否仍能打通。
3. **source binding**：manifest 是否继续回链到真实 `paper-assets/*`。
4. **telemetry presence**：manifest/logs 是否有 timeout / retry / concurrency / invalid-run / blocked-after-phase 证据位。
5. **L1/L2-only 约束**：provider-summary 与 manifest surface 不再把 L3 当 target architecture。
6. **delete compatibility code 后的快回归**：最小命令面仍可运行，不需要全量 formal test 才发现明显结构回退。

## 8. Replay 不能证明什么

1. 不能证明 `human_input_doc/20260328-quality_/20260328-quality.md` 中任何**阈值型正式指标**通过。
2. 不能证明非 replay 真实数据上的 3-run consistency。
3. 不能证明医学重点样本专项集通过率。
4. 不能证明 live provider readiness、自动重试成功率、fatal failure rate、P50/P95 latency。
5. 不能把 replay 成功写成“正式测试通过”或“release gate 已通过”。

## 9. Formal-test-only 质量门槛

以下门槛必须在 non-replay real tests 中完成，replay 只可做局部先行 smoke：

| 质量 authority 条目 | formal-test-only 原因 |
|---------------------|----------------------|
| §0 全流程：成功率 `>=99%` | 需要更大真实集合与重复实跑 |
| §0 全流程：3-run consistency `>=95%` | replay 本质不是重复独立 real-run 统计 |
| §1 Phase0 全部准确率阈值 | 需要人工/金标/更广样本，不是单卡 replay 能证明 |
| §2 `prepared.md` token reduction / semantic equivalence 阈值 | 需要系统抽检与非 replay 实测 |
| §3 Phase1 claims/evidences/entities 全部准确率阈值 | 需要真实非 replay 验收与样本评分 |
| §4 Phase2/3 conflict / certainty / auditability 指标 | replay 仅做结构 smoke，不做正式统计结论 |
| §5 SLA / timeout / retry / fatal failure 指标 | 需要真实多次运行与统计，不是 replay 快检 |
| §6 Release Gate（含医学重点样本） | 明确属于正式测试与发布审查 |

## 10. 结论

当前 replay 方案已经满足 replay build 需要的最小闭环：

1. 有锁定 card、validation targets、git management 作为 plan authority。
2. 有真实 paper-assets 作为 canonical replay 输入。
3. 有真实历史 runs/logs/manifests 作为 telemetry / structural reference。
4. 有单篇、三篇、五篇、invalid-run 四类 replay lane。
5. 有清晰的 formal-test-only 边界。

结论：**从 replay 设计与资产侧，已具备提交主 agent 审核并进入 `replay_locked` 的条件。**

## 检查点

- [x] 已绑定当前 locked card 与 validation targets
- [x] 已使用真实 `paper-assets` 作为 replay 输入来源
- [x] 已使用真实 `runs/logs/manifests` 作为结构/telemetry 参考
- [x] 已定义单篇 / 三篇 / 五篇 / invalid-run replay lane
- [x] 已明确 replay 能验证的内容
- [x] 已明确 replay 不能证明的内容
- [x] 已明确 quality authority 中 formal-test-only 边界
- [x] 已输出可供 execute 使用的命令面与纸面集合
