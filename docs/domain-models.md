# 领域模型

## 核心对象

| 对象 | 来源 | 去向 | 校验 | 日志要求 |
|------|------|------|------|----------|
| `paper_manifest` | CLI corpus loader | `runs/<run_id>/paper-manifest.json` | `paper-manifest.schema.json` | 记录 run_id、paper_count、paper_ids |
| `run_manifest` | `run_manifest.py` | `runs/<run_id>/manifest.json` | `run-manifest.schema.json` | 记录阶段状态、provider_tier、degraded |
| `section` | Phase0 sectioning | Phase1 | `phase0-sections.schema.json` | 记录 paper_id、section_id、heading |
| `table` | Phase0 tables | Phase1 / test | `phase0-tables.schema.json` | 记录 paper_id、table_id、source_lines |
| `figure` | Phase0 figures + optional live OCR | Phase1 / test | `phase0-figures.schema.json` | 记录 paper_id、figure_id、image_paths、extraction_method、provider_tier、degraded |
| `chunk` | Phase0 chunking | Phase1 | `phase0-chunks.schema.json` | 记录 chunk_id、source_type、section_id |
| `claim` | Phase1 claim extraction（heuristic 或 live LLM） | Phase2 / report | `phase1-claims.schema.json` | 记录 extraction_method、provider_tier、degraded、route |
| `evidence` | Phase1 evidence extraction | Phase2 / report | `phase1-evidences.schema.json` | 记录 claim_id、chunk_id、location_hint |
| `entity` | Phase1 entity extraction | Phase2 / report | `phase1-entities.schema.json` | 记录 canonical_name、surface_forms |
| `graph` | Phase2 graph build | Phase3 | `phase2-graph.schema.json` 等 | 记录 `paper/claim/evidence/drug` 节点、边权与 paper linkage |
| `relation` | Phase2 relation resolution | Phase2 confidence / Phase3 | `phase2-relations.schema.json` | 记录跨论文 `EQUIVALENT|SIMILAR`、`relation`、`similarity`、`confidence`、矛盾分析 |
| `claim_confidence` | Phase2 confidence propagation | Phase3 | `phase2-confidence.schema.json` | 记录 `base_confidence`、`final_confidence`、传播收敛与 feedback checks |
| `cluster` | Phase3 clustering | report consumers | `phase3-clusters.schema.json` | 记录 representative、global_confidence、`by_paper[]`、`cross_paper_stats` |
| `matrix` | Phase3 matrix build | report consumers | `phase3-matrix.schema.json` | 记录 clusters × papers × `{stance, confidence}` 视图 |
| `controversy_report` | Phase3 report | report consumers | `phase3-report.schema.json` | 记录跨论文争议两侧、原因、severity 与降级标记 |

## 关系摘要

1. 一个 `run_manifest` 绑定一组 `paper_manifest` paper。
2. 一个 `paper` 会在 Phase0 产出多个 `section`、`table`、`figure` 与 `chunk`；`figure` 可额外携带 live OCR 结构化摘要。
3. `claim` 必须可追溯到 `chunk` 与 `section`，且 root `route` 需要说明是 live 还是 degraded。
4. `evidence` 必须回指 `claim` 与原始 `chunk`。
5. `entity` 由 claims / evidence 聚合而来，并进入 graph。
6. `graph`、`relation`、`claim_confidence`、`cluster`、`matrix`、`controversy_report` 都必须保持 paper 级可追溯性。
