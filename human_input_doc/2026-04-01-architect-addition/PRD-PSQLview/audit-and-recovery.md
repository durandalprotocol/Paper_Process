# 操作审计与恢复基线

本文记录 `Paper-PRD` 当前已经启用的数据库审计与恢复能力，包括：

- `pgAudit`：SQL 操作审计
- PostgreSQL PITR（Point-in-Time Recovery）基础能力：WAL 归档
- 当前正式基线快照：base backup

## 一、当前状态

截至 **2026-04-20**，`mypsql` 指向的远端 PostgreSQL 已完成以下配置：

### 1. `pgAudit` 已启用

当前生效配置：

```text
shared_preload_libraries = 'pgaudit'
pgaudit.log = 'ddl,role,write'
pgaudit.log_catalog = 'off'
pgaudit.log_relation = 'on'
pgaudit.log_statement_once = 'on'
```

并且目标库已执行：

```sql
CREATE EXTENSION IF NOT EXISTS pgaudit;
```

### 2. PITR 归档已启用

当前生效配置：

```text
archive_mode = on
archive_timeout = 300s
archive_command = test ! -f /var/lib/postgresql/pitr/archive/%f && cp %p /var/lib/postgresql/pitr/archive/%f
```

归档目录：

```text
/var/lib/postgresql/pitr/archive
```

该目录当前已经持续收到 WAL 文件与 backup history 文件。

### 3. 当前正式基线快照已生成

当前已经生成一份正式 base backup：

```text
/var/lib/postgresql/pitr/basebackups/20260420T041214Z
```

其中包含：

- `base.tar`
- `backup_label`
- `manifest.json`

## 二、这套能力分别解决什么问题

### 1. `pgAudit`

用途：

- 审计 DDL
- 审计 role 相关操作
- 审计写操作（INSERT / UPDATE / DELETE / TRUNCATE / COPY 等）

当前配置的重点是：

- 不审 catalog 噪音
- 记录 relation 级信息
- 同一 statement 只保留一次主 statement 记录

注意：

- `pgAudit` 记录的是**数据库操作日志**
- 它不是表内历史版本系统
- 它不会自动给 `objects / fields / schema_registry` 这类业务表生成 row-level 历史表

### 2. WAL 归档 / PITR

用途：

- 保留数据库写前日志（WAL）
- 支持“从某个基线快照 + 后续 WAL”恢复到某个时间点

当前这层解决的是：

- 数据库发生误删、误改、逻辑污染后，可以按时间点恢复
- 可以为 PRD authority 提供数据库级回退能力

### 3. base backup

用途：

- 提供恢复起点
- 与 WAL 归档配合，组成完整恢复链路

如果只有 WAL 归档、没有 base backup，则 PITR 不完整；  
如果只有 base backup、没有持续 WAL，则只能回到快照时刻，不能回到之后的任意时刻。

## 三、当前恢复资产

### WAL 归档

目录：

```text
/var/lib/postgresql/pitr/archive
```

当前已确认存在连续 WAL 段，并已出现 backup history 文件，例如：

```text
000000010000000000000079.00000028.backup
```

### 基线快照

目录：

```text
/var/lib/postgresql/pitr/basebackups/20260420T041214Z
```

`manifest.json` 中记录了：

- `backup_label`
- `timestamp_utc`
- `start_lsn`
- `stop_lsn`
- `base_tar`
- 生成时间

当前基线关键参数：

```text
backup_label = initial_pitr_baseline_20260420T041214Z
start_lsn    = 0/79000028
stop_lsn     = 0/79000120
```

## 四、当前限制

### 1. `pgAudit` 日志当前不落数据库表

当前 PostgreSQL 仍是：

```text
logging_collector = off
log_destination = stderr
```

因此：

- `pgAudit` 日志会进入 PostgreSQL 进程 / 容器 stderr 日志
- 不会自动写入 `Paper-PRD` 内部的业务表

如果后续需要更稳定的检索面，可以再考虑：

- 开 `logging_collector`
- 接管 PostgreSQL 日志目录
- 或接入外部日志采集

### 2. 这不是表级版本系统

当前启用的是：

- 操作审计
- 数据库级恢复

它不是：

- `objects` / `fields` / `acceptance_standards` 的逐行历史版本系统
- 也不是“任意单表任意版本直接 select 查询”的时态表系统

如果后续需要更细粒度的表级历史，还要额外设计 row-history / snapshot / version 表。

## 五、推荐使用方式

### 1. 日常 authority 查询

继续使用：

- `object_trace_view`
- `field_trace_view`
- `gate_trace_view`
- `standard_trace_view`

### 2. 误操作排查

优先看：

- `pgAudit` 日志
- 导入轮次：`import_rounds / import_round_documents`
- 原文保留层：`prd_source_documents / prd_source_sections`

### 3. 大范围回退 / 灾难恢复

使用：

- `/var/lib/postgresql/pitr/basebackups/20260420T041214Z`
- `/var/lib/postgresql/pitr/archive`

做标准 PostgreSQL PITR 恢复。

## 六、一句话总结

`Paper-PRD` 当前已经具备：

- **操作审计能力**（`pgAudit`）
- **数据库级时间点恢复能力**（WAL 归档 + base backup）

但当前仍未具备：

- **表内版本历史查询系统**
- **数据库表形态的审计日志表**
