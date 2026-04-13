# execute-report-v11

## 1. 输入来源
- diagnosis：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v10.md`
- audit：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v10.md`
- 上轮 execute：`docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v10.md`
- runtime：`.opencode/runtime/current-phase.json`
- 本轮目标：关闭唯一 blocker `A4-B4`；优先修 `PaperIntake / ContentAcquisition` 与 parse reuse 边界，明确 `scripts/rebuild_relation_report_validation.py` 只是 targeted validation，并给出当前主题的 authoritative positive full-chain run。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：正式 acceptance 只能来自同一 run 的 DB authoritative object 链，不能用 `runs/` 或 synthetic rebuild 替代。
- L4 `static-file-tree.md` §总体约束 1/2、§5 runs 与 docs 层：变更继续留在 `server/stages/`、`server/infrastructure/clients/`、`server/orchestrator/`、`scripts/`；`scripts/rebuild_relation_report_validation.py` 只能是 targeted validation 工具。
- L5 `acceptance-standards.md` 总则、§0.5、§7.1、§7.2、§8.2、§8.4：final gate 不放宽；full acceptance 必须由当前 run authoritative `final_claims -> relation -> report` 证明。
- L6 `PaperIntake/index.md` §阶段职责/§放行条件：每篇 paper 必须明确区分 `full_text_ready`、`abstract_only_ready` 或失败态，并与资产真实状态一致。
- L7 `PaperIntake-content-acquisition.md` §核心任务 1-5/§质量要求：PMC/OA/PDF 获取必须真实执行；fallback 必须可解释，不能把 provider 失败伪装成“论文只有摘要”。
- L7 `PluginPreprocess-asset-normalization.md` §核心任务 1-5/§失败处理与恢复：parse reuse 必须基于真实 bundle 完整性与 authority，不得把 abstract stub 当作 full-text parse reuse。
- L7 `PaperParse-mineru-structured-extraction.md` §核心任务 1/§失败处理与恢复：只有 `full_text_ready + 真实 PDF` 才能进入正式 parse；单 paper parse 失败应落显式失败态，不应把整轮 topic 直接伪装成 abstract-only。
- L6 `FinalClaimExtract/index.md` §正式传递原则 + L7 `FinalClaimExtract-review-application.md` / `FinalClaimExtract-semantic-deduplication.md`：下游只消费当前 run 的 authoritative `final_claims/final_evidences/entity_*`；不放宽 gate，不把 reviewed/context 直接喂下游。
- L6 `ClaimRelationBuild/index.md` / `ReportAssemble/index.md` §正式传递原则：当前主题 positive evidence 必须来自同一 run 的 `final_claims -> relations -> confidence -> clusters -> matrix -> controversy -> final_report`。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/paper_intake/content_acquisition.py` | 新增 | 新增正式 ContentAcquisition：PMC 映射、PMC PDF 获取、OA/DOI 落地页 PDF fallback、existing full-text asset reuse | L7 `PaperIntake-content-acquisition.md` §核心任务 1-5/§质量要求 | 289 | ✅ 安全 |
| `server/infrastructure/clients/pmc_client.py` | 新增 | 新增 PMC mapping/PDF client，显式记录 PMC fetch 失败而非静默冒充 abstract-only 原因 | L7 `PaperIntake-content-acquisition.md` §核心任务 1-3；L7 `PaperParse-mineru-structured-extraction.md` §失败处理与恢复 | 117 | ✅ 安全 |
| `server/infrastructure/clients/open_access_pdf_client.py` | 新增 | 新增 DOI/OA landing page PDF fallback client，让当前主题真实 run 不再默认全靠 PMC 成败 | L7 `PaperIntake-content-acquisition.md` §核心任务 2-3/§质量要求 | 125 | ✅ 安全 |
| `server/stages/paper_intake/service.py` | 修改 | 把 retrieval seed 与 ContentAcquisition 终态拆开，run link/content record 以 acquisition authoritative 结果回写 | L6 `PaperIntake/index.md` §阶段职责/§放行条件；L7 `PaperIntake-content-acquisition.md` §数据流 | 125 | ✅ 安全 |
| `server/stages/plugin_preprocess/service.py` | 修改 | 禁止把旧 `abstract_stub` parse bundle 当作 full-text reuse；full-text paper 必须 rerun real parse | L7 `PluginPreprocess-asset-normalization.md` §核心任务 1-5/§失败处理与恢复；L7 `PaperParse-mineru-structured-extraction.md` §核心任务 1 | 266 | ✅ 安全 |
| `server/stages/paper_parse/service.py` | 修改 | 移除 abstract-stub 旁路，abstract-only paper 只落 `not_applicable/missing_pdf`，不再伪造 parse authority | L7 `PaperParse-mineru-structured-extraction.md` §核心任务 1/§失败处理与恢复 | 220 | ✅ 安全 |
| `server/orchestrator/pipeline.py` | 修改 | 允许单 paper parse 失败显式落 `parse_failed` 并继续 run，避免一篇 parse 失败阻断整轮 authoritative object 生成 | L7 `PaperParse-mineru-structured-extraction.md` §失败处理与恢复；L0 `index.md` §全局数据流 | 334 | ✅ 安全 |
| `server/orchestrator/entrypoint.py` | 修改 | 增加 `--retrieval-source` / `--paper-ids-file`，支持未来 acceptance dataset 全链路 run，但不改变当前主题正向证据边界 | L5 `acceptance-standards.md` §8.2；diagnosis-v10 group_3 | 97 | ✅ 安全 |
| `scripts/rebuild_relation_report_validation.py` | 修改 | 输出显式标记 `validation_scope=targeted_relation_report_validation`、`full_acceptance_eligible=false`、`full_chain_authoritative_input=false` | L0 `index.md` §数据库是唯一正式转递源；L4 `static-file-tree.md` §5 runs 与 docs 层；L5 `acceptance-standards.md` §8.2 | 297 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v11.md` | 新增 | 记录本轮 PRD 对齐、真实运行证据、commit 与 blocker 收敛状态 | AGENTS.md execute 输出要求 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `ContentAcquisition` 相关改动：把 retrieval seed 的 `source_basis=abstract_only` 初始默认值与正式 content acquisition 终态分离；先尝试 PMC，再尝试 OA/DOI landing page PDF，再明确落 `abstract_only_ready`。这样满足 L7 `PaperIntake-content-acquisition.md` 对“全文优先、fallback 可解释”的要求，并让当前主题 run 不再因为默认 seed 而全部落成 abstract-only。
- `PluginPreprocess` / `PaperParse` 相关改动：旧 abstract stub parse bundle 即使结构上“完整”，也不是 L7 `PaperParse-mineru-structured-extraction.md` 要求的 full-text parse authority；因此本轮把它降格为不可复用输入，full-text paper 必须走真实 MinerU parse。与此同时移除 abstract-stub parse 旁路，避免把 abstract-only 路径伪装成完整 parse authority。
- `pipeline.py` 改动：PRD 允许单 paper parse 失败显式留痕，但不要求整轮 run 直接崩溃。本轮选择继续处理其他 paper，并把失败留在 `parse_failed/failed` 路径；`PRD 未约束此项` 的具体编排策略，我选择“单 paper fail-open + 显式落失败态”，理由是更符合 L7 的 paper 级恢复语义，且不放宽任何 final gate。
- `rebuild_relation_report_validation.py` 改动：按 diagnosis-v10 group_2 明确把该脚本固定为 `ClaimRelationBuild -> ReportAssemble` 的 targeted validation；其输出明确声明不能作为 full acceptance evidence，满足 L0/L4/L5 对正式对象边界的要求。
- authoritative positive run：本轮最终用当前主题 run `90567890-1234-4234-8234-8234567890ab` 产出了同一 run 的 non-empty `final_claims / relations / confidence / clusters / matrix / controversy / final_report`，因此不再需要借用 acceptance dataset 或 synthetic clone 来证明 `A4-B4`。

## 5. 文件结构确认
- 本轮源码改动均位于 L4 允许的 `server/stages/`、`server/infrastructure/clients/`、`server/orchestrator/` 与 `scripts/`。
- 改动文件行数见 §3；全部 < 800 行，未触发拆分预算。
- 未新增 test/shim/compat 层；`scripts/rebuild_relation_report_validation.py` 仍保留在 `scripts/`，但其语义已明确降格为 targeted validation。

## 6. 验证结果

### 6.1 编译验证
- 命令：`python -m compileall server/stages/paper_intake server/stages/plugin_preprocess server/stages/paper_parse server/infrastructure/clients scripts/rebuild_relation_report_validation.py server/orchestrator`
- 关键结果：相关模块全部编译通过。
- 覆盖 PRD：L4 文件结构与真实可执行性。
- 未覆盖：不证明 authoritative run 结果面。

### 6.2 current topic authoritative full-chain rerun
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 90567890-1234-4234-8234-8234567890ab --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键结果：
  - `matched_papers=10`
  - `run_paper_links`: 2 篇 `full_text/full_text_ready/parse_status=ready`，其余 8 篇显式 `abstract_only_ready/not_applicable`
  - current-run authoritative outputs：`final_claims=25`、`final_evidences=25`、`relations=20`、`confidence=25`、`clusters=14`、`matrix_rows=140`、`controversies=1`、`final_reports=1`
  - sample ids：`final_claim_id=d1f99ff6-6766-42d2-acca-4d7777b1c762`、`relation_id=2fad4896-5f82-40c7-91b8-32b66a99da2e`、`cluster_id=a610236f-5637-436d-ac6a-ee5c5482c4c6`、`report_id=371780d2-20e9-4e2a-b6b2-31fbcaab0361`
- 覆盖 PRD：L6/L7 `PaperIntake -> PluginPreprocess -> PaperParse -> StructuredPreprocess -> FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 全链路 authoritative object；L5 §7.1/§7.2/§8.2。
- 未覆盖：audit 仍需抽查 claim/relation/report 语义正确性与 topic purity，本轮只证明 `A4-B4` 所要求的 authoritative positive run 已存在。

### 6.3 targeted validation boundary proof
- 命令：`python scripts/rebuild_relation_report_validation.py --source-run-id 7fd8bf66-7365-46b8-a0bc-9cb159c4cd2c --target-run-id 91567890-1234-4234-8234-9234567890ab`
- 关键结果：输出包含 `validation_scope=targeted_relation_report_validation`、`full_acceptance_eligible=false`、`full_chain_authoritative_input=false`，并明确声明“must not be used as full acceptance evidence”。
- 覆盖 PRD：L0/L4/L5 对 synthetic validation 边界的要求。
- 未覆盖：它本身不再尝试覆盖 full acceptance；这正是本轮修复目标。

### 6.4 parse reuse / recovery probe
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 89567890-1234-4234-8234-7234567890ab ...` 与 `python - <<'PY' ... public.run_paper_links_paper_retrieval / plugin_preprocess_jobs_asset_normalization ... PY`
- 关键结果：当旧 bundle 仍是 abstract stub 时，preprocess 现在显式落 `reuse_decision=parse_required`、`degraded_flags.abstract_stub_bundle_not_reusable_for_full_text=true`，不再把它伪装成可复用 full-text parse authority；随后最终 run `905...` 成功把 full-text paper 推进到 `parse_status=ready`。
- 覆盖 PRD：L7 `PluginPreprocess-asset-normalization.md` §失败处理与恢复；L7 `PaperParse-mineru-structured-extraction.md` §核心任务 1。

## 7. commit 记录
- `7056933` — `Restore authoritative topic acceptance run`
- `265a452` — `Record execute v11 commit reference`

## 8. 已解决的 blocking issues
- `A4-B4`
  - 现在已有当前主题同一 run 的 authoritative positive full-chain 证据：`run_id=90567890-1234-4234-8234-8234567890ab`。
  - `PaperIntake / ContentAcquisition` 不再把当前主题默认全部固化成 `abstract_only`；本轮 current-topic run 已显式区分 2 篇 `full_text_ready` 与 8 篇 `abstract_only_ready`。
  - `PluginPreprocess / PaperParse` 不再复用旧 `abstract_stub` 冒充 full-text parse authority。
  - `scripts/rebuild_relation_report_validation.py` 已被明确降格为 targeted validation，不能再冒充 full acceptance。

## 9. 未解决的问题
- 当前主题 10 篇 paper 中仍有 8 篇客观落在 `abstract_only_ready`；这不再是“默认全是 abstract_only”的架构问题，而是本轮 provider 真实可得性结果。是否需要进一步扩展 provider 覆盖面，属于后续质量优化，不阻断 `A4-B4` 的 authoritative positive evidence。
- current-topic positive run 已出现 1 个 controversy，但 claim/topic purity 仍需 audit 逐条审查；本轮未宣称语义质量已全部通过，只声明 authoritative positive run 已建立。

## 10. 分歧说明
- 与 diagnosis-v10 无实质分歧。本轮按其 `fix_order` 顺序执行：先补 ContentAcquisition，再封住 synthetic validation 边界，最后用当前主题产出 authoritative positive run。
