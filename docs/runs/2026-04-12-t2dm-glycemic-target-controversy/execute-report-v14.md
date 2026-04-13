# execute-report-v14

## 1. 输入来源
- diagnosis：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/diagnosis-report-v13.md`
- audit：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/audit-report-v13.md`
- 上轮 execute：`/home/porter/codebase/paper/paper_process/docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v13.md`
- runtime：`.opencode/runtime/current-phase.json`
- 用户目标：修唯一 blocker `A4-B7`；先收紧 `ClaimNormalization` 与 `ReviewApplication`，不要先改 report 层；重跑 authoritative run `9ea099cc-e6d2-47ef-9d71-df4a8727434f` 并给出 normalized/review/final/cluster/report 全链 formal 对账。

## 2. PRD 约束确认
- L0 `index.md` §全局正式原则/§全局数据流：修复必须落在正式链上游 `FinalClaimExtract`，不能在 cluster/report 层补丁。
- L1 `shared-semantics.md` §`transformation_actions`/§禁止混淆：split lineage 与 transformation log 只是轨迹；`final_claims` 才是 authoritative final set，`claim_atomic` 不能因 lineage 存在而自动通过。
- L2 `object-lifecycle-table.md` §FinalClaimExtract/§FinalClaimExtract 对象流转约束：`normalized_claims -> review_results/reviewed_claims -> final_release_checks -> final_claims`；`SemanticDeduplication` 只能消费 `ready_for_final` reviewed 子集。
- L3 `PSQL-Schema-Registry.md` §`normalized_claims_claim_normalization`/§`review_results_review_application`/§`final_release_checks_review_application`：`split_from` 只定义 lineage FK，`checks` 必须记录 formal final gate 轨迹；schema 没有把“有 lineage”定义成“可发布”。
- L4 `static-file-tree.md` §总体约束/§stage 层：改动只留在 `server/stages/final_claim_extract/`，不新增 report/filter 兼容层。
- L5 `acceptance-standards.md` §0.5/§1.1/§1.7/§1.9/§6.1/§7.1/§8.4：non-atomic、问题句、拼接残片不得进入 final；cluster/report 只能投影合格 final claims。
- L6 `FinalClaimExtract/index.md` §放行条件：active final claim 必须 review 完成且无关键 blocked 项。
- L7 `FinalClaimExtract-claim-normalization.md` §数据流/§质量要求/§恢复语义细化：`ClaimNormalization` 只应产出可供 review 消费的 publishable atomic child；拆不稳时应回退 unsplit parent 并触发 review 阻断。
- L7 `FinalClaimExtract-review-application.md` §核心任务 4/5/9/10、§release 判定原则、§失败处理与恢复：`ReviewApplication` 负责审查当前 child 自身是否满足 atomic/final gate；不合格对象可 block/context，但不得因 split lineage 放行。
- L7 `FinalClaimExtract-semantic-deduplication.md` §输入与输出边界：下游 `ClaimRelationBuild` / `ReportAssemble` 只消费 authoritative `final_claims_semantic_deduplication`，因此 blocker 必须在上游 gate 消解。

## 3. 改动清单

| 文件路径 | 改动类型 | 改动摘要 | PRD 依据 | 当前行数 | 行数预算状态 |
|---|---|---|---|---:|---|
| `server/stages/final_claim_extract/claim_normalization.py` | 修改 | 新增 publishability 审查，只有可发布 atomic child 才作为 split leaf 落库；不稳拆分回退 parent 供 review 阻断 | L7 `FinalClaimExtract-claim-normalization.md` §数据流/§质量要求/§恢复语义细化；L5 §1.1/§1.7 | 704 | ✅ 安全 |
| `server/stages/final_claim_extract/review_application.py` | 修改 | `claim_atomic` 改为只看 child 自身 publishability/atomicity，不再因 split lineage 存在而 passed=true | L7 `FinalClaimExtract-review-application.md` §核心任务 4/5/9/10、§release 判定原则；L1 §禁止混淆；L5 §0.5/§1.9/§8.4 | 548 | ✅ 安全 |
| `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v14.md` | 新增 | 记录本轮 A4-B7 修复、authoritative rerun 与全链 formal 对账结果 | AGENTS.md execute 输出要求 | 0 | ✅ 安全 |

## 4. PRD 对齐说明
- `claim_normalization.py`
  - 对齐要求：L7 要求 normalization 产出供 review 消费的规范化 claim，且“规范化后文本不能丢掉关键限定条件”；L5 要求 final claim 不得是错误拼接或多断言。
  - 实现方式：把 child publishability 抽成统一规则，识别问题句、continuation/ellipsis 残片、leading/trailing residue、多断言组合。`_atomize_claim_text()` 只有在所有 child 都满足 publishability 时才保留 split；否则整组回退为 unsplit parent，交给 review 作为 `missing_split_lineage + non_atomic_claim` 阻断。
- `review_application.py`
  - 对齐要求：L7 要求 release gate 审查当前 reviewed child；L1/L5 禁止把 transformation/lineage 混同为 final release。
  - 实现方式：`_atomicity_check()` 现在显式引入 publishability 结果，`claim_atomic` 只由当前 `claim_text` 的原子性、问题句/残片性、多断言性决定；`split_lineage_present_when_needed` 仍保留为独立 gate 轨迹，但不再反向推出 `claim_atomic=true`。
- `ReportAssemble`
  - 对齐要求：L0/L6/L7 要求 report 只投影 authoritative final set。
  - 实现方式：本轮未改 report 代码；通过 authoritative rerun 证明 blocker family 已在 `normalized/review/final` 上游自然收敛，cluster/report 随 authoritative set 自动去除问题文本。

## 5. 文件结构确认
- `server/stages/final_claim_extract/claim_normalization.py`：704 行，符合 L4 单文件预算。
- `server/stages/final_claim_extract/review_application.py`：548 行，符合 L4 单文件预算。
- `docs/runs/2026-04-12-t2dm-glycemic-target-controversy/execute-report-v14.md`：远低于预算。

## 6. 验证结果

### 6.1 编译与局部启发式核验
- 命令：`python -m compileall server/stages/final_claim_extract`
- 关键结果：`claim_normalization.py`、`review_application.py` 编译通过。
- 命令：`python - <<'PY' ... _atomize_claim_text / assess_claim_text_publishability / _atomicity_check sample probe ... PY`
- 关键结果：审计样本家族中的 `also identification ...`、问题句 `is the lower the better ... ?`、双建议句 `... should be placed ... and ... should be avoided ...` 都变为 `publishable=false`、`claim_atomic=false`；正常 atomic child 仍保持 `publishable=true`。
- 覆盖 PRD：L7 `ClaimNormalization` child 产出标准；L7 `ReviewApplication` release gate 独立性。
- 未覆盖：不能替代 authoritative run 上的正式链核验。

### 6.2 authoritative rerun
- 命令：`python -m server.orchestrator.entrypoint run-topic --run-id 9ea099cc-e6d2-47ef-9d71-df4a8727434f --query "2型糖尿病患者血糖控制目标的循证争议——强化降糖 vs 个体化管理" --paper-limit 10`
- 关键结果：正式链重建成功，run 输出 `final_claims=24 -> cross_paper_relations=10 -> claim_clusters=17 -> final_reports=1`，下游非空。
- 覆盖 PRD：L0/L2/L6 关于 authoritative 正式链重建与下游只消费 final set 的要求。
- 未覆盖：不替代 audit 对剩余 final claim 语义质量的全量复核。

### 6.3 A4-B7 全链 formal 对账
- 命令：`python - <<'PY' ... authoritative chain reconciliation summary ... PY`
- 关键结果：
  - `normalized_claims=223`，`orphan_split_from=0`；A4-B7 blocker family 在 normalized 层只剩 3 条 unsplit parent，三者 `split_from=None`、`split_siblings=[]`，说明“不稳拆分回退 parent”已生效。
  - 这 3 条在 review 层全部 `release_status=blocked_not_ready_for_final`，`quality_flags=['non_atomic_claim','missing_split_lineage']`，且 `final_release_checks.checks` 中 `claim_atomic passed=false`、`split_lineage_present_when_needed passed=false`。
  - `final_claims_semantic_deduplication` 中 A4-B7 blocker family 命中数为 `0`。
  - `cluster_details_representative_claim_writing` 与 `final_reports_final_report_assembly` 中 A4-B7 blocker 文本命中数均为 `0`；`final_report.txt` 同样无命中。
- 覆盖 PRD：L5 §0.5/§1.1/§1.7/§1.9/§6.1/§7.1/§8.4；L2/L7 关于 dedup/cluster/report 只消费 ready final 子集。
- 未覆盖：未对 authoritative run 的其余 24 条 final claim 做全文人工语义验收，该部分仍留给 audit。

## 7. commit 记录
- `待提交`：本轮将提交 `claim_normalization.py`、`review_application.py`、`execute-report-v14.md`。

## 8. 已解决的 blocking issues
- `A4-B7`：**已解决（execute 侧）**。
  - `ClaimNormalization` 不再落 malformed / non-atomic split child；拆不稳时回退 unsplit parent。
  - `ReviewApplication` 不再因 split lineage 存在就把 child 判为 `claim_atomic=true`。
  - authoritative rerun 后，blocker family 已从 `final_claims / cluster_details / final_report` 消失。

## 9. 未解决的问题
- authoritative run 仍保留若干可读性一般但未命中本轮 blocker contract 的 final claims（例如抽象层 guideline/recommendation 句式噪声）；本轮未扩大到新的 blocker 家族，以免偏离唯一 blocker `A4-B7`。
- 工作树仍存在大量与本轮无关的 `paper-assets/*`、`.cache/`、`.codex` 脏状态；本轮 commit 只纳入 execute 相关代码与 `execute-report-v14.md`。

## 10. 分歧说明
- 无。实现顺序与 `diagnosis-report-v13.md` 的 `fix_order` 一致：先收紧 child 产出标准，再收紧 review gate，最后做 authoritative rerun 与 formal 对账；未在 report 层加过滤补丁。
