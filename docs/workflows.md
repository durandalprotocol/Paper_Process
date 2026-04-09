# 工作流

## 总流程

```text
init
  -> feature_intake
     -> feature_arch_scan
     -> feature_arch_review
     -> feature_plan_draft
     -> plan_locked
     -> replay_build
     -> replay_locked
     -> executing
     -> testing
     -> mcp_review
     -> done
  -> debug_plan
     -> executing
     -> testing
  -> ask
```

## 主 / 子 agent 规则

### 主 agent（python）
只负责：
- 接收用户意图
- 维护 `.opencode/runtime/current-phase.json`
- 判断是否需要创建 / 定位 card 目录
- 决定是否允许 ask
- 选择子 agent 或 phase 工具
- 原生委派子 agent
- 审查结果
- 决定下一步

不负责：
- 代写 feature/debug 正式计划正文
- 代写执行报告
- 代写测试报告
- 把自己的摘要当作正式 card 或正式业务产物

### 子 agent
- `python-ask`：只读回答
- `python-init`：初始化基线
- `python-feature-plan`：分别承接 feature scan / draft 两次原生委派，并延续同一 card 工作流
- `python-replay-build`：基于真实来源构建 replay 资产、数据来源卡与 regression profile
- `python-debug-plan`：排障规划 + card
- `python-execute`：按锁定 card + replay 资产做小步落地与小步回归 + `execute-report-vN.md`
- `python-test`：按锁定 card 做非 replay 真实验证 + `test-report-vN.md`

## Feature 状态机

```text
feature_intake
  -> feature_arch_scan
  -> feature_arch_review
  -> feature_plan_draft
  -> plan_locked
  -> replay_build
  -> replay_locked
  -> executing
  -> testing
  -> mcp_review
  -> done
```

### 各阶段职责

#### feature_intake
- 主 agent 判断用户属于“功能规划 / 功能变更”
- 创建或定位 card 目录
- 初始化 phase 基线

#### feature_arch_scan
- 主 agent 原生委派 `python-feature-plan`
- 这是 feature 阶段唯一允许全仓扫描的阶段
- 必须生成：
  - `architecture-scan-vN.md`
  - `artifacts/repo-map.json`
  - `artifacts/dependency-map.json`
  - `artifacts/affected-files.json`
  - 可选：轻壳 `card-vN.md`

#### feature_arch_review
- 主 agent 审核 `architecture-scan-vN.md`
- 必要时向用户确认
- 写入 `architecture-review-vN.md`
- 选中 `selected_option`

#### feature_plan_draft
- 主 agent 再次原生委派 `python-feature-plan`
- 禁止 repo-wide rescan
- 基于已确认架构与当前 card 目录中的已有产物补全或升级正式 `card-vN.md`
- 必须写出 `artifacts/validation-targets.json`
- 完成 `PLAN_LOCKED` 校验

#### plan_locked
- 正式 card 锁定
- 允许进入 replay_build

#### replay_build
- 主 agent 原生委派 `python-replay-build`
- 必须生成：
  - `replay-plan-vN.md`
  - `replay-sources-vN.md`
  - `replay-report-vN.md`
  - `artifacts/regression-profile.json`
  - `artifacts/replay/*`

#### replay_locked
- 主 agent 审核 replay 来源、覆盖范围、不覆盖项与 regression profile
- 只有 `replay_locked=true` 才允许 execute

#### executing
- 允许 `python-execute`
- 必须回写 `execute-report-vN.md`
- 每完成一组强相关改动，必须立即做最小相关真实回归
- 若涉及 UI / 交互 / CLI 可见行为，必须立即做对应真实入口验证
- 若 execute 新增 DB foundation CLI，可用非交互命令必须立即写回 validation-targets / git-management / execute-report
- 若 execute 新增 runner/control CLI，必须显式写明 authority mode（`db_progress` vs `legacy_manifest`）与 truth boundary

#### testing
- 允许 `python-test`
- 必须回写 `test-report-vN.md`
- 必须使用非 replay 真实数据
- replay 结果只能作为参考，不得作为最终结论

#### mcp_review
- 仅当任务要求真实 UI / 交互验收时进入

## Ask 默认策略

ask 默认不调用。
只有以下情况允许：
- 用户明确要求
- scan 后仍无法定夺
- 需要仓库外最佳实践

若 ask 被调用：
- 主 agent 必须把有效结论沉淀为 `ask-notes-vN.md`
- `plan_locked` 后默认禁止 ask

## Card 工作流

1. Feature / Debug 创建或升级：`docs/cards/YYYY-MM-DD-[topic]/`
2. card 目录统一收纳：scan / review / ask / replay / execute / test / artifacts
3. 只有最新 `card-vN.md` 能进入 execute / test
4. 最新 `card-vN.md` 必须包含 `PLAN_LOCKED=true`
5. execute / test 必须先做 card 校验，并确认 `artifacts/validation-targets.json` 已存在

## 当前绑定 authority 指针（2026-03-30 replan）

- 当前 execute authority: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- 当前 validation bridge: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/validation-targets.json`
- 当前 acceptance contract: `docs/cards/2026-03-30-all-llm-v2-v3-replan/artifacts/human-acceptance-contract.json`
- 当前 git management: `docs/cards/2026-03-30-all-llm-v2-v3-replan/git-management-v1.md`
- 旧 `2026-03-29-phase0-2-quality-upgrade` card 不再是当前执行 authority

## 文档优先规则

所有变更统一遵循：
1. README / AGENTS / ENVIRONMENT / docs
2. Schema / OpenAPI
3. 代码
4. 日志 / 校验接入
5. 真实命令测试
