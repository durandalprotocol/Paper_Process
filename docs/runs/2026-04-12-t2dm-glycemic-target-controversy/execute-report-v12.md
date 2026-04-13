# execute-report-v12

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v11.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v11.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v11.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：按 diagnosis-v11 修唯一 blocker `A4-B5`，把 `FinalClaimExtract` 的原子性问题修回 `ReviewApplication / WideRecall / ClaimNormalization`，并用当前主题 authoritative run 复核 `final_claims -> relations -> cluster -> report` 收敛。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：只能通过正式链 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 修复，不得在 report 渲染层旁路遮蔽问题。
- L1 `shared-semantics.md` §禁止混淆：`verdict=pass` 不自动等于 final release；`final_claims` 才是 authoritative final set。
- L2 `object-lifecycle-table.md` §FinalClaimExtract 对象流转约束：`normalized_claims -> review_results/reviewed_claims -> final_release_checks -> final_claims`，`SemanticDeduplication` 只能消费 `ready_for_final` reviewed 子集。
- L3 `PSQL-Schema-Registry.md` §`normalized_claims_claim_normalization`/§`review_results_review_application`/§`final_release_checks_review_application`/§`final_claims_semantic_deduplication`：`split_from`、`split_siblings`、`transformation_actions`、`checks` 必须承载 atomization lineage 与 final gate 轨迹。
- L4 `static-file-tree.md` §总体约束 1/2、§stage 层：改动只落在 `server/stages/final_claim_extract/` 既有职责文件，不新增兼容层。
- L5 `acceptance-standards.md` §0.5/§1.7/§1.9/§6.1/§7.1/§8.4：非原子、多断言 claim 不能靠 warning/quality_flags 继续进入 final；cluster/report 只能投影原子 final claims。
- L6 `FinalClaimExtract/index.md` §阶段职责/§放行条件：active final claim 必须可回链、review 完成且无关键 blocked 项。
- L7 `FinalClaimExtract-wide-recall.md` §核心任务 1/5/6、§质量要求：宽召回可宽但必须保留基本结构化质量，不能把 citation-boundary 多句大段直接产成单条候选。
- L7 `FinalClaimExtract-claim-normalization.md` §质量要求/§恢复语义细化：atomization 后必须通过 `split_from` 等 lineage 使 review 目标集合重建。
- L7 `FinalClaimExtract-review-application.md` §核心任务 1/5/9/10、§release 判定原则、§失败处理与恢复：final gate 必须显式阻断非原子 claim；`pass/revise` 不等于 ready_for_final。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：dedup 不负责洗白不合格 claim。
- L6 `ReportAssemble/index.md` §正式传递原则 与 L7 `ReportAssemble-final-report-assembly.md` §模块定位：下游只投影 authoritative final set；若上游修好，应通过重跑验证收敛，而不是先改 report 文案。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/wide_recall.py` | 修改 | 补 citation-boundary / numeric-citation / lowercase sentence-start 切句，并扩展 claim trigger，减少多句拼接 raw claim | L7 `FinalClaimExtract-wide-recall.md` §核心任务 1/5/6、§质量要求；L5 §1.7 | 338 | ✅ 安全 |
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 对仍含多断言的 raw claim 做 atomization，生成 child normalized claims，并写 `split_from/split_siblings/validation_notes` lineage | L7 `FinalClaimExtract-claim-normalization.md` §质量要求/§恢复语义细化；L3 §`normalized_claims_claim_normalization` | 350 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | final gate 增加 atomicity / split-or-block 检查；把 split lineage 落到 `transformation_actions`；禁止非原子 claim `ready_for_final` | L7 `FinalClaimExtract-review-application.md` §核心任务 1/5/9/10、§release 判定原则；L5 §0.5/§1.7/§1.9/§8.4 | 520 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v12.md` | 新增 | 记录 A4-B5 修复、验证、formal ids 与 commit | AGENTS.md execute 输出要求 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `wide_recall.py`
  - 对齐：L7 `FinalClaimExtract-wide-recall.md` §质量要求要求宽召回不能把不可比较的大段拼接文本大规模写成 raw claims。
  - 实现：把 `.[18] Recently`、`. 19 However`、`. 26 After`、以及 OCR 造成的小写句首边界切开，再让 `_looks_like_claim()` 在更细粒度句子上重新判定，从源头减少多句拼接候选供给。
- `claim_normalization.py`
  - 对齐：L7 `FinalClaimExtract-claim-normalization.md` §恢复语义细化要求 atomization 变化必须通过 `split_from` 等 lineage 使 review 目标集合失效并重建。
  - 实现：对 citation-aware 句子和 `however / but / whereas` 连接的多断言片段做 child normalized claim 拆分；child 行写入 `split_from`、`split_siblings` 与 `validation_notes`，并把 entity link 重建到 child claim。
  - `PRD 未约束此项`：PRD 没有规定 atomization lineage root 必须落成单独 parent normalized row。我选用 synthetic split root UUID + child lineage 字段，理由是它能保留 lineage，同时不把不可消费的 parent placeholder 再送进 review。
- `review_application.py`
  - 对齐：L7 `FinalClaimExtract-review-application.md` §release 判定原则明确 `pass/revise` 不等于 final release；L5 §0.5/§1.7/§1.9/§8.4 禁止用 warning 替代阻断。
  - 实现：`ready_for_final` 现在显式依赖 `claim_atomic`；非原子 claim 会被 `quality_flags += non_atomic_claim` 且 `release_status=blocked_not_ready_for_final`（或在 context 场景停留在 `context_only`），不会再进入 `final_claims_semantic_deduplication`。若 normalized claim 已由上游拆分，则 review 会把 split lineage 落到 `transformation_actions`，并用 child claim 文本重写 reviewed evidence 的 `content/exact_quote`。
- `ReportAssemble`
  - 对齐：L6/L7 要求 report 只投影正式对象。
  - 实现：本轮没有改 report 代码；只通过重跑当前主题 authoritative run 验证 cluster/report 已随新的 final claim active set 自动收敛，符合 diagnosis-v11 `what_not_to_do` 中“不要先在 report 层裁剪文案”的禁止项。

## 5. 文件结构确认
- `server/stages/final_claim_extract/wide_recall.py`：338 行，符合 L4 单文件预算。
- `server/stages/final_claim_extract/claim_normalization.py`：350 行，符合 L4 单文件预算。
- `server/stages/final_claim_extract/review_application.py`：520 行，符合 L4 单文件预算。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v12.md`：101 行，显著低于预算。

## 6. 验证结果

### 6.1 编译与局部行为验证
- 命令：`python -m compileall server/stages/final_claim_extract`
- 关键结果：`wide_recall.py`、`claim_normalization.py`、`review_application.py` 编译通过。
- 命令：内联 Python 调用 `split_claim_candidates()` / `_atomize_claim_text()` 对 audit 命中的长段落样本做切句测试。
- 关键结果：原先 `.[18] Recently` / `. 19 However` / `. 26 After` 连缀长串被切成 5 段与 11 段候选；atomization 结果不再保持整段巨型 claim。
- 覆盖 PRD：L7 `WideRecall` / `ClaimNormalization` 的 sentence boundary 与 atomization 质量要求。
- 未覆盖：不证明正式表结果，需结合 6.2/6.3。

### 6.2 authoritative run 重建
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键结果：当前主题 authoritative run 重建后，正式链为 `final_claims=23 -> relations=11 -> clusters=16 -> final_report=1(degraded=false)`；`controversy_reports=0`，说明旧的长段落 cluster 症状已不再依赖 report 层遮蔽。
- 覆盖 PRD：L0/L2/L6 对同一 run 正式链重建要求；L5 §8.2 active set 一致性。
- 未覆盖：不替代 audit 对每条 claim 语义准确性的人工抽查。

### 6.3 final gate / atomization / downstream 收敛验证
- 命令：Python DB probe 查询 `phase1/phase2/phase3` 正式表。
- 关键结果：
  - `multi_sentence_final_claim_count=0`：当前 final set 中没有再出现带多句/多 citation-boundary 的 final claim。
  - `blocked_non_atomic_claim_count=47`：review/final gate 已把 47 条带 `non_atomic_claim` 风险的 reviewed claim 阻断在 final 之外（或留在 context），不再靠 warning 放行。
  - split lineage 样本存在：
    - `review_id=2d06eaa4-c149-4554-8298-40b814bb43ff`, `reviewed_claim_id=0f8a2663-dfb0-4712-8739-056b14bcc063`, `ready_for_final=true`, `transformation_actions=[{"action":"split",...}]`
    - `review_id=c3d63184-f258-48a3-9814-76bc7f32ec2b`, `reviewed_claim_id=4c84102a-fd9f-4986-8eaf-2baf2865a6ba`, `ready_for_final=false`, `transformation_actions=[{"action":"split",...}]`
  - authoritative formal ids（供 audit 抽查）：
    - `report_id=ae1c16e1-7a95-4cee-bce2-8e0118a7be6a`
    - final claim 样本：`072dcdb8-b900-4338-b610-fdec69156a80`, `27cf742d-3fbf-43ae-b457-ce4f6b53b719`, `da3caca3-8800-48af-bc98-60a6d87e4307`, `0c33997d-e53f-4fcf-8f34-ca950261ca18`, `4c381e8e-ebb8-4047-b936-c8f58686fd6b`
    - relation id 范围：`44727788-47d9-4389-b40b-0c62332c3d78` … `f57f1f7a-2316-4799-b247-3275b74e4462`
    - cluster id 范围：`047d56ce-1a26-4906-973d-6844ece6dd02` … `e6a40417-eaa5-4ccd-afe1-b65d0685b947`
- 覆盖 PRD：L5 §0.5/§1.7/§1.9/§6.1/§7.1/§8.4；L7 `ReviewApplication` / `SemanticDeduplication` 的 final gate 边界。
- 未覆盖：未对所有 23 条 final claims 做逐条人工语义判读；audit 仍应抽查是否还存在“单句但可自然拆成多条独立断言”的边缘样本。

## 7. commit 记录
- `9278f99e7e36eb2aee848f526613f4c866b85c68` — `Block non-atomic final claims before final release`

## 8. 已解决的 blocking issues
- `A4-B5`
  - 旧症状：multi-sentence / citation-boundary 拼接 claim 被 `ReviewApplication` 放行为 `ready_for_final`，再进入 relation/cluster/report。
  - 本轮收敛证据：`multi_sentence_final_claim_count=0`，且 `blocked_non_atomic_claim_count=47`；旧的长段落 Cluster 2 / Claim 11 样式已不再出现在当前 authoritative report。
  - 当前状态：**execute 侧已修复并完成 authoritative rerun，待 audit 复核。**

## 9. 未解决的问题
- 当前 report 中仍存在少量长但单句的 final claims（例如 `27cf742d-3fbf-43ae-b457-ce4f6b53b719`），本轮 final gate 已确认其不再是 multi-sentence / citation-boundary 拼接 claim，但是否仍属于“可自然拆成两条独立断言”的边缘案例，需由 audit 继续抽查。
- 工作树仍有与本轮无关的历史 `paper-assets/*`、`.cache/`、`.codex` 脏状态，本轮 commit 只会纳入 execute 代码与 execute-report-v12。

## 10. 分歧说明
- diagnosis-v11 建议的修复顺序是：先补 final gate atomicity，再补 wide-recall / normalization atomization，最后用 authoritative run 验证下游收敛。本轮按该顺序执行，没有偏离。
- diagnosis-v11 `group_3` 允许“若上游修复后无需改 report 代码，则只留真实验证证据”。本轮验证结果表明 report 层无需额外代码改动；我遵守该建议，没有在 `ReportAssemble` 层增加文案裁剪或字符串补丁。
