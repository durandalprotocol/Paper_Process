# 模块依赖关系

## 分层

| 层级 | 组件 | 说明 |
|------|------|------|
| 文档层 | `README.md` `ENVIRONMENT.md` `docs/*` `docs/cards/*` | 先定义边界，再落代码 |
| 合同层 | `schemas/*.schema.json` `validators.py` | typed artifacts 与 manifest 校验 |
| 基础设施层 | `logs.py` `paper_claim_graph/config.py` `paper_claim_graph/run_manifest.py` | 配置读取、manifest、日志 |
| 入口层 | `paper_claim_graph/cli.py` | 统一 phase0 / phase1 / phase2 / phase3 / run-all 命令 |
| Phase0 | `phase0/clean.py` `sectioning.py` `tables.py` `figures.py` `chunking.py` | 从真实 paper-assets 生成基础 artifacts |
| Phase1 | `phase1/extract_claims.py` `extract_evidence.py` `extract_entities.py` `dedupe.py` | 从 validated phase0 artifacts 生成抽取结果 |
| Phase2 | `phase2/build_graph.py` `relation_resolution.py` `confidence.py` | 汇总 claims/evidences/entities 为 graph，补齐跨论文关系与置信传播 |
| Phase3 | `phase3/cluster.py` `matrix.py` `report.py` | 输出 clusters / matrix / controversy report 正式合同 |
| Provider 路由层 | `providers/llm_router.py` `providers/ocr_router.py` `providers/openai_compatible.py` `providers/gemini_native.py` | 负责按 provider/base_url surface 选择 SDK、封装 live 调用、降级与安全失败，不写 secret |

## 关键依赖关系

| 组件 | 依赖 | 输出 |
|------|------|------|
| `cli.py` | `config.py` `run_manifest.py` `logs.py` `validators.py` + 各 phase 模块 | `runs/<run_id>/` |
| `config.py` | 环境变量 + repo 外私有配置 | provider tier 摘要、degraded 决策 |
| `run_manifest.py` | `validators.py` + `run-manifest.schema.json` | `runs/<run_id>/manifest.json` |
| `phase0/*` | `paper-assets/*/content/content.json` `full.md` `layout.json` `images/*` `parse-artifact-manifest.json` + `ocr_router.py` / `openai_compatible.py` / `gemini_native.py` | `sections/chunks/tables/figures.json` |
| `phase1/*` | validated phase0 artifacts + `llm_router.py` / `openai_compatible.py` / `gemini_native.py` | `claims/evidences/entities.json` |
| `phase2/*` | validated phase1 artifacts | `graph/relations/confidence.json`（含跨论文关系、边权与 feedback checks） |
| `phase3/*` | validated phase1 + validated phase2 artifacts | `clusters/matrix/controversy-report.json` |

## 数据边界

1. 原始输入只能来自 `paper-assets/`
2. 运行输出只能写入 `runs/<run_id>/`
3. 下游 phase 只能消费上游 validated artifacts
4. provider router 与 live client 只能返回结构化 route 决策、`sdk_family`、调用摘要与降级信息，不能落盘 secret
5. 不能把“模型名含 gemini”当成绝对路由规则；必须结合 provider / base_url compatibility 判定 Gemini SDK vs OpenAI SDK
