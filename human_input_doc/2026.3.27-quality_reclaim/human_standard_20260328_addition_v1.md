# 验收标准 Addition v1.0：处理速度 + 并发要求

> 日期: 2026-03-28  
> 范围: Phase 0 → Phase 3 全链路  
> 原则: 在不放松已有质量门禁的前提下，系统必须满足批量论文处理的时延、吞吐、并发稳定性要求。任何以跳过门禁、减少必要提取、静默降级换取速度的行为，均视为不通过。

---

## A. 总体原则

```
原则 1：质量门禁优先
  不允许为了提速跳过 Phase 0 / 1 / 2 / 3 的验收门禁
  不允许减少必须的 chunk 处理数量来“压时间”
  不允许把应执行的 LLM 调用静默省略

原则 2：批量吞吐是核心指标
  本 addition 的主要目标不是“单篇很快”
  而是 15 篇论文并发运行时，整体吞吐必须达标

原则 3：并发必须可控
  所有并发任务必须具备：
    - 最大并发数限制
    - 队列调度
    - 超时控制
    - 重试与退避
    - 失败隔离
    - 资源占用监控

原则 4：性能必须可观测
  每篇论文、每个 phase、每个 chunk、每次 LLM 调用
  都必须记录开始时间、结束时间、耗时、状态、重试次数

原则 5：达标前提是“完整处理”
  性能验收仅在以下前提下有效：
    - 15 篇论文都进入调度
    - 没有被静默丢弃
    - 没有因为拥塞而自动跳过 priority>0 chunk
    - 没有以 degraded 输出冒充正常输出
```

---

# B. 端到端吞吐验收

## PF-G01 批量全链路总耗时

### 目标

标准输入：

```
15 篇论文
每篇论文输入：
  full.md
  images/
允许混合：
  - 全文论文
  - 仅摘要论文
  - 含表格论文
  - 含图片论文
```

在外部模型服务正常、无全局故障时：

| 指标 | 要求 |
|------|------|
| 15 篇论文批量全链路总耗时 | P95 ≤ 5min |
| 15 篇论文批量全链路总耗时 | P99 ≤ 6min |
| 单次运行硬上限 | ≤ 8min |

### 说明

```
批量全链路总耗时定义：
  从第 1 篇论文进入 Phase 0 开始
  到第 15 篇论文完成 Phase 3 或被合法阻断结束

计时包含：
  - Phase 0 清洗/切分/分块
  - Phase 1 LLM 提取
  - Phase 2 图构建/传播
  - Phase 3 聚合输出
  - 必要的重试
  - 合法的反馈闭环

计时不包含：
  - 人工暂停
  - 手工重新上传文件
  - 外部 provider 全局不可用导致的中断等待
```

### 不通过判据

```
P95 > 5min                   → FAIL
P99 > 6min                   → FAIL
任一 run > 8min              → FAIL
通过减少处理范围“提速”       → FAIL
未完成 15 篇仍统计为达标      → FAIL
```

---

## PF-G02 性能达标必须依赖并发，而不是缩减处理

### 通过条件

系统必须证明达成 `15 篇论文 P95 ≤ 5min` 是通过**真实并发**实现，而不是通过减少处理量实现。

必须同时满足：

```
(a) 15 篇论文在运行期间存在并行中的 paper-level tasks
(b) 同一篇论文内部存在 chunk-level 并发处理
(c) priority>0 chunks 的 LLM 覆盖率仍满足 P1-G01
(d) 没有将 RESULTS/ABSTRACT/CONCLUSION 的必处理 chunk 静默降采样
(e) 没有通过把全文论文按“摘要论文”路径处理来提速
```

### 不通过判据

```
attempted_live_calls 明显低于应处理 chunk 数     → FAIL
paper 并发度 = 1                               → FAIL
chunk 并发度 = 1 且总耗时仍宣称达标             → FAIL
把 priority=2 大量跳过且未记录 reason           → FAIL
以 degraded heuristic extraction 替代 live-llm → FAIL
```

---

# C. 并发执行验收

## PF-G03 论文级并发能力

### 通过条件

系统必须支持论文级并发调度。

| 指标 | 要求 |
|------|------|
| 论文级最大并发数 | ≥ 5 |
| 论文级稳定工作并发数 | ≥ 3 |
| 15 篇论文运行时平均活跃论文数 | ≥ 3 |

定义：

```
活跃论文数：
  某时刻处于 Phase 0 / 1 / 2 / 3 任一处理中，
  且未完成、未阻断、未取消的论文数
```

### 验证方式

记录全程 timeline：

```
paper_timeline = [
  {paper_id, phase, start_at, end_at, status}
]
```

验收检查：

```python
assert max(concurrent_active_papers) >= 5
assert avg(concurrent_active_papers_during_main_window) >= 3
```

### 不通过判据

```
15 篇论文串行处理                    → FAIL
最大活跃论文数 < 3                  → FAIL
理论支持并发，但实际调度始终单线程     → FAIL
```

---

## PF-G04 Chunk 级并发能力

### 通过条件

对于同一篇全文论文，priority>0 的 chunks 在 Phase 1 中必须支持并发调用。

| 指标 | 要求 |
|------|------|
| 单篇论文 chunk 级最大并发 | ≥ 4 |
| 单篇论文 chunk 级稳定并发 | ≥ 2 |

### 说明

```
第一轮优先处理：
  ABSTRACT + RESULTS + CONCLUSION

第二轮：
  INTRO + DISCUSSION

要求：
  同一轮中的多个 chunk 不应完全串行
  应采用有上限的并发池调度
```

### 验证

```python
assert max(concurrent_chunk_calls_per_paper) >= 4
assert avg(concurrent_chunk_calls_per_paper_during_phase1) >= 2
```

### 不通过判据

```
所有 chunk 调用严格串行                → FAIL
只有 paper-level 并发，没有 chunk-level → FAIL
为避免限流把 chunk 并发永久固定为 1     → FAIL
```

---

## PF-G05 并发上限与资源保护

### 通过条件

系统必须定义明确的并发上限，防止无控制并发造成雪崩。

必须存在以下配置：

```yaml
paper_concurrency_limit: int
chunk_concurrency_limit_per_paper: int
global_llm_call_limit: int
embedding_concurrency_limit: int
retry_budget_per_call: int
timeout_per_call_sec: int
queue_backpressure_enabled: true
```

### 要求

| 项目 | 要求 |
|------|------|
| paper_concurrency_limit | 1~15 且可配置 |
| chunk_concurrency_limit_per_paper | 1~16 且可配置 |
| global_llm_call_limit | 必须存在 |
| timeout_per_call_sec | 必须存在 |
| backpressure | 必须启用 |

### 不通过判据

```
无全局并发上限                     → FAIL
无 timeout，调用可无限挂起         → FAIL
无 backpressure，队列无限堆积      → FAIL
并发参数写死不可调                 → FAIL
```

---

# D. Phase 级耗时要求

## PF-G06 Phase 0 性能

| 指标 | 要求 |
|------|------|
| 单篇论文 Phase 0 P95 | ≤ 8s |
| 15 篇论文全部完成 Phase 0 P95 | ≤ 45s |

### 说明

Phase 0 为纯规则处理，不应成为主瓶颈。

### 不通过判据

```
单篇 Phase 0 > 15s          → FAIL
15 篇批量 Phase 0 > 60s     → FAIL
因 regex/HTML 解析阻塞整体队列 → FAIL
```

---

## PF-G07 Phase 1 性能

### 通过条件

Phase 1 是主要耗时阶段，必须依赖并发优化。

| 指标 | 要求 |
|------|------|
| 单篇论文 Phase 1 P95 | ≤ 120s |
| 15 篇论文全部完成 Phase 1 P95 | ≤ 4min |

### 附加要求

```
必须将以下任务并发化：
  - chunk claim extraction
  - evidence retrieval / rerank
  - entity normalization
  - cross-paper embedding encoding
```

### 不通过判据

```
Phase 1 占用总耗时 > 90% 且无并发优化      → FAIL
embedding 串行计算导致整体超时             → FAIL
证据提取严格逐 claim 串行                  → FAIL
```

---

## PF-G08 Phase 2 性能

| 指标 | 要求 |
|------|------|
| 15 篇论文全部完成 Phase 2 P95 | ≤ 40s |

### 要求

```
图构建、边生成、置信度传播必须批量化
不允许逐论文逐 claim 低效重复扫描全图
```

### 不通过判据

```
图边构建使用 O(N²) 但无剪枝，导致明显超时 → FAIL
传播迭代超过 30 轮且无提前停止机制       → FAIL
```

---

## PF-G09 Phase 3 性能

| 指标 | 要求 |
|------|------|
| 15 篇论文全部完成 Phase 3 P95 | ≤ 30s |

### 说明

聚类、矩阵生成、争议报告汇总应在已有图结构上增量完成，不应重复 Phase 1/2 级重计算。

---

# E. LLM / Embedding 调用并发验收

## PF-G10 LLM 调用吞吐

### 通过条件

系统必须记录并满足以下指标：

| 指标 | 要求 |
|------|------|
| 平均每分钟成功 LLM 调用数 | ≥ 60 |
| 峰值并发 LLM 调用数 | ≥ 10 |
| LLM 调用成功率 | ≥ 95% |
| 重试后成功率 | ≥ 98% |

### 不通过判据

```
峰值并发调用数长期 < 3          → FAIL
成功率 < 95%                   → FAIL
重试后成功率 < 98%             → FAIL
平均吞吐不足以支持 5min 目标     → FAIL
```

---

## PF-G11 Embedding 批处理能力

### 通过条件

对 claims / chunks / cross-paper matching 的嵌入编码必须批处理。

| 指标 | 要求 |
|------|------|
| embedding batch size | 必须 > 1 |
| 批处理覆盖率 | ≥ 90% |
| 逐条编码比例 | ≤ 10% |

### 不通过判据

```
embedding 全部逐条调用                → FAIL
本可 batch 却未 batch                → FAIL
cross-paper embeddings 无批处理       → FAIL
```

---

# F. 稳定性与退避策略

## PF-G12 限流与退避

### 通过条件

当外部 provider 返回 429 / rate limit / transient error 时，系统必须：

```
1. 指数退避
2. 抖动(jitter)
3. 保留任务，不得直接丢弃
4. 不得导致全局队列阻塞
5. 超过重试预算后明确记录失败原因
```

### 验证字段

```json
{
  "error_type": "rate_limit",
  "retry_count": 2,
  "backoff_ms": 1500,
  "jitter_ms": 300,
  "final_status": "success|failed"
}
```

### 不通过判据

```
429 后立即无限重试               → FAIL
单个 provider 限流拖死全局任务     → FAIL
失败原因未记录                   → FAIL
```

---

## PF-G13 超时与失败隔离

### 通过条件

```
单个 chunk/claim/evidence 任务超时
  不得阻塞整篇论文
单篇论文异常
  不得阻塞其他 14 篇论文
单个 provider 故障
  不得导致调度器死锁
```

### 验证

```python
assert failed_paper_does_not_block_others == True
assert timeout_task_released_slot == True
assert scheduler_deadlock == False
```

### 不通过判据

```
一个任务卡死占住并发槽位不释放      → FAIL
一个 paper 失败导致批量 run 挂死    → FAIL
出现死锁 / 活锁                    → FAIL
```

---

# G. 性能 telemetry 验收

## PF-G14 必须输出的性能日志

每次 run 必须生成：

```json
{
  "run_id": "...",
  "papers_total": 15,
  "papers_completed": 15,
  "start_at": "...",
  "end_at": "...",
  "duration_sec": 0,
  "phase_stats": {
    "phase0": {"duration_sec": 0},
    "phase1": {"duration_sec": 0},
    "phase2": {"duration_sec": 0},
    "phase3": {"duration_sec": 0}
  },
  "concurrency_stats": {
    "paper_max": 0,
    "paper_avg": 0,
    "chunk_max": 0,
    "chunk_avg": 0,
    "llm_peak_inflight": 0
  },
  "llm_stats": {
    "attempted": 0,
    "success": 0,
    "failed": 0,
    "retried": 0,
    "p95_latency_ms": 0
  },
  "embedding_stats": {
    "attempted": 0,
    "batched_calls": 0,
    "single_calls": 0
  }
}
```

### 不通过判据

```
无 run 级性能日志                  → FAIL
无 phase 级耗时                    → FAIL
无并发统计                         → FAIL
无 LLM latency / retry 统计        → FAIL
```

---

# H. 结果一致性与性能共存

## PF-G15 并发下结果完整性

### 通过条件

同一批输入在同一版本、同一配置下重复运行 3 次：

| 指标 | 要求 |
|------|------|
| 处理完成论文数 | 必须一致 |
| Phase 门禁结果 | 必须一致 |
| claim 总数波动 | ≤ 10% |
| evidence 总数波动 | ≤ 10% |
| cluster 总数波动 | ≤ 10% |

### 说明

并发会引入少量非确定性，但不应产生结构性漂移。

### 不通过判据

```
一次跑 15 篇，另一次只完成 12 篇           → FAIL
一次 Phase 1 PASS，另一次同输入 BLOCKED   → FAIL
claim / cluster 数量大幅波动               → FAIL
```

---

# I. 反作弊条款

## PF-G16 禁止用“假快”方式达标

以下任一行为，直接判定本 addition FAIL：

```
(a) 跳过 priority=2 章节但未记录
(b) 将全文论文按 abstract-only 逻辑处理
(c) 减少 topK 检索范围以牺牲 evidence 覆盖率换时间
(d) 不做 cross-paper matching
(e) 不做 contradiction analysis 却宣称全链路完成
(f) 使用 cached 旧结果但未标记 cache_hit
(g) phase fail 后仍继续后续 phase，并把总耗时算入“成功 run”
(h) 把 degraded 输出当正常输出参与性能统计
```

---

# J. Performance / Concurrency 整体门禁

## PF 整体放行条件

```
性能并发 Addition 通过条件:
━━━━━━━━━━━━━━━━━━━━━━━━━━━

  PF-G01 批量全链路总耗时             PASS
  PF-G02 达标依赖真实并发              PASS
  PF-G03 论文级并发能力                PASS
  PF-G04 Chunk级并发能力               PASS
  PF-G05 并发上限与资源保护            PASS
  PF-G06 Phase 0 性能                  PASS
  PF-G07 Phase 1 性能                  PASS
  PF-G08 Phase 2 性能                  PASS
  PF-G09 Phase 3 性能                  PASS
  PF-G10 LLM 调用吞吐                  PASS
  PF-G11 Embedding 批处理              PASS
  PF-G12 限流与退避                    PASS
  PF-G13 超时与失败隔离                PASS
  PF-G14 性能日志完整性                PASS
  PF-G15 并发下结果完整性              PASS
  PF-G16 禁止假快                      PASS

hard-fail:
  PF-G01, PF-G02, PF-G03, PF-G05,
  PF-G10, PF-G12, PF-G13, PF-G14, PF-G16

soft-fail:
  PF-G06, PF-G08, PF-G09, PF-G15
  (可标记 warning，但不得影响 PF-G01 的真实性)
