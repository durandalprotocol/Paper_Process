# Troubleshooting

## 常用排查命令

```powershell
rg -n "PLAN_LOCKED|replay_locked|replay_build|replay_card_path|regression_profile_path|real_data_sources_confirmed|ask_allowed|validation-targets|debug_plan|executing|testing|feature_arch_scan|feature_plan_draft" README.md ENVIRONMENT.md AGENTS.md docs .opencode
Get-Content .opencode\runtime\current-phase.json
Get-ChildItem docs/cards -Recurse -File -ErrorAction SilentlyContinue
```

## 常见问题

### 1. 还在 feature_arch_scan，却误进 execute / test
检查：
- `.opencode/runtime/current-phase.json` 中 `phase` 是否仍是 `feature_arch_scan`
- `allowed_next_agents` 是否包含了不该允许的 agent
- 最新 `card-vN.md` 是否其实还没 `PLAN_LOCKED=true`
- `replay_locked` 是否被错误写成 `true`

### 2. 为什么看不到显式 delegation
检查：
- 当前是否仍在使用旧版文档或旧的 agent 指令
- `python` 主 agent 是否直接委派到了 `python-feature-plan` / `python-replay-build`
- `.opencode/plugins/phase-guard.ts` 是否仍只保留 `phase_update`，而不是偷偷做子会话编排
- 是否错误地把插件返回信息当成 delegation 证据

### 3. replay_build 完成后还是进不了 execute
检查：
- 当前 `phase` 是否已经推进到 `replay_locked`
- `replay_locked` 是否为 `true`
- `real_data_sources_confirmed` 是否为 `true`
- 当前 card 目录中的 `artifacts/validation-targets.json` 是否存在
- `replay_card_path` 是否指向当前 card 目录中的 `replay-sources-vN.md`
- `regression_profile_path` 是否存在且可读

### 4. compact 后主线丢失
检查：
- `compaction.ts` 注入的 resume 指针是否完整
- 当前 card 目录中是否存在 `architecture-scan-vN.md` / `architecture-review-vN.md` / `card-vN.md`
- 若已进入 replay_build 之后，是否存在 `replay-sources-vN.md` / `replay-report-vN.md` / `artifacts/regression-profile.json`
- 恢复时是否先读取了 `current-phase.json` 和 card 目录最新产物

### 5. ask 被错误调用
检查：
- `ask_allowed` 是否应为 `false`
- 当前 phase 是否已进入 `plan_locked` / `replay_build` / `replay_locked` / `executing` / `testing`
- 主 agent 是否遵守“ask 默认不走”的规则

### 6. execute 把 replay 当成最终测试结论
检查：
- `execute-report-vN.md` 是否把 replay pass 写成最终验收成功
- `test-report-vN.md` 是否使用了非 replay 真实数据
- `regression-profile.json` 是否明确标注了 `real_test_required`

### 7. replay 数据来源不真实或不可追溯
检查：
- `replay-sources-vN.md` 是否逐项写明真实来源、裁剪方式、采集时间或 run 标识
- `artifacts/replay/*` 是否能对应回 `replay-sources-vN.md`
- 是否误用了无来源说明的假 mock

### 8. 插件无法加载
检查：
- 是否已执行 `python -m pip install -r requirements.txt`
- 本机是否已安装 `bun`
- `.opencode/package.json` 是否存在
- 是否已在 `.opencode/` 执行 `bun install`
- 本地依赖是否可解析 `@opencode-ai/plugin`
- `opencode.json` 中 `plugin` / `compaction` 配置是否是合法 JSON
- 如果本机安装了 bun，可运行 `Push-Location .opencode; bun -e "await import('./plugins/phase-guard.ts')"; Pop-Location`
