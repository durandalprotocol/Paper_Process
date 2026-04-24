# `mypsql` 自定义连接函数

## 目标函数定义

```bash
mypsql() {
  if [ $# -gt 0 ] && [ "${1#-}" = "$1" ]; then
    local dbname="$1"
    shift
    psql "service=mypsql dbname=${dbname}" "$@"
  else
    psql "service=mypsql" "$@"
  fi
}
```

## 设计目的

这个函数的目的有两个：

1. 不必每次手写连接串
2. 默认把连接信息放在 PostgreSQL 的 service / password 配置里，而不是命令行里

也就是：
- 连接串不出现在日常命令中
- 更适合 agent 和人工反复调用

## 用法

### 1. 连接默认库
```bash
mypsql
```

### 2. 连接指定库
```bash
mypsql Paper-PRD
```

### 3. 执行单条 SQL
```bash
mypsql Paper-PRD -c 'select now();'
```

### 4. 查看表
```bash
mypsql Paper-PRD -c '\dt'
```

### 5. 执行 SQL 文件
```bash
mypsql Paper-PRD -v ON_ERROR_STOP=1 -f /tmp/script.sql
```

## 当前适合的工作方式

### execute
```bash
mypsql Paper-PRD -c "select * from object_trace_view where object_name = 'final_claims_semantic_deduplication';"
```

### audit
```bash
mypsql Paper-PRD -c "select * from standard_trace_view where standard_id = 'L5-0.5';"
```

### diagnosis
```bash
mypsql Paper-PRD -c "select * from dataflow where stage = 'FinalClaimExtract' order by step_order;"
```

## 配套配置

`mypsql` 依赖以下本地配置：
- `~/.pg_service.conf`
- `~/.pgpass`
- `~/.bashrc`

因此：
- 数据库连接参数由 PostgreSQL 客户端配置管理
- shell 里只保留一个简短函数入口

## 当前环境备注

截至 **2026-04-21**，本机当前直接可用的是：

```bash
psql "service=duroland dbname=Paper-PRD"
```

同时当前 shell 已导出：

```bash
export PGSERVICE=duroland
```

如果后续要恢复 `mypsql` 简写，再把上面的函数放回 `~/.bashrc` 即可。
