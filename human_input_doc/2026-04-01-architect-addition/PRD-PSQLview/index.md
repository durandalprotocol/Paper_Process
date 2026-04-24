# PRD-PSQLview

本目录记录 `Paper-PRD` 的 PostgreSQL 结构化设计、统一查询视图层，以及自定义连接函数 `mypsql` 的使用方式。

## 分层定义

`Paper-PRD` 当前统一按以下四层理解，不再用“两套 authority”描述：

- **源码层**：`prd_source_documents / prd_source_sections / prd_source_links`
  - 角色：人类可编辑源码、原文留档、section 切分、原文 provenance 基础
- **编译层**：结构化主表 + bindings
  - 具体包括：`objects / fields / schema_registry / acceptance_standards / gate_checks / dataflow / forbidden_confusions / module_quality_requirements / architecture_principles / text_references / object_source_bindings / field_source_bindings / gate_source_bindings / standard_source_bindings`
  - 角色：由源码层编译得到的结构化语义层，供机器正式消费
- **查询层**：trace views
  - 具体包括：`object_trace_view / field_trace_view / gate_trace_view / standard_trace_view`
  - 角色：在编译层之上提供统一读模型与查询入口
- **投影层**：`machine/*`
  - 角色：由数据库内容生成的 markdown 投影树，供人类阅读，不作为手工维护主面

## 维护原则

- 原文层是唯一人工语义编辑入口。
- 编译层、查询层与投影层均视为源码层的派生产物。
- 若源码层与编译层出现冲突，应回到源码层修正，再重新编译，而不是长期手工修改编译结果。
- `machine/*` 只负责展示，不承担 authority。

## 文件

- `tables-and-bindings.md`
  - 核心表、原文保留层、追溯绑定层的设计说明
- `query-views.md`
  - 统一查询视图层：`object_trace_view / field_trace_view / gate_trace_view / standard_trace_view`
- `mypsql.md`
  - `mypsql` shell 函数定义与使用示例
- `audit-and-recovery.md`
  - `pgAudit`、PITR、WAL 归档与当前 base backup 基线说明

## 当前数据库对象

### 结构化主表
- `objects`
- `fields`
- `schema_registry`
- `acceptance_standards`
- `gate_checks`
- `dataflow`
- `forbidden_confusions`
- `module_quality_requirements`
- `architecture_principles`
- `text_references`

### 原文保留层
- `prd_source_documents`
- `prd_source_sections`
- `prd_source_links`
- `import_rounds`
- `import_round_documents`

### 追溯绑定层
- `object_source_bindings`
- `field_source_bindings`
- `gate_source_bindings`
- `standard_source_bindings`

### 统一查询视图层
- `object_trace_view`
- `field_trace_view`
- `gate_trace_view`
- `standard_trace_view`

## 按 L0–L7 补齐后的目标数据库对象

### L0 全局架构总控层
- `authority_layers`
- `authority_conflict_rules`
- `architecture_principles`
- `dataflow`

### L1 共享契约层
- `fields`
- `forbidden_confusions`

### L2 对象注册层
- `objects`

### L3 Schema 注册层
- `schema_registry`

### L4 静态文件树层
- `static_file_tree_nodes`
- `static_file_tree_constraints`

### L5 验收标准层
- `acceptance_standards`
- `gate_checks`

### L6 阶段总控层
- `stages`
- `stage_modules`
- `stage_inputs`
- `stage_outputs`
- `stage_release_checks`

### L7 模块文档层
- `modules`
- `module_inputs`
- `module_outputs`
- `module_tasks`
- `module_flow_steps`
- `module_idempotency_rules`
- `module_recovery_rules`
- `module_runtime_contracts`
- `module_downstream_consumers`
- `module_quality_requirements`

### 源码层
- `prd_source_documents`
- `prd_source_sections`
- `prd_source_links`
- `import_rounds`
- `import_round_documents`

### 追溯绑定层
- `object_source_bindings`
- `field_source_bindings`
- `gate_source_bindings`
- `standard_source_bindings`
- `stage_source_bindings`
- `module_source_bindings`
- `static_file_tree_source_bindings`

### 查询层
- `object_trace_view`
- `field_trace_view`
- `gate_trace_view`
- `standard_trace_view`
- `stage_trace_view`
- `module_trace_view`
- `static_file_tree_trace_view`
