# Replay Sources v1 — PRD Refactor

## 0. 元信息

| 项目 | 值 |
|------|----|
| card | `docs/cards/2026-03-28-prd-refactor/card-v2.md` |
| phase | `replay_build` |
| selected option | `Option B — PRD-aligned clean-slate refactor on top of current infra` |
| source policy | `只使用真实来源；禁止 fake mock；legacy claims 不是 canonical source` |

## 1. 真实来源登记表

| replay 资产 | 来源类型 | 真实来源位置 | 裁剪/录制方式 | 绑定的业务对象 | 覆盖范围 | 不覆盖项 |
|-------------|----------|--------------|---------------|----------------|----------|----------|
| `artifacts/replay/input-corpus.json::single_paper_live_smoke` | `paper-assets + runs` | `paper-assets/6b096273-6ddd-406f-838d-753be2b99ff0/*` + `runs/0d52e858-37e8-46ca-966a-a3757d6601b9/*` | 不复制业务内容；在 card 下登记 paper_id、DOI、输入路径、历史 run 绑定 | 单篇 `phase0 -> phase1 -> phase2/3` smoke | Group C/D 的单篇真实回归、source binding、闭环结构 | 不覆盖大样本统计、不覆盖 release gate |
| `artifacts/replay/input-corpus.json::three_paper_structural` | `paper-assets + runs` | `paper-assets/{017e8499...,047df938...,421d9bad...}/*` + `runs/e5aebae5-c803-4535-a878-0d7bbbfb1c77/*` | 选取真实 3-paper 子集，保留真实 paper ids 与历史 3-paper run 证据 | `run-all --paper-limit 3` 对应的最小 multi-paper lane | Group E 三篇结构完整性回归、graph/report artifact 存在性 | 不覆盖 live provider acceptance，不覆盖质量阈值统计 |
| `artifacts/replay/input-corpus.json::phase0_five_paper_baseline` | `paper-assets + runs` | `paper-assets/{017e8499...,047df938...,421d9bad...,43f27450...,6b096273...}/*` + `runs/bf503d9a-d102-446d-8297-83fe4fa5e399/*` + `runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/*` | 固化真实 5-paper 批次与两组 phase0 历史 telemetry，不复制输入正文 | Phase0 并发、visual-heavy、image-heavy 真实批次 | Phase0 canonical assembly / concurrency / visual path 的 execute 快检参考 | 不覆盖 phase1~3，不覆盖 formal latency 结论 |
| `artifacts/replay/historical-runs.json::live_end_to_end_reference` | `runs` | `runs/0d52e858-37e8-46ca-966a-a3757d6601b9/{manifest.json,paper-manifest.json,logs/.../index.json}` | 仅登记 run 元数据、phase 覆盖、metrics、artifact paths | 真实单篇全流程 run | 端到端 artifact 路径、L2 路由、phase2/3 结构输出参考 | 旧架构输出不可作为新 canonical golden |
| `artifacts/replay/historical-runs.json::live_phase0_reference` | `runs` | `runs/bf503d9a-d102-446d-8297-83fe4fa5e399/*`、`runs/9f94ab67-f25f-4522-a09e-dfaf3a2df073/*` | 记录 paper_count、duration、concurrency、phase0 gate metrics | 真实 5-paper phase0 批次 | Phase0 并发/图表压力参考、live OCR route 参考 | 不覆盖 phase1 timeout / retry / release gate |
| `artifacts/replay/historical-runs.json::invalid_run_reference` | `runs` | `runs/63aba991-68de-444c-ba3e-fdf0fa74671a/{manifest.json,paper-manifest.json,logs/.../index.json}` | 记录 `invalid_run=true`、`blocked_after_phase=phase1`、`gate_failures=[P1-G06]` | invalid-run / quality gate stop path | execute 后 manifest/log contract 是否仍能表达 gate block | 旧 gate code 不能直接等价新 gate 阈值 |
| `artifacts/replay/telemetry-contract.json` | `repo-source + runs` | 当前 locked card、validation targets、git management + 上述真实 runs | 只提取 manifest/log 需要保留或补齐的字段 contract | manifest、logs、validator、CLI contract | timeout / retry / concurrency / invalid_run evidence 设计输入 | 不代表这些指标已经正式通过 |
| `artifacts/replay/coverage-matrix.json` | `repo-source` | `card-v2.md`、`validation-targets.json`、`git-management-v1.md` | 从 locked plan 抽取 Group A-F -> replay check 映射 | execute 节奏与 replay 节奏 | 让主 agent 审核 replay 是否覆盖 execute 高频回路 | 不替代 execute-report / test-report |

## 2. 关键真实来源摘要

### 2.1 真实 paper-assets

| paper_id | DOI | PMCID | 主要证据 |
|----------|-----|-------|----------|
| `6b096273-6ddd-406f-838d-753be2b99ff0` | `10.1097/MD.0000000000047994` | `PMC12991648` | `content/content.json`、`parse/mineru/full.md`、`layout.json`、11 images、真实全流程 run 绑定 |
| `017e8499-ef4b-4594-a8b9-41f53cb4e00a` | `10.1002/14651858.CD011851.pub3` | `PMC10966941` | 113 images、phase0 heavy visual / long guidance-like corpus |
| `047df938-9adf-4249-b4ff-f329659c4149` | `10.1016/j.obpill.2026.100254` | `PMC12997229` | 10 images、recommendation-heavy long-form text |
| `421d9bad-3da5-45d1-80d4-fe7358168e7e` | `10.1016/j.xcrm.2026.102614` | `PMC13006432` | 9 images、medium-complexity systematic analysis |

### 2.2 真实 historical runs

| run_id | 性质 | 真实作用 |
|--------|------|----------|
| `0d52e858-37e8-46ca-966a-a3757d6601b9` | 单篇真实全流程 | 给单篇 lane 提供真实 phase0~3 artifact / log / manifest 证据 |
| `bf503d9a-d102-446d-8297-83fe4fa5e399` | 5 篇真实 live phase0 batch | 给 Phase0 并发、image-heavy、provider-summary 提供 live 参考 |
| `9f94ab67-f25f-4522-a09e-dfaf3a2df073` | 5 篇真实 live phase0 batch（另一轮） | 给 Phase0 另一组时长/批次证据，避免单 run 偏差 |
| `e5aebae5-c803-4535-a878-0d7bbbfb1c77` | 3 篇 degraded end-to-end run | 给三篇结构 lane 提供非 live 但真实的完整 artifact 证据 |
| `63aba991-68de-444c-ba3e-fdf0fa74671a` | invalid-run run | 给 blocked path / gate failure / invalid_run 语义提供真实参考 |

## 3. 来源边界结论

1. 当前 replay 资产全部可回链到真实 `paper-assets` 或真实 `runs/*`。
2. 当前没有使用 db / API 录包 / UI 录屏，因为本卡锁定计划的 execute 高频回归主要是 CLI + 文件契约；`mcp_required=false`。
3. legacy `paper-assets/*/claims/claims.json` 被明确排除在 canonical replay source 之外。
4. 历史 runs 只作为**裁剪、选择、结构参考、telemetry 参考**，不作为新架构权威输出。

## 4. 结论

真实来源闭环成立，可用于当前 card 的 replay build 审核。

## 检查点

- [x] 已按 replay 资产逐项登记真实来源
- [x] 已说明裁剪/录制方式
- [x] 已说明每个来源绑定的业务对象
- [x] 已说明覆盖范围与不覆盖项
- [x] 已排除 fake mock 与 legacy claims 作为 authority
