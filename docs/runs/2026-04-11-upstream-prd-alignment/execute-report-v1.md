# Execute Report v1

## 1. 本轮输入需求 / PRD
- 任务：`upstream-prd-alignment`
- 读取运行态：`.opencode/runtime/current-phase.json`
- 读取上游控制/PRD文档：
  - `human_input_doc/2026-04-01-architect-addition/index.md`
  - `human_input_doc/2026-04-01-architect-addition/acceptance-standards.md`
  - `human_input_doc/2026-04-01-architect-addition/shared-semantics.md`
  - `human_input_doc/2026-04-01-architect-addition/object-lifecycle-table.md`
  - `human_input_doc/2026-04-01-architect-addition/PSQL-Schema-Registry.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperIntake/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperIntake/PaperIntake-paper-retrieval.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperIntake/PaperIntake-content-acquisition.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PluginPreprocess/PluginPreprocess-asset-normalization.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/index.md`
  - `human_input_doc/2026-04-01-architect-addition/PaperParse/PaperParse-mineru-structured-extraction.md`

## 2. 本轮重点目标与输入来源
- 本轮没有上游 `audit-report` / `diagnosis-report`，直接按用户要求从 upstream chain 开始执行。
- 本轮优先修复的根因：`PaperIntake -> PluginPreprocess -> PaperParse` 之间仍在直接依赖文件系统存在性和乐观状态，而不是依赖正式 DB 对象与完整 parse authority 校验。
- 重点约束来源：
  - `数据库是唯一正式转递源`
  - `runs/ 只用于 debug/audit`
  - MinerU authority 必须显式覆盖 `full.md / content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/`
  - `parse_status` / `reuse_decision` / `parse_reuse_candidate` 必须真实反映当前状态

## 3. 本轮实际修改的代码范围
- `server/domain/enums/upstream.py`
- `server/domain/contracts/upstream_repository.py`
- `server/infrastructure/db/repositories/upstream_authority.py`
- `server/stages/paper_intake/service.py`
- `server/stages/plugin_preprocess/service.py`
- `server/stages/paper_parse/service.py`
- `tests/test_upstream_prd_alignment.py`

## 4. 本轮实际运行的真实命令
- `python -m unittest tests.test_upstream_prd_alignment`
- 一次临时 Python smoke command：构造完整 `paper-assets/{paper_id}` 样本，调用 `ArchitectAdditionPipeline.seed_upstream_authority(...)`，核查 `parse_status / reuse_decision / parse_reuse_candidate / structured_files`

## 5. 本轮验证结果
- 单元验证：3/3 通过。
  - `PaperIntake` 对 full-text paper 不再预写 `parse_status=reused`，改为 `pending`
  - `PluginPreprocess` 对仅有目录但 bundle 不完整的场景不再误判 `parse_reuse_candidate=true`
  - `PaperParse` 在 local reuse 路径会补齐正式 parse manifest，并回写 `parse_status=reused`
- smoke 验证结果：
  - `reuse_decision=reuse_existing_bundle`
  - `parse_reuse_candidate=true`
  - `parse_status=reused`
  - `parse_bundles_mineru_structured_extraction.structured_files` 已显式索引 `content_list_v2 / flat_content_lists / layout / model_jsons / images_dir / full_markdown`

## 6. 本轮 commit hash 与回退点说明
- 实现提交：`e43718417f73b0f38edd0bce243b1b03ae3e1f23`
- 回退点：回退到该 commit 可完整撤销本轮 upstream handoff 对齐改动

## 7. 本轮修复的根因与预期消除的下游症状
- 根因 1：`PaperIntake` 在内容刚发现 PDF 时就提前把 parse 标成 `reused`
  - 已修复为 full-text 初始状态写 `pending`
  - 预期消除：run link 中 parse 状态虚假提前完成
- 根因 2：`PluginPreprocess` 只看 parse 目录存在，不看 authority 完整性，也不从正式 content 对象读取输入
  - 已改为从 `paper_contents_content_acquisition` 取正式输入，并显式校验 bundle 完整性后才允许 reuse
  - 预期消除：`parse_reuse_candidate=true` 但 bundle 缺 `*_content_list.json` / `*_model.json` / `images/` 的误放行
- 根因 3：`PaperParse` 仍直接靠本地路径和临时 manifest 工作，reuse 路径也不会回写规范化 parse manifest
  - 已改为从 `parse_input_manifests_asset_normalization` 读取正式输入，并在 reuse / live parse 两条路径都写出规范化 parse manifest
  - 预期消除：downstream 只能靠目录猜 bundle、manifest 无法区分 structured authority 组成、reuse 后 DB/manifest 状态漂移

## 8. 仍未解决的问题 / 风险 / 缺口
- 本轮只覆盖了 upstream 三段：`PaperIntake / PluginPreprocess / PaperParse`；`StructuredPreprocess` 以下仍需继续对齐并复核。
- `PaperParse` 在 `parse_not_eligible` 时仍以异常退出当前调用，编排器层尚未做“abstract-only paper 正常跳过 parse”的更完整分流收敛。
- PostgreSQL 真实链路本轮未跑在线 DB 写入验证；本轮已覆盖 in-memory 回归和真实 pipeline smoke，但 audit 仍需独立复核 postgres 路径。 
