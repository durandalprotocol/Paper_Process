# JSON Schema 维护规则

## 位置

- `schemas/*.json`

## 规则

- Schema 用于约束输入 / 输出 / 文件结构
- 新增或修改数据结构时，必须同步更新相关文档与 card
- Schema 名称应与用途对应，避免泛化命名

## 当前基线文件

- `meta.schema.json`
- `error.schema.json`
- `health_response.schema.json`
