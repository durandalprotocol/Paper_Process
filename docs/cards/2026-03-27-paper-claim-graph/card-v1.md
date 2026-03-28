# Paper Claim Graph Card v1

## 基本信息

- 主题：`paper-claim-graph`
- 日期：`2026-03-27`
- 类型：feature 架构扫描轻壳 card
- 当前 phase：`feature_arch_scan`
- 当前 mode：`scan`
- PLAN_LOCKED=false

## 当前状态

- 已完成 scan 产物：`architecture-scan-v1.md`
- 已完成 artifacts：`repo-map.json`、`dependency-map.json`、`affected-files.json`
- 当前尚未完成 architecture review
- `selected_option=null`
- 当前**不能进入 execute / replay / test**

## 功能目标摘要

目标是在模板仓库上落地一个面向 `full.md + images/` 的论文 claim graph 批处理系统，覆盖：

1. Phase0 清洗 / 切分 / 表格 / 图注 / chunk
2. Phase1 LLM claims / evidence / entities 提取
3. Phase2 图构建 / 跨论文关系 / 置信传播
4. Phase3 聚合输出 / cluster / 对比矩阵 / 争议报告

## 当前 scan 核心结论

- 当前仓库控制面与文档面已完整，但业务代码仍接近空白。
- 现有可复用基础设施只有：`logs.py`、`validators.py`、`schemas/*`、`openapi/openapi.yaml`、`docs/*`。
- 推荐方案为 **Artifact-First Batch Pipeline**。
- `human_input_doc/*` 中存在 secrets，必须迁移到环境变量 / 本地私有配置。
- 当前 `paper-assets/` 实际只有 10 份论文资产，与“15 篇论文”目标有缺口。

## 当前高风险项

1. secrets 明文存在于需求输入文档
2. 15 篇论文数据入口未闭合
3. 当前无真实 CLI 入口与 run manifest
4. 当前缺少 Phase0~3 Schema 与业务依赖

## 下一步（必须）

1. 进入 `feature_arch_review`
2. 审核 `architecture-scan-v1.md`
3. 选定架构方案并写入 `architecture-review-v1.md`
4. 仅在 review 完成后，才能进入 `feature_plan_draft`

## 关联产物

- `docs/cards/2026-03-27-paper-claim-graph/architecture-scan-v1.md`
- `docs/cards/2026-03-27-paper-claim-graph/artifacts/repo-map.json`
- `docs/cards/2026-03-27-paper-claim-graph/artifacts/dependency-map.json`
- `docs/cards/2026-03-27-paper-claim-graph/artifacts/affected-files.json`
