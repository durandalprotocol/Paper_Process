# execute-report-v14

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v13.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v13.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v13.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：继续执行 diagnosis-v13，修唯一 blocker `A4-B7 malformed / non-atomic split child ...`，真实改代码、重跑 authoritative run、commit。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：修复必须留在正式链 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble` 上游，不在 report/cluster 层补丁遮蔽。
- L1 `shared-semantics.md` §`transformation_actions`/§禁止混淆：split 动作日志只记录 lineage；`claim_atomic` 与 `ready_for_final` 只能由当前 child 自身 gate 决定。
- L2 `object-lifecycle-table.md` §FinalClaimExtract/§FinalClaimExtract 对象流转约束：`normalized_claims -> review_results/reviewed_claims -> final_release_checks -> final_claims`；dedup 与下游只消费通过 gate 的 authoritative final set。
- L3 `PSQL-Schema-Registry.md` §`normalized_claims_claim_normalization`/§`review_results_review_application`/§`final_release_checks_review_application`：`split_from` 仅表达 lineage FK；`transformation_actions` 与 `checks` 记录轨迹，但不定义放行语义。
- L4 `static-file-tree.md` §总体约束/§stage 层：改动只留在 `server/stages/final_claim_extract/`，单文件行数仍需 `<1000`。
- L5 `acceptance-standards.md` §0.5/§1.1/§1.7/§1.9/§6.1/§7.1/§8.4：不完整、问题句、双断言或错误切碎文本不得进入 authoritative `final_claims`、cluster、report。
- L6 `FinalClaimExtract/index.md` §放行条件：active final claim 必须 review 完成且无关键 blocked 项；formal lineage 成立不是充分放行条件。
- L7 `FinalClaimExtract-claim-normalization.md` §质量要求/§恢复语义细化：atomization 只能生成可供 review 消费的 publishable child；无法安全拆分时回退为 unsplit parent 并触发 review 重建。
- L7 `FinalClaimExtract-review-application.md` §核心任务 4/5/9/10、§release 判定原则、§失败处理与恢复：review gate 负责审查 child 自身是否 atomic/ready；失败对象必须 block 或真实 context，不得借 lineage 放行。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：dedup 只消费 `ready_for_final` reviewed 子集；下游自然收敛，不负责洗白上游错误对象。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 将 `_atomize_claim_text()` 的成功条件收紧为“只返回 publishable atomic leaf”；拆分产物不合格时回退为 unsplit parent | L7 `FinalClaimExtract-claim-normalization.md` §质量要求/§恢复语义细化；L5 §1.1/§1.7 | 735 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | 将 `_atomicity_check()` 收敛为对子 claim 自身文本的 gate 审查；移除“有 split lineage 即可近似放行”的旧逻辑 | L7 `FinalClaimExtract-review-application.md` §核心任务 4/5/9/10、§release 判定原则；L1 §禁止混淆；L5 §0.5/§1.9/§8.4 | 548 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v14.md` | 新增 | 记录本轮 A4-B7 修复、rerun、formal DB 对账与 commit | AGENTS.md execute 输出要求 | 133 | ✅ 安全 |

## 4. PRD 对齐说明
- `claim_normalization.py`
  - 对齐要求：L7 要求 atomization 产出的是可直接进入 review 的 publishable child，而不是形式上可 split 的残片；L5 要求 final claim 不能是错误拼接或多断言文本。
  - 实现方式：`_atomize_claim_text()` 现在先尝试 sentence / connector / parallel bundle 拆分；只要任一拆分产物不可发布、拆分后数量不足、或整体 atomic publishability 不成立，就整体回退为清洗后的 unsplit parent。`assess_claim_text_publishability()` 同时把 malformed action chain 纳入阻断条件。
- `review_application.py`
  - 对齐要求：L1/L7 要求 lineage 只是动作轨迹，不得代替 final gate；L5 要求 `claim_atomic` 未通过时不得进入 final。
  - 实现方式：`_atomicity_check()` 不再把 `has_split_lineage` 用作 `is_atomic` 正向依据；`claim_atomic` 只由 publishability + bundle detection 决定。即便 child 带 `split_from/split_siblings`，若文本本身是问题句、残片或多断言，`claim_atomic passed=false`、`ready_for_final=false`，并落 `blocked_not_ready_for_final`。
- `execute-report-v14.md`
  - 对齐要求：按 execute 纪律输出 PRD 对账、what_to_fix 覆盖、验证、链路回归、commit 记录。
  - 实现方式：本报告直接引用 diagnosis-v13 的 group/verification，给出真实 rerun 与 DB 证据。

## 5. what_to_fix 覆盖对账

| group | what_to_fix 原文 | 覆盖状态 | 对应代码改动 | 未落地原因 |
|---|---|---|---|---|
| group_1 / 把 atomization 收敛到 publishable child，而不是仅 formal lineage | 重构 `_atomize_claim_text()` 的成功条件：它的职责是“只返回可直接进入 review 的 publishable atomic leaf 文本”，不是“尽量拆得更碎”。 | ✅ 已落地 | `claim_normalization.py:_atomize_claim_text()` 改为 split-attempt + publishability gate，失败即回退 parent | - |
| group_1 / 把 atomization 收敛到 publishable child，而不是仅 formal lineage | 凡是拆出的 child 仍像残句、拼接尾巴、问题句、共享谓词残留、双建议并列句，就不要作为 child 落库；应回退为 unsplit parent，交给 review 作为 non-atomic candidate 阻断。 | ✅ 已落地 | `claim_normalization.py:assess_claim_text_publishability()` 与 `_has_malformed_action_chain()`、`_atomic_fragments_are_publishable()` 联合阻断残片 child | - |
| group_1 / 把 atomization 收敛到 publishable child，而不是仅 formal lineage | 若能拆分，则 child 自身必须各自完整、单断言、保留限定条件，并与 sibling 集一致。 | ✅ 已落地 | `claim_normalization.py:_parallel_fragments_are_publishable()` / `_atomic_fragments_are_publishable()` 统一校验 child publishability | - |
| group_1 / what_not_to_do | 不要按当前坏样本 claim id/关键词做特判 | ✅ 未违反 | 规则基于 publishability / residue / bundle heuristics，未引入 claim id 或 run id 特判 | - |
| group_1 / what_not_to_do | 不要为了避免 blocker 把所有 split 全部关闭 | ✅ 未违反 | rerun 后仍有 `split_children=143` | - |
| group_1 / what_not_to_do | 不要继续生成 malformed child 再指望 review 层兜底 | ✅ 未违反 | 对 blocker family 直接回退 unsplit parent，不再落 malformed split child | - |
| group_2 / 把 atomicity gate 收敛为对子 claim 自身的发布审查 | 明确 `_atomize_claim_text()` 与 `_atomicity_check()` 的职责边界：前者只负责生成 publishable leaf 候选；后者只负责审查当前 normalized child 是否已经满足 atomic/final gate。 | ✅ 已落地 | `claim_normalization.py` 与 `review_application.py:_atomicity_check()` 分工收敛 | - |
| group_2 / 把 atomicity gate 收敛为对子 claim 自身的发布审查 | `_atomicity_check()` 不能把 `has_split_lineage` 当作通过依据，只能把它当作 lineage 证明字段；真正的 `claim_atomic` 必须由 child 自身文本完整性、单断言性、非问题句/非残片性来决定。 | ✅ 已落地 | `review_application.py:_atomicity_check()` 删除 `not has_split_lineage` 条件分支，`is_atomic = publishable and not bundle_detected` | - |
| group_2 / 把 atomicity gate 收敛为对子 claim 自身的发布审查 | 对不合格 child：若语义属于 context，再走 context；若只是质量失败，则 `blocked_not_ready_for_final`，不得进入 context 垃圾桶。 | ✅ 已落地 | rerun 后 blocker family `release_status=blocked_not_ready_for_final`，非 `context_only` | - |
| group_2 / what_not_to_do | 不要只把 `ready_for_final` 改成 false 却保留 `claim_atomic passed=true` | ✅ 未违反 | rerun 后 blocker family `claim_atomic passed=false` | - |
| group_2 / what_not_to_do | 不要让 malformed child 通过 context 包装逃避阻断 | ✅ 未违反 | blocker family 落 blocked，不进 context | - |
| group_2 / what_not_to_do | 不要在 dedup/report 层额外加过滤 | ✅ 未违反 | 未修改 dedup/report 代码；下游靠 rerun 自然收敛 | - |
| group_3 / 做 authoritative rerun 与正式链对账 | 重跑同一 authoritative run，并给出 formal DB 证据：1) split_from join 继续 100% 成立；2) A4-B7 malformed child 不再进入 `final_claims`；3) `final_claims -> relations -> clusters -> report` 仍非空；4) report 中对应错误文本自然消失。 | ✅ 已落地 | 真实 rerun + DB 查询 + `final_report.txt` grep 结果写入本报告 | - |
| group_3 / what_not_to_do | 不要只检查 report 文案 | ✅ 未违反 | 同时检查 normalized/review/final/relations/clusters/report | - |
| group_3 / what_not_to_do | 不要跳过 normalized/review/final 三层对账 | ✅ 未违反 | 输出 blocker family 在 normalized/review/final 的去向与 gate 轨迹 | - |
| group_3 / what_not_to_do | 不要在下游补丁隐藏残留 final claim | ✅ 未违反 | 未修改下游层；直接查 authoritative tables | - |

## 6. 文件结构确认
- `server/stages/final_claim_extract/claim_normalization.py`：735 行，符合 L4 单文件预算。
- `server/stages/final_claim_extract/review_application.py`：548 行，符合 L4 单文件预算。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v14.md`：133 行，远低于预算。

## 7. 验证结果

### 7.1 代码级验证
- 命令：`python -m compileall server/stages/final_claim_extract`
- 结果：`claim_normalization.py`、`review_application.py` 编译通过。
- 覆盖 PRD：L4 文件结构约束下的真实代码可运行性；L7 目标模块改动未破坏导入链。
- 未覆盖：不替代真实数据 rerun。

### 7.2 blocker family 函数级验证
- 命令：`python - <<'PY' ... _atomize_claim_text / assess_claim_text_publishability / _atomicity_check ... PY`
- 结果：
  - `also identification ...` -> `_atomize_claim_text()` 回退为 unsplit parent；`publishable=false`。
  - `Thus, is the lower the better ... ?` -> `claim_atomic=false`。
  - `... should be placed in the spotlight and ... should be avoided ...` -> `claim_atomic=false`。
  - 合法 split child `Clinicians ... focus on smoking cessation` -> `claim_atomic=true`，证明没有把所有 split 关闭。
- 覆盖 PRD：L7 `ClaimNormalization`/`ReviewApplication` 职责边界；L5 §1.1/§1.7/§1.9。
- 未覆盖：不替代 authoritative DB/rerun 对账。

### 7.3 authoritative rerun
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 结果：全链重建成功；`final_claims=15`、`relations=6`、`clusters=11`、`reports=1`，正式链仍非空。
- 覆盖 PRD：L0/L2/L6 正式链重建；L7 dedup/downstream 只消费 gate 通过子集。
- 未覆盖：不替代 audit 对每条剩余 final claim 的全文人工语义验收。

### 7.4 authoritative DB 对账
- 命令：`python - <<'PY' ... phase1/phase2/phase3 queries ... PY`
- 关键结果：
  - `split_children=143`，说明 split 功能仍在；`orphan_split_from=0`，说明 formal lineage 继续成立。
  - blocker family 不再进入 `phase1.final_claims_semantic_deduplication`；`final_report.txt` grep 也不再命中这些文本。
  - blocker family 现存于 normalized/review 层时，均为 `release_status=blocked_not_ready_for_final`、`ready_for_final=false`、`claim_atomic passed=false`、`quality_flags` 含 `non_atomic_claim` 与 `missing_split_lineage`。
- 覆盖 PRD：L3 schema lineage 合法；L5 §0.5/§1.9/§8.4；L6 `FinalClaimExtract` 放行条件；L6/L7 下游自然收敛。
- 未覆盖：没有对全部 875 条 reviewed claim 做人工逐条全文审查。

## 8. 链路回归结论
- group_1（atomization publishability）
  - 上游 `ClaimNormalization`：blocker family 不再形成 malformed split child；保留为 unsplit parent。✅
  - 中游 `ReviewApplication`：这些 unsplit parent 被判 `non_atomic_claim` + `blocked_not_ready_for_final`。✅
  - 下游 `SemanticDeduplication -> ClaimRelationBuild -> ReportAssemble`：由于未进入 ready-for-final 子集，自然不再进入 final/relations/clusters/report。✅
  - 收敛判断：已收敛。
- group_2（review gate contract）
  - `final_release_checks.claim_atomic`：对 blocker family 为 `passed=false`。✅
  - `split_lineage_present_when_needed`：不再足以推出 `claim_atomic=true`。✅
  - `release_status`：质量失败对象为 `blocked_not_ready_for_final`，未被包装进 context。✅
  - 收敛判断：已收敛。
- group_3（authoritative rerun）
  - normalized/review/final 三层：已对账 blocker family 去向。✅
  - `split_from` join：`orphan_split_from=0`。✅
  - `final_claims -> relations -> clusters -> report`：`15 -> 6 -> 11 -> 1`，非空且同链重建。✅
  - report：grep 不再命中 blocker family 文本。✅
  - 收敛判断：已收敛。

## 9. acceptance_checklist 对账
- diagnosis-v13 未单列 `acceptance_checklist` 字段；本轮已按各 group `verification` 条款完成真实对账，详见 §7-§8。

## 10. commit 记录
- `HEAD` — `Fix A4-B7 atomic child release gating`（本轮最终 commit hash 见最终输出）

## 11. 已解决的 blocking issues
- `A4-B7`：**已解决（execute 侧）**。malformed / non-atomic split child 不再因 lineage 存在而进入 authoritative `final_claims`；对应文本已从 final/cluster/report 自然消失。

## 12. 未解决的问题
- 本轮未新增 diagnosis-v13 范围内的未收敛 blocker。
- rerun 后 final set 数量从 24 收敛到 15，说明当前 gate 更严格；是否仍存在 diagnosis-v13 之外的语义质量问题，需交由下一轮 audit 继续独立验收。
- 工作树仍有大量与本轮无关的 PRD 文档、`paper-assets/`、`.cache/`、`.codex` 脏状态；本轮 commit 仅纳入 `claim_normalization.py`、`review_application.py`、`execute-report-v14.md`。

## 13. 分歧说明
- 无。实现方向与 diagnosis-v13 的 fix_order / execute_plan 一致。
