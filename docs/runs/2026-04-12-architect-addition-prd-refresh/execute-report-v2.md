# execute-report-v2

## 1. 本轮输入需求 / PRD
- 用户要求：继续 diagnosis-report-v1 之后的第二轮 execute，不重置工作树，直接收敛 `AUDIT-001` 与 `AUDIT-002`。
- 本轮直接以上游 PRD 为正式约束：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `acceptance-standards.md`
  - `shared-semantics.md`
  - `object-lifecycle-table.md`
  - `PSQL-Schema-Registry.md`
  - `PaperIntake/index.md`
  - `PluginPreprocess/index.md`
  - `PaperParse/index.md`
  - `StructuredPreprocess/index.md`
  - `FinalClaimExtract/index.md`
  - `ClaimRelationBuild/index.md`
  - `ReportAssemble/index.md`

## 2. 本轮重点目标与对应输入来源
- 主计划输入：`docs/runs/2026-04-12-architect-addition-prd-refresh/diagnosis-report-v1.md`
- 按 `fix_order` / `execute_plan` 推进：
  - 收敛 Phase1/2/3 authoritative object DB 边界
  - 把 manifest/run-control 降级为 debug projection
  - 用 fresh run 真实验证 `FinalClaimExtract -> ClaimRelationBuild -> ReportAssemble`
- 本轮额外修复 fresh run 暴露的新 gate：
  - Phase1 authoritative object 落库时缺 paper/object id fallback
  - `run-control-status` / `run-resume-plan` schema 仍只接受旧 authority_mode 枚举
  - Phase3 `P3-G09`：单论文且无可比 cross-paper relation 时，`final_output` 被错误清空，未承载 authoritative final surface

## 3. 本轮实际修改的代码范围
- `migrations/0010_g11_paper_parse_manifest_authority_alignment.sql`
  - 修正 parse authority 回填 SQL，避免列名歧义。
- `migrations/0011_g12_phase123_authoritative_object_tables.sql`
  - 新增 Phase1/2/3 PRD 命名 authoritative object tables。
- `paper_claim_graph/cli.py`
  - Phase0 接上 upstream parse authority repository。
  - Phase1/2/3 持久化继续保留 runs projection，但正式 authoritative 读写切到 DB 对象表。
  - `run_authoritative_snapshot` 改为主取 DB authoritative tables。
- `paper_claim_graph/db/phase1_repo.py`
  - 新增 Phase1 object-level store/load surface。
  - 为 `entity_registry_claim_links/context_claims/context_evidences/final_*` 增加 `paper_id` / object id fallback 推断，修复 fresh run 落库失败。
- `paper_claim_graph/db/phase2_repo.py`
  - 新增 Phase2 object-level store/load surface，保留 `phase2.artifacts` 仅作 projection/debug。
- `paper_claim_graph/db/phase3_repo.py`
  - 新增 Phase3 object-level store/load surface，保留 `phase3.artifacts` 仅作 projection/debug。
- `paper_claim_graph/db/run_control.py`
  - authority 语义改为 `run_manifest_projection_only` / `db_progress_projection`，不再表达 legacy manifest 为正式权威源。
- `paper_claim_graph/run_manifest.py`
  - manifest 默认 run-control 语义改为 debug projection only。
- `paper_claim_graph/phase3/cluster.py`
  - 单论文 / 无 cross-paper comparable pair 时，允许 authoritative final claims 继续进入 report-facing cluster surface，而不是被 Phase3 全部过滤掉。
- `paper_claim_graph/phase3/final_output.py`
  - `final_output` 改为承载 authoritative final claims/evidences/entities，即使这些 claims 被标记为 `relation_authority_lane=excluded`、仅不参与 cross-paper synthesis。
- `schemas/run-control-status.schema.json`
- `schemas/run-resume-plan.schema.json`
  - 接受新的 authority_mode 枚举：`db_progress_projection`、`run_manifest_projection_only`。
- parse authority 样例文件：
  - `paper-assets/8600173d-3f5a-454b-8a18-1616e2f83a74/parse/parse-artifact-manifest.json`
  - `paper-assets/9e4e43f4-9eb4-4a00-b531-bce32dac7826/parse/parse-artifact-manifest.json`
  - `paper-assets/d9d50700-a37f-4efe-857a-06d0ef06ca1c/parse/parse-artifact-manifest.json`
  - 这些样例文件属于 parse authority schema/alignment 产物，本轮一并提交。

## 4. 本轮实际运行的真实命令
- `pytest tests/test_upstream_prd_alignment.py tests/test_phase1_release_fragments.py tests/test_phase2_relation_resolution.py tests/test_phase0_structured_normalization.py`
  - 多轮执行，结果稳定：`31 passed`
- `python -m paper_claim_graph.cli --help`
  - CLI 入口正常
- `python -m paper_claim_graph.cli provider-summary`
  - 确认 L1/L2/OCR/EMBEDDING live route 已配置
- `python -m paper_claim_graph.cli db-check-config`
  - 确认 PostgreSQL 可配置连接
- `python -m paper_claim_graph.cli db-migrations`
- `python -m paper_claim_graph.cli db-migrations --apply`
  - 结果：无额外待应用 migration，`0011` 已处于可识别 migration 集合
- fresh run 失败取证：`python -m paper_claim_graph.cli run-all --input-root paper-assets`
  - `run_id=bcd5103f-66f1-4d1b-b9d5-8cd624355629`
  - 失败：Phase1 authoritative row `entity_registry_claim_links` 缺 `paper_id`
- fresh run 失败取证：同命令再次执行
  - `run_id=3041b6e6-5d2c-4421-82ae-0466793a7fd5`
  - 失败：Phase1 authoritative row `context_claims` 缺 `context_claim_id`
- fresh run 失败取证：同命令再次执行
  - `run_id=7075b5ea-0c4a-4d7a-bd29-01f4aa765ad5`
  - 失败：Phase3 hard gate `P3-G09`
- 失败 run 取证：
  - `python -m paper_claim_graph.cli authoritative-snapshot --run-id 092366d6-d916-4f88-9e15-83d5734d9178`
  - `python -m paper_claim_graph.cli run-status --run-id 092366d6-d916-4f88-9e15-83d5734d9178`
  - `python -m paper_claim_graph.cli run-resume-plan --run-id 092366d6-d916-4f88-9e15-83d5734d9178`
- 最终 fresh run 复验：`python -m paper_claim_graph.cli run-all --input-root paper-assets`
  - 成功 run_id：`58fb784f-7914-4e35-abe2-91d6be9c8751`
- 成功 run 取证：
  - `python -m paper_claim_graph.cli authoritative-snapshot --run-id 58fb784f-7914-4e35-abe2-91d6be9c8751`
  - `python -m paper_claim_graph.cli run-status --run-id 58fb784f-7914-4e35-abe2-91d6be9c8751`

## 5. 本轮验证结果
- 回归测试通过：`31 passed`
- `run-status` / `run-resume-plan` 已接受新 authority_mode 枚举并可正常输出
- fresh run `58fb784f-7914-4e35-abe2-91d6be9c8751` 完整跑到 phase3，`run-status` 显示：
  - `status=completed`
  - `invalid_run=false`
  - `gate_failures=[]`
- 成功 fresh run authoritative snapshot 取证：
  - `final_claim_count=4`
  - `context_claim_count=8`
  - `final_release_check_count=13`
  - `relation_count=0`
  - `cluster_count=4`
  - `cross_paper_contract.status=no_comparable_cross_paper_synthesis_in_authoritative_corpus`
- Phase3 `final-output.json` 结果已不再为空：
  - `summary.claim_count=4`
  - `summary.evidence_count=4`
  - `summary.entity_count=1`
  - `summary.closed_loop_passed=true`
- 这证明：
  - 无可比 cross-paper relation 时，cross-paper synthesis 可为空
  - 但 report-facing authoritative final surface 仍由 Phase1 authoritative final claims/evidences/entities 承载，不再被错误清空

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`9dfca99`
- 回退边界：
  - 回退 `9dfca99`：可恢复到“新 authority_mode schema 不兼容 + 单论文 Phase3 final_output 被清空 + Phase1 authoritative row id fallback 不完整”的状态

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- 根因 1：Phase1 authoritative object rows 假定所有 payload 已带完整 `paper_id` / PRD object id，导致 fresh run 在 object-table 落库时崩溃。
  - 预期消除：Phase1 DB-first persistence 在 context/entity link/final object surfaces 上的落库失败。
- 根因 2：run-control schema 仍只接受旧 authority_mode，导致 manifest 已降级后，`run-status` / `run-resume-plan` 自身不可验证。
  - 预期消除：AUDIT-002 中“debug projection 语义未闭环”的状态命令证据缺口。
- 根因 3：Phase3 把“不可参与 cross-paper synthesis”错误等同于“不可进入 final report-facing authority”，导致单论文 final_output 被清空并触发 `P3-G09`。
  - 预期消除：单论文 / honest sparse relation 情况下 final/report 结果为空的假失败；AUDIT-001 中“未完成 final/relation/report 结果验收”的关键阻断部分得到真实 fresh run 证据。

## 8. 仍未解决的问题 / 风险 / 缺口
- 当前成功 fresh run 是单论文语料，cross-paper relation / controversy 仍然为 0；这次证明了“DB-first authority + no-synthesis contract + final/report 不应被清空”，但还没有证明多论文 comparative corpus 上的 cluster/relation/report 质量。
- `authoritative-snapshot` 的 `phase2_generated_at` 仍为空字符串；不阻断本轮 DB authority 取证，但说明 phase2 authority projection 的时间戳表达仍可继续收敛。
