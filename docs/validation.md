# 校验策略

## 范围

校验分四层：
- 输入校验
- 输出校验
- 文件 / 合同校验
- 回归校验（replay 与正式 test 分层）

## 入口

- `validators.py`
- `schemas/*.json`
- 当前 card 目录中的 `artifacts/validation-targets.json`
- 当前 card 目录中的 `artifacts/regression-profile.json`

`artifacts/validation-targets.json` 是强制桥接产物：
- feature / debug 计划阶段必须生成
- replay / execute / test 阶段必须读取

## 规则

- 新增结构必须说明由谁校验、何时校验、失败如何表现
- execute 阶段必须落实校验接入点
- execute 阶段可以使用 replay 做高频小步回归，但不得把 replay 当最终结论
- test 阶段必须使用非 replay 真实数据验证校验路径有效
- 若涉及 UI / 交互 / CLI 可见行为，execute 与 test 都必须做对应真实入口验证

## 输出要求

card 中必须写清：
- 校验对象
- 校验函数或入口
- 校验失败的预期行为
- execute 阶段的 fast checks / replay checks
- 哪些结论必须留给非 replay 正式 test
