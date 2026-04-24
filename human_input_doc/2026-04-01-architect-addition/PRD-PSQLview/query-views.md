# 统一查询视图层

## 目标

统一查询视图层不是“数据库自己智能理解所有语义”，而是：

- 把底层多张表做固定投影
- 把常见 join 关系预先映射好
- 把多跳追溯折叠成一跳查询

当前已建立 4 个视图：

- `object_trace_view`
- `field_trace_view`
- `gate_trace_view`
- `standard_trace_view`

按 L0–L7 完整补齐后，查询层建议扩展为 7 个视图：

- `object_trace_view`
- `field_trace_view`
- `gate_trace_view`
- `standard_trace_view`
- `stage_trace_view`
- `module_trace_view`
- `static_file_tree_trace_view`

## 一、`object_trace_view`

一条对象记录直接带出：
- 对象基本定义
- lifecycle
- schema_registry 对应信息
- related fields
- related gates
- related standards
- source bindings

### 适合回答的问题
- 这个对象是不是正式 final？
- 它有哪些上游/下游？
- 它对应哪张 schema 表？
- 它的定义和验收出处在哪？

### 示例
```sql
select *
from object_trace_view
where object_name = 'final_claims_semantic_deduplication';
```

## 二、`field_trace_view`

一条字段记录直接带出：
- 字段类型
- 是否共享
- old_names
- related objects
- related standards
- source bindings

### 适合回答的问题
- `source_scope` 的正式定义在哪？
- 它约束哪些对象？
- 它在哪些验收条款中被使用？

### 示例
```sql
select *
from field_trace_view
where field_name = 'source_scope';
```

## 三、`gate_trace_view`

一条 gate 记录直接带出：
- gate category
- blocking
- applies_to
- related standards
- source bindings

### 适合回答的问题
- 这个 gate 是 blocking 吗？
- 它约束哪些对象？
- 它在哪个原文 section 被定义？

### 示例
```sql
select *
from gate_trace_view
where gate_name = 'claim_role_allowed';
```

## 四、`standard_trace_view`

一条标准记录直接带出：
- 标准标题和全文
- severity
- target_objects / target_fields
- verification_method
- related_gates
- source bindings

### 适合回答的问题
- 某条 L5 标准的原文出处是什么？
- 它约束哪些对象/字段？
- 它和哪些 gate 同 section 出现？

### 示例
```sql
select *
from standard_trace_view
where standard_id = 'L5-0.5';
```

## 五、典型查询

### 1. 查对象完整追溯
```sql
select
  object_name,
  tier,
  stage,
  related_fields,
  related_gates,
  related_standards,
  source_documents
from object_trace_view
where object_name = 'final_claims_semantic_deduplication';
```

### 2. 查字段定义 + 验收
```sql
select
  field_name,
  old_names,
  related_objects,
  related_standards,
  source_bindings
from field_trace_view
where field_name = 'claim_text';
```

### 3. 查 gate 定义 + 标准
```sql
select
  gate_name,
  category,
  blocking,
  related_objects,
  related_standards
from gate_trace_view
where gate_name = 'source_scope_current_paper';
```

### 4. 查标准原文出处
```sql
select
  standard_id,
  title,
  source_bindings
from standard_trace_view
where standard_id = 'L5-1.1';
```

## 六、设计取舍

当前用的是普通 `VIEW`，好处是：
- 始终读最新底层数据
- 不需要额外刷新
- 方便继续演化结构

如果后续出现高频重查询，可以再升级为：
- `MATERIALIZED VIEW`
- 或者为视图的源表增加专项索引

## 七、待补齐视图

### 1. `stage_trace_view`

一条阶段记录应直接带出：
- 阶段基本定义
- stage inputs / outputs
- stage modules
- stage release checks
- source bindings

适合回答：
- 某阶段应包含哪些模块？
- 某阶段的正式输入输出是什么？
- 某阶段放行条件是什么？

### 2. `module_trace_view`

一条模块记录应直接带出：
- 模块基本定义
- module inputs / outputs
- 核心任务
- 数据流步骤
- 幂等规则
- 恢复规则
- 运行时契约
- 质量要求
- 下游消费者
- source bindings

适合回答：
- 某模块真正该做什么？
- 它有哪些输入输出和质量要求？
- 它的恢复/幂等要求是什么？

### 3. `static_file_tree_trace_view`

一条文件树节点记录应直接带出：
- 节点基本定义
- 节点层级
- 节点约束
- 来源 section

适合回答：
- 某个文件应不应该存在？
- 它的职责位置和最大行数预算是什么？
