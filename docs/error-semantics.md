# 错误语义

## 目标

错误不只是报错字符串，而是可定位、可归类、可在文档与日志中统一表达的结构。

## 当前基线

- `schemas/error.schema.json`
- 建议字段：`code`、`type`、`message`、`trace_id`、`request_id`、`retriable`

## 规则

- 新错误类型必须同步更新文档与实现
- test 阶段必须验证异常输入场景可定位
- troubleshooting 文档必须记录常见错误与处理方式
