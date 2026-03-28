# PRD Refactor Scan Shell Card v1

## 0. 元信息

| 项目 | 值 |
|------|----|
| workflow | `feature_change` |
| 当前 phase | `feature_arch_scan` |
| 当前 mode | `scan` |
| card 路径 | `docs/cards/2026-03-28-prd-refactor/card-v1.md` |
| architecture scan | `docs/cards/2026-03-28-prd-refactor/architecture-scan-v1.md` |
| repo map | `docs/cards/2026-03-28-prd-refactor/artifacts/repo-map.json` |
| dependency map | `docs/cards/2026-03-28-prd-refactor/artifacts/dependency-map.json` |
| affected files | `docs/cards/2026-03-28-prd-refactor/artifacts/affected-files.json` |
| primary authority | `human_input_doc/architecturePRD.md` |
| history-only inputs | `docs/cards/2026-03-27-quality-reclaim/*`、`docs/cards/2026-03-27-paper-claim-graph/architecture-scan-v1.md` |
| selected_option | `null` |
| PLAN_LOCKED | `false` |

## 1. 当前状态

1. scan 已完成，正式扫描正文见 `architecture-scan-v1.md`。
2. 本卡仅是 **scan shell**，不是 draft plan，也不是 locked card。
3. 旧 quality-reclaim 方向已被降级为历史/诊断输入，不再作为实现 blueprint。

## 2. 进入 `feature_arch_review` 的 review 焦点

1. 确认是否选择 `architecture-scan-v1.md` 推荐的 **候选 B**。
2. 确认 target architecture 只保留 **L1 / L2** 两层模型架构。
3. 确认删除 `L3`、`private-config-bridge` 与其他 obsolete compatibility code/doc。
4. 确认默认并发目标 `32`、mandatory timeout、必要时网络线程层 `128`。
5. 确认文档清洗必须发生在 `L0 / Phase0`，并以 PRD `prepared.md` 组装路径为 canonical design。
