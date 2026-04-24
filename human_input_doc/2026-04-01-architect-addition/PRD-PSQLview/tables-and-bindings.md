# 表设计与追溯绑定设计

## 设计目标

这套设计不是只把 markdown 文档“存进去”，而是把 PRD 的对象、字段、gate、验收标准、数据流和原文出处全部放进 PostgreSQL，使 agent 可以直接 SQL 查询而不必重新通读整套文档。

## 分层位置

本文件中的表设计统一属于以下两层：

- **源码层**
  - `prd_source_documents`
  - `prd_source_sections`
  - `prd_source_links`
- **编译层**
  - 结构化主表
  - 追溯绑定层

其中：

- 源码层保存人类可编辑原文及其数据库镜像；
- 编译层保存从源码层抽取、规范化、注册后的结构化语义结果；
- 查询层（`object_trace_view / field_trace_view / gate_trace_view / standard_trace_view`）建立在编译层之上，不在本文件重复展开；
- `machine/*` 属于投影层，是数据库内容的 markdown 投影，不是源码层。

## 一、结构化主表（按 L0–L7）

下面的结构化主表统一按 L0–L7 正式层级组织。已有表继续保留，缺失表按本节补齐。

### L0 全局架构总控层

#### 1. `authority_layers`
文档权威层级注册表。

承载：
- `layer_name`（如 `L0`–`L7`）
- `layer_title`
- `precedence_rank`
- `description`

用途：
- 让 agent 直接查询层级裁决顺序
- 为冲突处理提供正式枚举

#### 2. `authority_conflict_rules`
跨层冲突裁决规则表。

承载：
- `higher_layer`
- `lower_layer`
- `resolution_rule`
- `description`

用途：
- 显式表达“上层裁决下层”
- 防止 agent 只能从 prose 猜裁决规则

#### 3. `architecture_principles`
全局架构原则表。

承载：
- principle id
- principle title
- principle text
- applies_to

用途：
- 让 execute / audit / diagnosis 能直接查询全局原则

#### 4. `dataflow`
全局正式对象流转路径。

承载：
- source stage / module / object
- target stage / module / object
- step_order
- description

用途：
- 表达阶段顺序与对象流向
- 支撑 diagnosis / audit 的调用链和数据流查询

### L1 共享契约层

#### 5. `fields`
共享字段语义总表。

承载：
- 字段正式主名
- old_names
- shared
- semantic_description
- nullable
- enum_values
- objects

用途：
- 统一字段口径
- 禁止旧名漂移
- 让 execute / audit 直接查询字段定义

#### 6. `forbidden_confusions`
禁止混淆项总表。

承载：
- confusion id
- canonical_name
- forbidden_aliases
- description
- applies_to

用途：
- 让命名冲突、语义偷换、对象混淆有正式登记面

### L2 对象注册层

#### 7. `objects`
对象生命周期总表。

承载：
- 对象名
- tier
- stage
- schema_table
- upstream / downstream
- lifecycle_description
- consumable_as_final
- carries_warning_signals

用途：
- 判断对象是否 authoritative final
- 查询上下游
- 作为 schema / gate / 标准的汇聚枢纽

### L3 Schema 注册层

#### 8. `schema_registry`
正式 schema 注册表。

承载：
- 表名
- 对应 object_ref
- columns JSONB
- constraints JSONB
- indexes JSONB
- unique_keys
- foreign_keys JSONB

用途：
- 统一登记所有正式表结构
- 让对象可追到 schema 层

### L4 静态文件树层

#### 9. `static_file_tree_nodes`
静态文件树节点表。

承载：
- `node_path`
- `node_type`（`dir / file / pattern`）
- `layer`
- `parent_path`
- `description`
- `is_required`

用途：
- 把 `static-file-tree.md` 中的建议最小文件树编译成正式节点集合
- 让 audit 直接对照路径、层级、职责位置

#### 10. `static_file_tree_constraints`
静态文件树约束表。

承载：
- `constraint_id`
- `target_path`
- `constraint_type`
  - `max_lines`
  - `split_rule`
  - `placement_rule`
  - `flattening_rule`
  - `asset_boundary`
- `constraint_value`
- `description`

用途：
- 把单文件预算、拆分原则、扁平化约束编译成可检索规则

### L5 验收标准层

#### 11. `acceptance_standards`
验收标准表。

承载：
- 标准 id
- section / title
- full_text
- severity
- target_objects
- target_fields
- check_type
- requires_sample
- verification_method

用途：
- audit 直接按 blocking 条款检索
- 从对象/字段反查标准

#### 12. `gate_checks`
正式 gate 基线检查项。

承载：
- gate name
- category
- blocking
- applies_to
- description
- prd_source

用途：
- 明确 final release gate 的结构化定义
- 提供可追溯的 gate 查询面

### L6 阶段总控层

#### 13. `stages`
阶段主表。

承载：
- `stage_name`
- `order_index`
- `description`
- `entry_condition`
- `release_condition`

用途：
- 把各阶段 `index.md` 中的阶段定义编译成正式阶段对象

#### 14. `stage_modules`
阶段包含模块映射表。

承载：
- `stage_name`
- `module_name`
- `order_index`

用途：
- 让 audit 做“PRD 声明模块 vs 代码实现模块”交叉比对时可直接查表

#### 15. `stage_inputs`
阶段正式输入对象表。

承载：
- `stage_name`
- `object_name`
- `required`
- `notes`

用途：
- 表达阶段级正式输入边界

#### 16. `stage_outputs`
阶段正式输出对象表。

承载：
- `stage_name`
- `object_name`
- `required`
- `notes`

用途：
- 表达阶段级正式输出边界

#### 17. `stage_release_checks`
阶段放行条件表。

承载：
- `stage_name`
- `check_name`
- `description`
- `blocking`

用途：
- 把阶段 `index.md` 中的“放行条件/交付条件”变成正式查询面

### L7 模块文档层

#### 18. `modules`
模块主表。

承载：
- `module_name`
- `stage_name`
- `main_semantic`
- `sub_semantic`
- `description`
- `executor_type`
- `model_level`
- `default_concurrency`

用途：
- 让模块成为正式一等对象，而不是只能靠文件名识别

#### 19. `module_inputs`
模块输入对象表。

承载：
- `module_name`
- `object_name`
- `required`
- `notes`

用途：
- 编译 L7 文档的“输入对象”

#### 20. `module_outputs`
模块输出对象表。

承载：
- `module_name`
- `object_name`
- `required`
- `notes`

用途：
- 编译 L7 文档的“输出对象”

#### 21. `module_tasks`
模块核心任务表。

承载：
- `module_name`
- `task_order`
- `task_text`

用途：
- 编译 L7 文档的“核心任务”

#### 22. `module_flow_steps`
模块数据流步骤表。

承载：
- `module_name`
- `step_order`
- `from_object`
- `to_object`
- `description`

用途：
- 编译 L7 文档的“数据流”

#### 23. `module_idempotency_rules`
模块幂等规则表。

承载：
- `module_name`
- `rule_order`
- `rule_text`

用途：
- 编译 L7 文档的“幂等设计”

#### 24. `module_recovery_rules`
模块恢复规则表。

承载：
- `module_name`
- `rule_order`
- `rule_text`

用途：
- 编译 L7 文档的“失败处理与恢复”

#### 25. `module_runtime_contracts`
模块运行时契约表。

承载：
- `module_name`
- `runtime_type`（`model / executor / concurrency / provider`）
- `value`
- `notes`

用途：
- 编译 L7 文档中的“模型 / 执行者 / 并发”约束

#### 26. `module_downstream_consumers`
模块下游消费者表。

承载：
- `module_name`
- `consumer_name`
- `consumer_type`（`module / stage / object`）

用途：
- 编译 L7 文档中的“下游消费者”

#### 27. `module_quality_requirements`
模块级质量要求表。

承载：
- `module_name`
- `requirement_order`
- `requirement_text`
- `severity`

用途：
- 让 L7 文档中的“质量要求”变成可直接对账的结构化要求

#### 28. `text_references`
section 内显式引用抽取表。

承载：
- source document / section
- referenced object / field / stage / module / standard
- reference type

用途：
- 为 trace view 和 provenance 查询提供跨文档显式引用索引

## 二、原文保留层

### 1. `prd_source_documents`
逐文档保留：
- 完整 markdown
- body
- frontmatter
- checksum
- line_count / char_count

### 2. `prd_source_sections`
按标题切分的 section 原文层。

承载：
- document_path
- heading_level
- heading_text
- heading_path
- order_index
- section_markdown
- content_markdown
- anchor

### 3. `prd_source_links`
保留文档中的 markdown 链接关系。

### 4. `import_rounds` / `import_round_documents`
保留导入轮次、顺序和覆盖的文档列表。

## 三、追溯绑定层

这些表的作用是把“结构化对象”和“原文 section”之间建立稳定绑定，而不是每次都重新全文扫文档。

### 1. `object_source_bindings`
把对象追溯回原文 section。

核心字段：
- `object_name`
- `document_path`
- `section_id`
- `heading_path`
- `binding_kind`
- `binding_origin`
- `position_in_text`
- `excerpt`

### 2. `field_source_bindings`
把字段追溯回原文 section。

适合查询：
- 某字段在哪定义
- 某字段在哪些验收条款被引用
- 某字段的定义 section 与约束 section 是否一致

### 3. `gate_source_bindings`
把 gate 追溯回原文 section。

适合查询：
- gate 的定义出处
- gate 在哪些 section 被再次引用或解释

### 4. `standard_source_bindings`
把验收标准追溯回原文标题 section。

当前至少保证：
- 每条 `acceptance_standards.id` 都回绑到 `acceptance-standards.md` 的对应标题 section

### 5. `stage_source_bindings`
把阶段定义追溯回 L6 阶段总控文档 section。

适合查询：
- 某阶段的职责定义在哪
- 某阶段的放行条件来自哪里

### 6. `module_source_bindings`
把模块定义追溯回 L7 模块文档 section。

适合查询：
- 某模块的输入 / 输出 / 数据流 / 幂等 / 恢复 / 质量要求分别来自哪些原文 section

### 7. `static_file_tree_source_bindings`
把静态文件树节点与约束追溯回 `static-file-tree.md`。

适合查询：
- 某路径要求来自哪一节
- 某行数预算或拆分规则的原文出处是什么

## 四、`binding_kind` 的意义

绑定不是简单“提到过”，而是分类型保存，例如：

- `definition`
- `schema_registration`
- `lifecycle_registration`
- `stage_index_reference`
- `acceptance_reference`
- `constraint_reference`
- `dataflow_reference`
- `module_index_reference`
- `module_contract_reference`
- `filetree_reference`
- `explicit_reference`

这样查到一条绑定时，agent 可以分辨：
- 这是定义出处
- 还是 schema 注册
- 还是验收标准约束
- 还是普通正文引用

## 五、为什么这套设计更高效

相对纯 markdown：
- 不必反复全文阅读 39 篇文档
- 对象/字段/gate/标准可以一跳查询
- 可以先查结构化，再回原文 section
- audit 的证据链会更稳定

相对只做结构化表、不保留原文：
- 不会丢失完整上下文
- 后续还能继续做更细的正规化或语义映射
