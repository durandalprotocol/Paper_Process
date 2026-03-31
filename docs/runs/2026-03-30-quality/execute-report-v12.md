# execute-report-v12

## 1. 本轮输入需求 / PRD
- 用户要求：继续自动推进；对齐最新 PRD 的受控枚举、输出树与最终报告产物。
- PRD：
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\20260328-quality-v4.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\architecturePRD-v3.md`
  - `E:\Workspace\LLM_process\human_input_doc\20260328-quality_\StorgePRD-v2.md`
- 审计输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\audit-report-v11.md`
- 诊断主计划输入：`E:\Workspace\LLM_process\docs\runs\2026-03-30-quality\diagnosis-report-v8.md`

## 2. 本轮重点目标与对应 audit / diagnosis 输入来源
- 依 diagnosis v8 锁定路径推进：
  1. 统一 authoritative final-claim enum contract；
  2. 用 schema/validator 强拦截非法枚举；
  3. 将 PRD-facing run surface 切到 `run_manifest.json + phase0/phase1a/.../phase3/`；
  4. 补齐 `phase3/final_report.txt`；
  5. 基于新 contract 与新输出树 rerun，并核对 DB authoritative payload 与 dump surface。

## 3. 本轮实际修改的代码范围
- `paper_claim_graph/controlled_enums.py`
  - 新增统一受控枚举归一化层，集中收敛 `claim_type / direction / strength / sig_flag` 到 PRD / Storage PRD 允许集合。
- `paper_claim_graph/phase1/extract_claims.py`
  - Phase1 原始/启发式 claim 生成改为使用新 enum contract；更新 live prompt 的允许值集合。
- `paper_claim_graph/phase1/architecture_pipeline.py`
  - Phase1C/1D authoritative final-claim 投影前统一做 enum 归一化，不再把 legacy values 写入 DB authoritative surface。
- `paper_claim_graph/phase2/relation_resolution.py`
  - Phase2 eligibility / theme fallback 改为消费新 claim_type 语义，不再依赖 `ranking/observation` 旧词表。
- `paper_claim_graph/phase3/cluster.py`
  - Cluster type fallback 改为使用 PRD 枚举集合，消除 Phase3 对 legacy claim_type 的镜像扩散。
- `paper_claim_graph/phase3/final_output.py`
  - 更新 final-output 说明文本，保持 final surface 与 PRD-v4 contract 一致。
- `paper_claim_graph/phase3/final_report.py`
  - 新增 Phase3 人类可读最终报告生成器，输出 `phase3/final_report.txt`。
- `paper_claim_graph/run_manifest.py`
  - run workspace 新增 PRD phase 目录骨架；manifest 正式路径切到 `run_manifest.json`，并兼容回写 `manifest.json`。
- `paper_claim_graph/db/run_control.py`
  - run control 元数据改为引用 `run_manifest.json` 与新的 PRD-facing role 命名。
- `paper_claim_graph/cli.py`
  - Phase1/2/3 完成后新增 PRD-facing export：`phase1a/phase1b/phase1c/phase1n/phase1d/phase1f/phase2/phase3/`。
  - 新增 `phase3/final_report.txt` 导出。
  - 修复 Windows 非法文件名问题：Phase1B cluster recall 导出文件名不再保留 `:`。
  - 更新 Phase1 gate，对新的受控 claim_type / sig_flag 集合做判定。
- `schemas/phase1-extraction.schema.json`
- `schemas/phase1-claims.schema.json`
- `schemas/phase3-clusters.schema.json`
- `schemas/phase3-final-output.schema.json`
  - 为 PRD-facing 关键 surface 增加显式 enum 约束，严格拦截非法枚举。

## 4. 本轮实际运行的真实命令
- `git status --short`
- `git diff --stat`
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/controlled_enums.py paper_claim_graph/phase1/extract_claims.py paper_claim_graph/phase1/architecture_pipeline.py paper_claim_graph/phase2/relation_resolution.py paper_claim_graph/phase3/cluster.py paper_claim_graph/phase3/final_output.py`
- `./.venv/Scripts/python.exe -m compileall paper_claim_graph/cli.py paper_claim_graph/run_manifest.py paper_claim_graph/db/run_control.py paper_claim_graph/phase3/final_report.py`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase1 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli phase2 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a && ./.venv/Scripts/python.exe -m paper_claim_graph.cli phase3 --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -m paper_claim_graph.cli run-status --run-id 26aae9f0-0558-4598-920e-fcfaff352f1a`
- `./.venv/Scripts/python.exe -c "...enum scan over graph/phase2 + reports/phase3..."`
- `./.venv/Scripts/python.exe -c "...DB payload vs dumped artifact equality check..."`
- `./.venv/Scripts/python.exe -c "...phase directory existence check..."`

## 5. 本轮验证结果
### 5.1 authoritative enum contract
- `runs/26aae9f0-0558-4598-920e-fcfaff352f1a/graph/phase1/phase1d.json` enum 违规为 `0`。
- rerun 后再次扫描：
  - `graph/phase2/graph.json` enum 违规为 `0`
  - `reports/phase3/clusters.json` enum 违规为 `0`
  - `reports/phase3/final-output.json` enum 违规为 `0`

### 5.2 PRD-facing 输出树
- 已生成：`runs/26aae9f0-0558-4598-920e-fcfaff352f1a/run_manifest.json`
- 已生成 phase 目录：`phase0/ phase1a/ phase1b/ phase1c/ phase1n/ phase1d/ phase1f/ phase2/ phase3/`
- 已生成：`runs/26aae9f0-0558-4598-920e-fcfaff352f1a/phase3/final_report.txt`

### 5.3 DB authoritative payload vs dump surface
- 直接对比 DB 与 dump（去掉 `authority` 元数据后）：
  - `phase1`：3 篇 paper extraction 全量一致
  - `phase2`：`graph / relations / confidence` 全量一致
  - `phase3`：`clusters / matrix / controversy-report / review-report / final-output` 全量一致
- 结果：`overall True`

## 6. 本轮 commit hash 与回退点说明
- 代码提交：`edebe5a`（`align quality outputs with PRD enum and phase layout`），回退到该提交可撤销本轮 PRD 输出树 / 受控枚举 / final_report 代码改动。
- 报告提交：`9ac98ae`（`record execute v12 validation evidence`），仅回填/更新 `execute-report-v12.md`，不包含代码改动；审计对账时应把它视为文档边界而非实现边界。

## 7. 本轮修了哪些根因、预期会消除哪些下游症状
- root_cause_1（diagnosis v8 step_1 + step_2）
  - authoritative final-claim enum contract 已上移到 Phase1 投影链，并由 schema 强约束。
  - 预期消除：`QV4-enum-schema-violations-still-present-in-final-surface` 以及其在 Phase2/Phase3 的镜像扩散。
- root_cause_2（diagnosis v8 step_3 + step_4）
  - PRD-facing 输出树已新增 `run_manifest.json + phase0/phase1a/.../phase3/`，并补齐 `phase3/final_report.txt`。
  - 预期消除：`PRD-output-tree-not-aligned-with-architecture-and-storage-prd`。
- root_cause_0（diagnosis v8 总根因）
  - DB-first cutover 已从 persistence layer 推进到 normalization/export contract，DB authoritative truth 与 PRD-facing dump 已重新对齐。

## 8. 本轮仍未解决的问题 / 风险 / 缺口
- 为补齐 `phase0/` PRD 目录，本轮曾误触发一次 `phase0 --input-root paper-assets` 对整个输入集的重建；随后已把 `run_manifest.json` 恢复到本轮目标三篇论文，并保留目标 run 的 Phase1/2/3 authoritative 结果不变。
- `run-status` 的 DB progress 元数据层仍保留这次 phase0 误触发带来的 10-paper 读数残留；这不影响本轮已核对通过的 Phase1/2/3 authoritative payload 与 dump surface 一致性，但说明 run-control 元数据清理仍非完全最优。
