# OpenAPI 维护规则

## 当前结论

本 feature 的 MVP 主接口不是 HTTP，而是 CLI + 文件契约。

因此：

- `openapi/openapi.yaml` 继续维持模板 health baseline
- 本次不把 OpenAPI 扩展成 paper claim graph 业务 API
- 若未来新增服务接口，必须同步更新 README / docs / card / OpenAPI

## 当前基线

- `GET /health`
- `Meta` 结构
- `HealthResponse` 结构
