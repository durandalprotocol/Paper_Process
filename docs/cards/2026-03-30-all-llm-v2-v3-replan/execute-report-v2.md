# Execute Report v2 — G0 docs-authority-reset committed boundary

## 0. card 校验

- card: `docs/cards/2026-03-30-all-llm-v2-v3-replan/card-v3.md`
- latest: `true`
- `PLAN_LOCKED=true`: `true`
- validation-targets: `present`
- git-management: `present`
- prd-audit-result: `present`

## 1. 本轮范围

- execute group: `G0 docs-authority-reset`
- 目标：把 repo-level authority 指针从旧 2026-03-29 file-first/quality-v2 叙述切到新的 DB-first M2 authority stack，并修复 storage authority 可提交性问题
- 非目标：不声称 PostgreSQL、pgvector、Phase1A~1D、`final_claims`、`review_report`、`final_output` 已存在

## 2. 关键处理

1. 用可逆隔离 `stash@{0}`（`temp isolate unrelated dirty paths before G0 docs-authority-reset boundary`）暂存了与 G0 无关的预存脏改动，只恢复 G0 文件集。
2. 新建可提交 authority 副本：`human_input_doc/20260328-quality_/StorgePRD-v1-redacted.md`。
3. 把 G0 相关 README / ENVIRONMENT / docs / 当前 card 目录 artifacts 中的 storage authority 指针，truthfully 改绑到 redacted 路径。
4. 未把含 PostgreSQL 密码的原始 `StorgePRD-v1.md` 纳入提交。

## 3. 文档优先级执行表

| 项目 | 优先级 | 状态 | 说明 |
|---|---|---|---|
| README.md 更新 | P0 | 完成 | authority 改绑到 card-v3 / architecturePRD-v2 / quality-v3 / `StorgePRD-v1-redacted.md` |
| AGENTS.md 更新 | P0 | 未修改 | 现有 workflow 纪律仍适配本轮 G0 |
| ENVIRONMENT.md 更新 | P0 | 完成 | storage authority 改绑到 redacted committed artifact |
| docs/* 更新 | P0 | 完成 | index/module-dependencies/contracts/validation/workflows 保持 DB-first truth boundary 且使用 redacted storage authority |
| Schema 更新 | P1 | 无需更新 | G0 仅做 docs/authority reset |
| 代码修改 | P1 | 未做 | 未进入 G1+ |

## 4. 最小相关真实回归

```powershell
.venv\Scripts\python.exe -m compileall paper_claim_graph logs.py validators.py
.venv\Scripts\python.exe -c "import validators; print(','.join(validators.list_schemas()))"
.venv\Scripts\python.exe -m paper_claim_graph.cli provider-summary
```

结果：全部通过。

## 5. 对齐 PRD / 最优实现自审

- 对齐 PRD：repo authority 现已指向当前 M2 DB-first authority stack，且 storage authority 改为可提交、无 secrets 的 redacted committed artifact。
- 最优实现：在 G0 范围内，没有扩展到 G1 DB foundation；只解决 truthfulness、安全性、可回退提交边界。
- 诚实边界：当前仍无 PostgreSQL / pgvector / Phase1A~1D / final outputs 实现证据。

## 6. commit 边界

- 已创建 G0 commit：`e37bcc11c1371f4c13d6f2e9e69b9ba0a267b98c`
- commit message: `docs: reset repository authority to DB-first all-LLM contract`
- rollback point: `e37bcc11c1371f4c13d6f2e9e69b9ba0a267b98c`

## 7. 未完成项

- fresh execute-scope audit 结果待回写 `artifacts/prd-audit-result.json`
- stash 中仍保留被隔离的无关脏改动，后续需由对应工作流 truthfully 恢复/处理
