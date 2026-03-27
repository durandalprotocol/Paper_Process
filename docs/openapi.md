# OpenAPI 维护规则

## 位置

- 主文件：`openapi/openapi.yaml`

## 规则

- OpenAPI 是机器可消费的接口合同基线
- 若接口变化，必须同步更新：README、相关 docs、card、OpenAPI
- 若当前项目不是 Web 服务，也允许保留最小健康检查或示例接口作为模板基线

## 当前基线

- `GET /health`
- Meta 结构
- HealthResponse 结构
