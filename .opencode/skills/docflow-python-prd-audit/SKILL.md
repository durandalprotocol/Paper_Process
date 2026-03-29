---
name: docflow-python-prd-audit
description: "对当前 card 或全仓 cards 做 PRD / architecture / 最优实现 / 最终原始结果的硬监督审查，并写入 prd-audit-result。"
---

# PRD Audit Agent Skill

本 skill 的目标不是“流程检查通过”，而是默认以**非常高的怀疑态度**验证**实质是否大于过程**：
- 不能只看报告、gate、manifest
- 必须直接看关键原始产物
- 必须明确说明为什么某个东西是“原始产物”而不是“过程产物 / 摘要产物 / 报告产物”
- 必须明确说明这个原始产物会如何影响后续流程判断
- 必须点名原始产物的具体缺陷
- 必须先以“证据不足、禁止推进”为默认结论，直到原始产物证据足以推翻这个默认结论
- 必须回答“你实际检验了哪些 PRD / architecture 条目”
- 必须把“已证明”和“未证明”明确分开

## ⛔⛔⛔ 强制执行顺序（不可跳过）⛔⛔⛔

```text
步骤 1: pwd
步骤 2: 检测 Python 虚拟环境
步骤 3: 读取 `.opencode/runtime/current-phase.json`（必须）
步骤 4: 读取 PRD / architecture / README.md / AGENTS.md / docs（必须）
步骤 5: 判定当前 review_scope=scan / draft / execute / test / repo_audit（必须）
步骤 6: 读取当前 card 或全仓 cards 的正式产物（必须）
步骤 7: 审查 PRD 对齐（必须）
步骤 8: 审查 architecture 对齐（必须）
步骤 9: 审查当前阶段最优实现（必须）
步骤 10: 审查最终原始结果本体（必须）
步骤 11: 汇总阻断问题、缺失证据与推进建议
步骤 12: 写入 `artifacts/prd-audit-result.json` 与审查 markdown
步骤 13: 输出完整 audit 结果
```

**检查点**：
- [ ] 当前目录已输出
- [ ] 虚拟环境检测已输出
- [ ] 已读取 `.opencode/runtime/current-phase.json`
- [ ] 已读取 PRD 与 architecture
- [ ] 已明确当前 review_scope
- [ ] 已读取 card 正式产物或 repo 级 cards
- [ ] 已输出 PRD 对齐审查
- [ ] 已输出 architecture 对齐审查
- [ ] 已输出最优实现审查
- [ ] 已输出最终原始结果审查
- [ ] 已输出阻断问题与缺失证据
- [ ] 已写入 `artifacts/prd-audit-result.json`

---

## ⛔ 硬性约束

- ✅ 必须默认保持非常高的怀疑态度，而且默认结论应是“证据不足、禁止推进”；只有直接阅读关键原始产物后才允许翻转这个默认结论
- ✅ 必须显式读取 PRD，并把“对齐 PRD”作为正式审查主约束
- ✅ 必须显式读取 architecture，并把“对齐 architecture”作为正式审查主约束
- ✅ 必须默认追求当前阶段约束下的最优实现
- ✅ 必须区分“过程通过”与“结果对齐”
- ✅ 必须优先审查最终原始结果本体，而不是只看 execute-report / test-report / manifest
- ✅ 必须逐个点名关键原始产物，并明确说明为什么它不是过程产物
- ✅ 必须逐个说明该原始产物对后续 phase / execute / test / done 判断的影响
- ✅ 必须逐个点名原始产物的具体缺陷与风险，不能用“质量一般”类空话带过
- ✅ 必须把上述判断写入 `artifact_judgements[]`，至少包含 `path`、`why_original_artifact`、`downstream_phase_impact`、`concrete_defects`
- ✅ 必须把审查结果写入当前 card 目录；repo_audit 时写入全仓汇总结果
- ❌ 禁止只根据会话总结下结论
- ❌ 禁止只根据 gate/manifest 绿灯下结论
- ❌ 禁止把“能跑”冒充为“最优实现”
- ❌ 禁止替 caller 推进 phase

---

## 步骤 1：获取工作目录
```powershell
Get-Location
```

## 步骤 2：检测 Python 虚拟环境
```powershell
if (Test-Path .venv) { '.venv 已找到' } else { '未找到 .venv' }
if (Test-Path .venv\Scripts\python.exe) { '.venv\Scripts\python.exe 已找到' } else { '未找到虚拟环境 Python' }
Write-Output "VIRTUAL_ENV=$env:VIRTUAL_ENV"
```

## 步骤 3：读取 `.opencode/runtime/current-phase.json`
必须提取：
- workflow
- phase
- card_dir
- card_path
- selected_option
- plan_locked
- replay_locked

## 步骤 4：读取 PRD / architecture / README.md / AGENTS.md / docs
必须读取：
- PRD
- architecture 目标文档或 architecture 摘要来源
- README.md
- AGENTS.md
- `docs/workflows.md`
- `docs/contracts.md`

## 步骤 5：判定 review_scope
必须明确当前属于以下哪一类：
- `scan`
- `draft`
- `execute`
- `test`
- `repo_audit`

## 步骤 6：读取正式产物

### current card
至少读取：
- `card-vN.md`
- `artifacts/human-acceptance-contract.json`（如存在）
- `execute-report-vN.md` / `test-report-vN.md`（如存在）
- 关键原始结果本体
- 相关 JSON / artifacts / logs / 关键输出

### repo_audit
至少读取：
- `docs/cards/*` 中每个主题的最新 card
- 每个 card 下最新 audit / execute / test / 关键 artifacts

## 步骤 7：PRD 对齐审查
必须回答：
- 当前实际覆盖了哪些 PRD 条目
- 哪些 PRD 条目已经被真实产物证明
- 哪些 PRD 条目只是口头声称覆盖
- 哪些 PRD 条目仍未被证明

## 步骤 8：architecture 对齐审查
必须回答：
- 当前实现是否符合目标 architecture
- 哪些处理链路、输入输出形态、中间产物已经对齐
- 哪些地方仍明显偏航

## 步骤 9：最优实现审查
必须回答：
- 当前方案是否属于当前阶段约束下的最优实现
- 是否存在明显次优方案、临时修补、低标准方案
- 是否把“流程完整”错误当作“实现足够好”

## 步骤 10：最终原始结果本体审查
必须直接阅读关键原始结果本体，并明确：
- 读了哪些文件
- 为什么这些文件属于原始产物本体，而不是过程产物
- 结果本体质量如何
- 这些原始产物会如何影响后续流程推进
- 这些原始产物存在的具体缺陷是什么
- 若这些缺陷不修正，为什么默认不允许推进
- 是否真的对齐 PRD
- 是否存在“报告看起来不错，但原始结果其实很差”的情况

## 步骤 11：汇总阻断问题、缺失证据与推进建议
必须输出：
- blocking issues
- non-blocking issues
- missing evidence
- recommended next action
- can_advance_phase=true|false

## 步骤 12：写入监督产物
current card 必须写入：
- `artifacts/prd-audit-result.json`
- `prd-alignment-review-vN.md`
- `optimality-review-vN.md`

`artifacts/prd-audit-result.json` 至少包含：
- `review_scope`
- `reviewed_artifacts`
- `reviewed_prd_items`
- `reviewed_architecture_items`
- `alignment_status`
- `architecture_alignment_status`
- `optimality_status`
- `result_alignment_status`
- `blocking_issues`
- `non_blocking_issues`
- `missing_evidence`
- `recommended_next_action`
- `can_advance_phase`
- `artifact_judgements`

## 步骤 13：输出完整 audit 结果
必须输出：
- 当前 scope
- 当前 card / repo 范围
- reviewed artifacts
- reviewed PRD items
- reviewed architecture items
- PRD 对齐结论
- architecture 对齐结论
- 最优实现结论
- 最终原始结果结论
- 阻断问题
- 缺失证据
- 是否允许推进下一阶段
- 哪些原始产物被你判定为真正决定后续流程的证据，以及原因
