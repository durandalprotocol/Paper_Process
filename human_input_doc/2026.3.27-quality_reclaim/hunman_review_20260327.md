

# 架构设计 vs 实际输出：偏差诊断

您的架构设计本身是**非常优秀的**——分层清晰、模型分配合理、有反馈闭环、有验证点。问题不在于设计，而在于**实现过程中多个环节严重降级或跳过**。让我逐层对比分析。

---

## 🔍 逐 Phase 偏差定位

### Phase 0：清洗 + 切分 + 分块

| 设计目标 | 实际表现（从输出反推） | 偏差程度 |
|---------|---------------------|---------|
| LaTeX清洗：`$I^{2}=82\%$` → `I²=82%` | `"glp-"` 出现在实体中，断词未修复 | 🔴 严重 |
| 断词修复：`"GLP- 1"` → `"GLP-1"` | clusters.json 里实体是 `"glp-"` 而非 `"GLP-1"` | 🔴 严重 |
| 章节类型识别：按标题关键词分类 | `"star★methods"` 被当成主题聚类标签 → 说明方法章节没被跳过 | 🔴 严重 |
| `"funding information"` 应属 METADATA(跳过) | 它成了一个 cluster 并产生了4个 claims | 🔴 严重 |
| 表格提取 → text_summary | 无证据表明表格被正确处理 | ⚠️ 不确定 |

**诊断：Phase 0 的规则层要么没有实现，要么实现了但没有生效。** 这是最根本的问题——垃圾进，垃圾出。

---

### Phase 1：实体提取 + 论点提取

| 设计目标 | 实际表现 | 偏差程度 |
|---------|---------|---------|
| **论点 vs 描述的区分**：IGNORE method descriptions, definitions, ethics | `"funding information"` 产生了 claims（claim type: benefit, observation） | 🔴 严重 |
| 预期 ~150 条 claims（15篇） | 10篇论文仅产生 ~39 条 claims（按 clusters.json 的 claim_count 合计） | 🔴 严重不足 |
| **claim 类型**：efficacy / comparison / safety / ranking / limitation | 实际输出的类型是 `benefit / observation / uncertainty` — 与设计的 schema 不一致 | 🔴 schema 偏离 |
| **drugs / stats 字段提取** | 实体中出现的是 `"highlights"`, `"open access"`, `"lower"` — 不是药物/统计量 | 🔴 NER 失败 |
| **P值显著性自动标记** | 无任何 sig_flag 或 strength 信息出现在输出中 | 🔴 缺失 |
| **exact_quote + 原文定位** | 输出中无 exact_quote、无 char_start/end | 🔴 缺失 |
| L1 做简单 NER → L2 做核心论点提取 | 看起来全部用了同一个低质量模型，或 prompt 严重偏离设计 | 🔴 分层未生效 |

**诊断：Phase 1 是质量崩塌的核心——要么 prompt 没有按设计实现，要么 L1/L2 分层根本没有执行。**

---

### Phase 2：图构建 + 置信度传播

| 设计目标 | 实际表现 | 偏差程度 |
|---------|---------|---------|
| **建图**：Paper → Claim → Evidence 三层 | matrix.json 只有 paper × dimension 的数值矩阵，看不到 claim 级别的图结构 | 🔴 退化 |
| **跨论文立场判定**：AGREE / CONTRADICT / REFINE / INDEPENDENT | 无任何跨论文关系出现 | 🔴 未执行 |
| **置信度传播**：sigmoid + 迭代收敛 | 无 confidence 数值出现在任何输出中 | 🔴 未执行 |
| **反馈触发**：孤立 claim → 补提取；矛盾簇 → 深入分析 | 无反馈闭环的痕迹 | 🔴 未执行 |
| matrix.json 的数值含义应是置信度或 claim 计数 | 数值是 0/2/4/8/10/12，含义不明，无说明 | 🔴 语义丢失 |

**诊断：Phase 2 基本上被跳过了。** matrix.json 看起来更像是某种简单的关键词频次统计，而不是设计中的置信度传播结果。

---

### Phase 3：聚合输出

| 设计目标 | 实际表现 | 偏差程度 |
|---------|---------|---------|
| **Claim 聚类**：按 EQUIVALENT + AGREE 边做连通分量 | 每个 cluster 只含 1 篇论文 → 聚类退化（因为 Phase 2 没有跨论文边） | 🔴 退化 |
| **代表性表述**：L2 从簇内选最清晰的一句话 | 标签是 `"research"`, `"star★methods"`, `"funding information"` — 不是 claim 表述 | 🔴 失败 |
| **横向对比矩阵**：簇 × 论文 × 置信度 | matrix.json 的列是维度名称（primary outcomes 等），不是论点簇 | 🔴 schema 完全不同 |
| **争议报告**：side_a vs side_b + 矛盾原因分析 | 所有争议都是单篇论文内部的 claim 类型共存，无跨论文对立 | 🔴 未实现 |
| **L3 生成最终报告** | 系统自己承认 `"degraded heuristic extraction"` — L3 没有被成功调用 | 🔴 降级 |

---

## 📊 偏差全景图

```
设计                          实际
──────────────────────────────────────────────────

Phase 0  规则清洗/切分          ❌ 断词未修、metadata未过滤
         ↓                        ↓ (脏数据透传)
Phase 1  L1 NER + L2 论点提取   ❌ NER 抓到垃圾实体
         L2 论据+stance判断         claim 数量严重不足
         ↓                        schema 与设计不一致
         ↓                        ↓
Phase 2  图构建 + 置信度传播    ❌ 基本跳过
         L1→L2 跨论文立场          无跨论文关系
         L3 矛盾分析               无置信度传播
         反馈闭环                   无反馈
         ↓                        ↓
Phase 3  算法聚类 + L3 报告     ❌ 聚类退化为 1:1
         横向对比矩阵               争议报告空洞
         争议报告                   L3 未成功调用
```

---

## 🎯 根因分析（按影响排序）

### 根因 #1：Phase 0 清洗规则未生效 → 污染全链路

**影响范围：100%**

- `funding information`、`star★methods`、`ethics`、`author` 等章节的内容没有被过滤
- 这些内容进入 Phase 1 后被当成正文提取 claim
- `"GLP-1"` 被断成 `"glp-"` 说明断词修复没跑

**修复方案：**
```python
# 最小验证：输出 Phase 0 结果后，检查
assert all(s.type != "METADATA" for s in sections if s.priority > 0)
assert "glp-" not in full_text_cleaned  # 断词修复生效
assert "funding" not in [s.type for s in sections if s.priority > 0]
```

---

### 根因 #2：L1/L2/L3 分层调用未实现

**影响范围：80%**

从输出质量判断，所有 LLM 任务很可能被路由到了同一个低质量模型，或者 prompt 极度简化。证据：
- claim 类型用的是 `benefit/observation/uncertainty` 而不是设计的 `efficacy/comparison/safety/ranking/limitation`
- 实体包含 `"highlights"`, `"open access"` — 说明 NER prompt 没有做好约束
- controversy-report 自己说了 `"degraded heuristic extraction"`

**修复方案：**
```
1. 在每个 LLM 调用上加 model_used 字段到输出
2. 验证：Phase 1 核心章节是否真的用了 L2
3. 验证：矛盾分析是否真的用了 L3
4. 如果 L3 不可用 → 明确报错，而不是静默降级
```

---

### 根因 #3：Phase 2 图构建和置信度传播被跳过

**影响范围：60%**

这导致：
- 没有跨论文关系 → 聚类退化
- 没有置信度 → 无法排序论点重要性
- 没有反馈闭环 → 遗漏的 claim 无法补救

可能原因：
- Phase 1 输出的 claims 太少/质量太差，导致嵌入相似度计算无法产生有效边
- 或者 Phase 2 的代码直接因异常而被 try/except 吞掉了

---

### 根因 #4：论文选择/输入问题

10 篇论文中：
- 1 篇全零（`43f27450`）— 可能是非研究性文献
- 至少 2 篇的 claims 来自 metadata 区域

说明输入端没有做**论文准入筛选**（inclusion criteria），或者 full.md 的解析质量本身就有问题。

---

## 🛠️ 修复优先级建议

```
优先级 1（立即）：
━━━━━━━━━━━━━━━━
☐ 修复 Phase 0 清洗规则
  - 验证断词修复（GLP-1, SGLT2 等）
  - 验证 METADATA/METHODS/REFERENCES 章节被正确跳过
  - 加 Phase 0 输出的自动断言检查

☐ 修复 claim 提取 prompt
  - 使用设计文档中的 prompt（你设计的 prompt 本身很好）
  - 确保 claim schema 是 efficacy/comparison/safety/ranking/limitation
  - 确保有 exact_quote 和 drugs/stats 字段

优先级 2（核心）：
━━━━━━━━━━━━━━━━
☐ 实现 L1/L2/L3 路由
  - 明确记录每个任务用了哪个模型
  - L3 不可用时 → 报错而非静默降级

☐ 实现 Phase 2 图构建
  - 先跑嵌入相似度
  - 验证是否能产生 EQUIVALENT/SIMILAR 边
  - 如果边太少 → 阈值可能需要调整

优先级 3（增强）：
━━━━━━━━━━━━━━━━
☐ 实现置信度传播
☐ 实现反馈闭环
☐ 实现 L3 争议报告




# 中间产物深度诊断：论文 `6b096273`

这篇论文恰好是你整个语料中**质量最好的一篇**（GLP-1 受体激动剂减重的系统综述/meta分析），但中间产物暴露了大量实现层的问题。让我逐文件分析。

---

## 1. `claims.json` — 论点提取

### ✅ 做对了什么

| 项目 | 状态 | 说明 |
|------|------|------|
| 模型路由 | ✅ | 确实用了 L2（Deepseek-reasoner），与架构设计一致 |
| 实际调用 LLM | ✅ | `mode: "live-llm"`，非降级 |
| claim 内容质量 | ✅ | 两条 claim 确实是论点，不是方法描述 |
| 可追溯性 | ✅ | 有 chunk_id、section_id |

### 🔴 严重问题

**问题 1：只提取了 2 条 claims — 严重不足**

这篇论文是一篇系统综述 + 网络 meta 分析，从 evidence 中的原文可以看到，至少应该有：

```
应该提取的 claims（根据 evidence 原文反推）：
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. ✅ GLP-1 类药物减重比例高于安慰剂（78.54% vs 26.53%）
   → 已提取

2. ✅ GLP-1 受体激动剂显著增加减重可能性
   → 已提取

3. ❌ 汇总 OR = 11.37（95% CI: 8.10–15.98, P < .0001）
   → 未提取为独立 claim（这是核心统计结论）

4. ❌ 研究间异质性高（I² = 82%）
   → 未提取（这是 limitation 类 claim）

5. ❌ Tirzepatide 排名最高（SUCRA 91.2%）
   → 未提取（这是 ranking 类 claim）

6. ❌ Semaglutide 排名第二（SUCRA 85.4%）
   → 未提取（这是 ranking 类 claim）

7. ❌ 纳入 21 项 RCT，n = 7024
   → 未提取为 observation（说明证据基础大小）

8. ❌ 论文可能还有 Discussion 中的 limitation、
   安全性观察等 → 完全未触及
```

**实际提取率：2/8+ = ~25%**

---

**问题 2：Prompt 只送了 776 个 token**

```json
"usage": {
    "prompt_tokens": 776,
    "completion_tokens": 3226,
    "total_tokens": 4002
}
```

776 个 prompt token 意味着什么？

```
你设计的 prompt 模板本身约 ~300 token
776 - 300 = ~476 token 给了论文内容
476 token ≈ 350 个英文单词 ≈ 大约 2 个段落
```

**而这篇论文的全文至少有数千个 token。** 这说明：

> **只有 1-2 个 chunk 被送入了 LLM，其余章节完全没有被处理。**

与你的架构设计对比：

| 设计 | 实际 |
|------|------|
| 对**每个** priority>0 的 section 的**每个** chunk 调用 LLM | 只调用了 **1 次**（`attempted_live_calls: 1`） |
| 第一轮：ABSTRACT + CONCLUSION + RESULTS | 看起来只处理了 ABSTRACT 的 1-2 个 chunk |
| 第二轮：INTRO + DISCUSSION | 完全没执行 |

---

**问题 3：claim_type schema 偏离设计**

| 设计 | 实际 |
|------|------|
| `efficacy \| comparison \| safety \| ranking \| limitation \| mechanism` | `benefit` |
| 6 种类型，语义精确 | 1 种类型，过于笼统 |

`"benefit"` 把所有正面结论混为一谈。而你的设计中明确区分了：
- efficacy（有效性）
- comparison（比较）
- ranking（排名）

这些在后续的跨论文对比中是**关键区分维度**。

---

**问题 4：缺少设计中要求的关键字段**

```json
// 实际输出
{
    "claim_text": "...",
    "claim_type": "benefit",
    "score": 1.0
}

// 设计要求
{
    "claim": "...",
    "type": "efficacy|comparison|...",
    "direction": "positive|negative|neutral",      // ❌ 缺失
    "exact_quote": "verbatim sentence(s)",          // ❌ 缺失
    "drugs": ["tirzepatide", "semaglutide"],        // ❌ 缺失
    "stats": ["OR=11.37", "P<.0001", "I²=82%"],    // ❌ 缺失
    "strength": "strong|moderate|weak"              // ❌ 缺失
}
```

缺失字段的连锁影响：

```
没有 drugs[]     → Phase 1.3 实体收集无法从 claim 字段收集药物
                 → 只能靠独立 NER，而 NER 质量很差

没有 stats[]     → Phase 1 的 P 值后处理规则无法执行
                 → sig_flag 无法生成
                 → Phase 2 的 sig_modifier 权重无法计算

没有 strength    → Phase 2 边权计算缺少 strength/5 因子

没有 exact_quote → Phase 1.5 原文定位无法执行
                 → char_start/char_end 无法生成
                 → 前端无法高亮原文
```

---

## 2. `entities.json` — 实体提取

### 🔴 几乎完全失败

12 个实体中的质量分类：

| 实体 | 类型 | 质量 |
|------|------|------|
| `"weight"` | 普通名词 | ❌ 应该是 `"weight loss"` 作为 metric |
| `"loss"` | 普通名词 | ❌ 单独没有意义 |
| `"glp-"` | 截断的药物名 | 🔴 Phase 0 断词修复未生效 |
| `"placebo"` | 对照组 | ⚠️ 勉强有用 |
| `"glp-1 receptor agonists for weight loss a systematic review..."` | 完整论文标题 | 🔴 NER 严重错误 |
| `"abstract"` | 章节标题 | 🔴 不是实体 |
| `"1. introduction"` | 章节标题 | 🔴 不是实体 |
| `"2. materials and methods"` | 章节标题 | 🔴 不是实体 |
| `"2.1. study design"` | 子章节标题 | 🔴 不是实体 |
| `"2.2. data collection"` | 子章节标题 | 🔴 不是实体 |
| `"2.3. statistical analysis"` | 子章节标题 | 🔴 不是实体 |
| `"2.4. ethics"` | 子章节标题 | 🔴 不是实体 |

**统计：**
- 有效实体：0-1 个（`placebo` 勉强算）
- 章节标题被当成实体：7 个（58%）
- 应该提取但完全遗漏的：

```
应该提取的实体：
━━━━━━━━━━━━━━
Drug:       tirzepatide, semaglutide, liraglutide, 
            exenatide, GLP-1 receptor agonists（类别）
Metric:     weight loss rate, OR, SUCRA, I², BMI
Population: obesity, T2D（如有）
Design:     RCT, systematic review, network meta-analysis
```

**根因：NER 的输入没有经过 Phase 0 过滤。** 整个 full.md 的目录结构（章节标题）被当成文本送入了 NER 模型，模型把标题当成了"实体"。

---

## 3. `evidences.json` — 论据提取

### ⚠️ 质量中等，但暴露了上游问题

**做对了：**
- evidence 确实找到了最关键的统计段落
- confidence 0.95 是合理的

**问题：**

| 问题 | 详情 |
|------|------|
| **LaTeX 未清洗** | `$\\mathsf{n}=7024$`、`$78.54\\%$`、`$I^{2}=82\\%$` 原封不动出现在 text_span 中 |
| **text_span 就是 exact_quote** | 但 claim 本身没有 exact_quote 字段 — 信息存在但位置错了 |
| **缺少设计中的字段** | 没有 `stance`（support/contradict/partial）、没有 `type`（statistical/tabular/...）、没有 `strength`（1-5） |
| **只有 2 条 evidence** | 一篇系统综述的证据远不止 2 条 |

**设计要求 vs 实际：**

```json
// 设计要求
{
    "evidence_text": "what the evidence says",
    "exact_quote": "verbatim",
    "source_chunk": "[1]-[6]",
    "stance": "support|contradict|partial",    // ❌ 缺失
    "type": "statistical|tabular|...",          // ❌ 缺失
    "strength": "1-5"                           // ❌ 缺失
}

// 实际输出
{
    "text_span": "原文（含未清洗的 LaTeX）",
    "location_hint": "section id",
    "confidence": 0.95
}
```

---

## 📊 问题因果链

```
根因 1                        根因 2                      根因 3
Phase 0 未生效                Prompt 与设计不一致           调用循环未实现
    │                             │                           │
    ▼                             ▼                           ▼
LaTeX 未清洗               claim schema 错误           只调用了 1 次 LLM
章节标题未过滤             缺少 drugs/stats/strength      只处理了 1-2 个 chunk
断词未修复                 claim_type 用了 "benefit"      RESULTS/DISCUSSION 未触及
    │                             │                           │
    ▼                             ▼                           ▼
NER 把标题当实体           后处理规则无法执行            claim 数量严重不足
"glp-" 截断               sig_flag 无法生成             2/8+ = 25% 提取率
    │                             │                           │
    └─────────────┬───────────────┘                           │
                  ▼                                           │
            Phase 2 输入质量极差 ◄─────────────────────────────┘
                  │
                  ▼
            跨论文匹配失败
            聚类退化
            争议报告空洞
```

---

## 🛠️ 这篇论文的正确处理方式（按你的设计）

```
Step 0: 清洗
━━━━━━━━━━━
  "$78.54\\%$" → "78.54%"
  "$I^{2}=82\\%$" → "I²=82%"
  "GLP- 1" → "GLP-1"
  过滤: METHODS, ETHICS, REFERENCES 章节

Step 1.1: 章节识别 (规则)
━━━━━━━━━━━━━━━━━━━━━━━
  "Abstract"              → ABSTRACT (priority 1)
  "1. Introduction"       → INTRO (priority 2)
  "2. Materials and..."   → METHODS (priority 0, 跳过)
  "2.4. Ethics"           → METADATA (priority 0, 跳过)
  "3. Results"            → RESULTS (priority 1)
  "4. Discussion"         → DISCUSSION (priority 2)
  "5. Conclusion"         → CONCLUSION (priority 1)

Step 1.1c: NER (L1)
━━━━━━━━━━━━━━━━━━━
  只对 priority>0 的文本跑 NER
  → tirzepatide, semaglutide, liraglutide, GLP-1 RA, placebo
  → weight loss, OR, SUCRA, I², BMI
  → obesity, RCT

Step 1.2: 论点提取 (L2) — 第一轮
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  对 ABSTRACT 每个 chunk → L2
  对 RESULTS 每个 chunk → L2
  对 CONCLUSION 每个 chunk → L2
  预期：~6-8 条 claims

Step 1.3: 论点提取 (L1) — 第二轮
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  对 INTRO 每个 chunk → L1
  对 DISCUSSION 每个 chunk → L1
  预期：+2-4 条 claims

Step 1.4: 论据提取 (L2)
━━━━━━━━━━━━━━━━━━━━━━
  对每条 claim → 嵌入检索 Top6 chunks → L2 判断 stance
  预期：每条 claim 2-4 条 evidence

总预期：8-12 claims × 3 evidences = 24-36 条 evidence
实际得到：2 claims × 1 evidence each = 2 条 evidence
```

---

## 💡 最关键的修复点（针对这篇论文暴露的问题）

### 1. 修复 chunk 循环调用

```python
# 当前（推测）：只调用了 1 次
result = llm_extract_claims(chunks[0])  # 只处理了第一个 chunk

# 应该是：
for section in sorted(sections, key=lambda s: s.priority, reverse=True):
    if section.priority == 0:
        continue
    for chunk in section.chunks:
        result = llm_extract_claims(chunk, section_type=section.type)
        all_claims.extend(result)
```

### 2. 修复 Prompt Schema

```python
# 当前 prompt 返回的 schema
{"claim_text": str, "claim_type": "benefit", "score": float}

# 应该用你设计文档中的 schema
{"claim": str, "type": "efficacy|comparison|ranking|...", 
 "direction": str, "exact_quote": str, 
 "drugs": list, "stats": list, "strength": str}
```

### 3. 在 NER 之前过滤输入

```python
# 当前：把整个 full.md 送入 NER（包括目录）
entities = ner_extract(full_md)  # 章节标题也被当成输入

# 应该是：
filtered_text = "\n".join(
    chunk.text for chunk in chunks 
    if chunk.section.priority > 0
)
entities = ner_extract(filtered_text)
```

---

## 总结

> 这篇论文的中间产物证实了之前的诊断：**架构设计没问题，但实现层在三个关键环节出了错**：
> 
> 1. **Phase 0 清洗/过滤未生效**（LaTeX 残留、章节标题未过滤）
> 2. **LLM 调用循环缺失**（只调了 1 次而非 N 次）
> 3. **Prompt schema 与设计文档不一致**（缺少 drugs/stats/strength 等关键字段）
> 
> 这三个问题修好后，仅这一篇论文的产出就能从 2 claims / 0 有效实体 → 8-12 claims / 10+ 有效实体，质量提升 4-6 倍。






# 中间产物深度诊断：论文 `6b096273`

这篇论文恰好是你整个语料中**质量最好的一篇**（GLP-1 受体激动剂减重的系统综述/meta分析），但中间产物暴露了大量实现层的问题。让我逐文件分析。

---

## 1. `claims.json` — 论点提取

### ✅ 做对了什么

| 项目 | 状态 | 说明 |
|------|------|------|
| 模型路由 | ✅ | 确实用了 L2（Deepseek-reasoner），与架构设计一致 |
| 实际调用 LLM | ✅ | `mode: "live-llm"`，非降级 |
| claim 内容质量 | ✅ | 两条 claim 确实是论点，不是方法描述 |
| 可追溯性 | ✅ | 有 chunk_id、section_id |

### 🔴 严重问题

**问题 1：只提取了 2 条 claims — 严重不足**

这篇论文是一篇系统综述 + 网络 meta 分析，从 evidence 中的原文可以看到，至少应该有：

```
应该提取的 claims（根据 evidence 原文反推）：
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

1. ✅ GLP-1 类药物减重比例高于安慰剂（78.54% vs 26.53%）
   → 已提取

2. ✅ GLP-1 受体激动剂显著增加减重可能性
   → 已提取

3. ❌ 汇总 OR = 11.37（95% CI: 8.10–15.98, P < .0001）
   → 未提取为独立 claim（这是核心统计结论）

4. ❌ 研究间异质性高（I² = 82%）
   → 未提取（这是 limitation 类 claim）

5. ❌ Tirzepatide 排名最高（SUCRA 91.2%）
   → 未提取（这是 ranking 类 claim）

6. ❌ Semaglutide 排名第二（SUCRA 85.4%）
   → 未提取（这是 ranking 类 claim）

7. ❌ 纳入 21 项 RCT，n = 7024
   → 未提取为 observation（说明证据基础大小）

8. ❌ 论文可能还有 Discussion 中的 limitation、
   安全性观察等 → 完全未触及
```

**实际提取率：2/8+ = ~25%**

---

**问题 2：Prompt 只送了 776 个 token**

```json
"usage": {
    "prompt_tokens": 776,
    "completion_tokens": 3226,
    "total_tokens": 4002
}
```

776 个 prompt token 意味着什么？

```
你设计的 prompt 模板本身约 ~300 token
776 - 300 = ~476 token 给了论文内容
476 token ≈ 350 个英文单词 ≈ 大约 2 个段落
```

**而这篇论文的全文至少有数千个 token。** 这说明：

> **只有 1-2 个 chunk 被送入了 LLM，其余章节完全没有被处理。**

与你的架构设计对比：

| 设计 | 实际 |
|------|------|
| 对**每个** priority>0 的 section 的**每个** chunk 调用 LLM | 只调用了 **1 次**（`attempted_live_calls: 1`） |
| 第一轮：ABSTRACT + CONCLUSION + RESULTS | 看起来只处理了 ABSTRACT 的 1-2 个 chunk |
| 第二轮：INTRO + DISCUSSION | 完全没执行 |

---

**问题 3：claim_type schema 偏离设计**

| 设计 | 实际 |
|------|------|
| `efficacy \| comparison \| safety \| ranking \| limitation \| mechanism` | `benefit` |
| 6 种类型，语义精确 | 1 种类型，过于笼统 |

`"benefit"` 把所有正面结论混为一谈。而你的设计中明确区分了：
- efficacy（有效性）
- comparison（比较）
- ranking（排名）

这些在后续的跨论文对比中是**关键区分维度**。

---

**问题 4：缺少设计中要求的关键字段**

```json
// 实际输出
{
    "claim_text": "...",
    "claim_type": "benefit",
    "score": 1.0
}

// 设计要求
{
    "claim": "...",
    "type": "efficacy|comparison|...",
    "direction": "positive|negative|neutral",      // ❌ 缺失
    "exact_quote": "verbatim sentence(s)",          // ❌ 缺失
    "drugs": ["tirzepatide", "semaglutide"],        // ❌ 缺失
    "stats": ["OR=11.37", "P<.0001", "I²=82%"],    // ❌ 缺失
    "strength": "strong|moderate|weak"              // ❌ 缺失
}
```

缺失字段的连锁影响：

```
没有 drugs[]     → Phase 1.3 实体收集无法从 claim 字段收集药物
                 → 只能靠独立 NER，而 NER 质量很差

没有 stats[]     → Phase 1 的 P 值后处理规则无法执行
                 → sig_flag 无法生成
                 → Phase 2 的 sig_modifier 权重无法计算

没有 strength    → Phase 2 边权计算缺少 strength/5 因子

没有 exact_quote → Phase 1.5 原文定位无法执行
                 → char_start/char_end 无法生成
                 → 前端无法高亮原文
```

---

## 2. `entities.json` — 实体提取

### 🔴 几乎完全失败

12 个实体中的质量分类：

| 实体 | 类型 | 质量 |
|------|------|------|
| `"weight"` | 普通名词 | ❌ 应该是 `"weight loss"` 作为 metric |
| `"loss"` | 普通名词 | ❌ 单独没有意义 |
| `"glp-"` | 截断的药物名 | 🔴 Phase 0 断词修复未生效 |
| `"placebo"` | 对照组 | ⚠️ 勉强有用 |
| `"glp-1 receptor agonists for weight loss a systematic review..."` | 完整论文标题 | 🔴 NER 严重错误 |
| `"abstract"` | 章节标题 | 🔴 不是实体 |
| `"1. introduction"` | 章节标题 | 🔴 不是实体 |
| `"2. materials and methods"` | 章节标题 | 🔴 不是实体 |
| `"2.1. study design"` | 子章节标题 | 🔴 不是实体 |
| `"2.2. data collection"` | 子章节标题 | 🔴 不是实体 |
| `"2.3. statistical analysis"` | 子章节标题 | 🔴 不是实体 |
| `"2.4. ethics"` | 子章节标题 | 🔴 不是实体 |

**统计：**
- 有效实体：0-1 个（`placebo` 勉强算）
- 章节标题被当成实体：7 个（58%）
- 应该提取但完全遗漏的：

```
应该提取的实体：
━━━━━━━━━━━━━━
Drug:       tirzepatide, semaglutide, liraglutide, 
            exenatide, GLP-1 receptor agonists（类别）
Metric:     weight loss rate, OR, SUCRA, I², BMI
Population: obesity, T2D（如有）
Design:     RCT, systematic review, network meta-analysis
```

**根因：NER 的输入没有经过 Phase 0 过滤。** 整个 full.md 的目录结构（章节标题）被当成文本送入了 NER 模型，模型把标题当成了"实体"。

---

## 3. `evidences.json` — 论据提取

### ⚠️ 质量中等，但暴露了上游问题

**做对了：**
- evidence 确实找到了最关键的统计段落
- confidence 0.95 是合理的

**问题：**

| 问题 | 详情 |
|------|------|
| **LaTeX 未清洗** | `$\\mathsf{n}=7024$`、`$78.54\\%$`、`$I^{2}=82\\%$` 原封不动出现在 text_span 中 |
| **text_span 就是 exact_quote** | 但 claim 本身没有 exact_quote 字段 — 信息存在但位置错了 |
| **缺少设计中的字段** | 没有 `stance`（support/contradict/partial）、没有 `type`（statistical/tabular/...）、没有 `strength`（1-5） |
| **只有 2 条 evidence** | 一篇系统综述的证据远不止 2 条 |

**设计要求 vs 实际：**

```json
// 设计要求
{
    "evidence_text": "what the evidence says",
    "exact_quote": "verbatim",
    "source_chunk": "[1]-[6]",
    "stance": "support|contradict|partial",    // ❌ 缺失
    "type": "statistical|tabular|...",          // ❌ 缺失
    "strength": "1-5"                           // ❌ 缺失
}

// 实际输出
{
    "text_span": "原文（含未清洗的 LaTeX）",
    "location_hint": "section id",
    "confidence": 0.95
}
```

---

## 📊 问题因果链

```
根因 1                        根因 2                      根因 3
Phase 0 未生效                Prompt 与设计不一致           调用循环未实现
    │                             │                           │
    ▼                             ▼                           ▼
LaTeX 未清洗               claim schema 错误           只调用了 1 次 LLM
章节标题未过滤             缺少 drugs/stats/strength      只处理了 1-2 个 chunk
断词未修复                 claim_type 用了 "benefit"      RESULTS/DISCUSSION 未触及
    │                             │                           │
    ▼                             ▼                           ▼
NER 把标题当实体           后处理规则无法执行            claim 数量严重不足
"glp-" 截断               sig_flag 无法生成             2/8+ = 25% 提取率
    │                             │                           │
    └─────────────┬───────────────┘                           │
                  ▼                                           │
            Phase 2 输入质量极差 ◄─────────────────────────────┘
                  │
                  ▼
            跨论文匹配失败
            聚类退化
            争议报告空洞
```

---

## 🛠️ 这篇论文的正确处理方式（按你的设计）

```
Step 0: 清洗
━━━━━━━━━━━
  "$78.54\\%$" → "78.54%"
  "$I^{2}=82\\%$" → "I²=82%"
  "GLP- 1" → "GLP-1"
  过滤: METHODS, ETHICS, REFERENCES 章节

Step 1.1: 章节识别 (规则)
━━━━━━━━━━━━━━━━━━━━━━━
  "Abstract"              → ABSTRACT (priority 1)
  "1. Introduction"       → INTRO (priority 2)
  "2. Materials and..."   → METHODS (priority 0, 跳过)
  "2.4. Ethics"           → METADATA (priority 0, 跳过)
  "3. Results"            → RESULTS (priority 1)
  "4. Discussion"         → DISCUSSION (priority 2)
  "5. Conclusion"         → CONCLUSION (priority 1)

Step 1.1c: NER (L1)
━━━━━━━━━━━━━━━━━━━
  只对 priority>0 的文本跑 NER
  → tirzepatide, semaglutide, liraglutide, GLP-1 RA, placebo
  → weight loss, OR, SUCRA, I², BMI
  → obesity, RCT

Step 1.2: 论点提取 (L2) — 第一轮
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  对 ABSTRACT 每个 chunk → L2
  对 RESULTS 每个 chunk → L2
  对 CONCLUSION 每个 chunk → L2
  预期：~6-8 条 claims

Step 1.3: 论点提取 (L1) — 第二轮
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  对 INTRO 每个 chunk → L1
  对 DISCUSSION 每个 chunk → L1
  预期：+2-4 条 claims

Step 1.4: 论据提取 (L2)
━━━━━━━━━━━━━━━━━━━━━━
  对每条 claim → 嵌入检索 Top6 chunks → L2 判断 stance
  预期：每条 claim 2-4 条 evidence

总预期：8-12 claims × 3 evidences = 24-36 条 evidence
实际得到：2 claims × 1 evidence each = 2 条 evidence
```

---

## 💡 最关键的修复点（针对这篇论文暴露的问题）

### 1. 修复 chunk 循环调用

```python
# 当前（推测）：只调用了 1 次
result = llm_extract_claims(chunks[0])  # 只处理了第一个 chunk

# 应该是：
for section in sorted(sections, key=lambda s: s.priority, reverse=True):
    if section.priority == 0:
        continue
    for chunk in section.chunks:
        result = llm_extract_claims(chunk, section_type=section.type)
        all_claims.extend(result)
```

### 2. 修复 Prompt Schema

```python
# 当前 prompt 返回的 schema
{"claim_text": str, "claim_type": "benefit", "score": float}

# 应该用你设计文档中的 schema
{"claim": str, "type": "efficacy|comparison|ranking|...", 
 "direction": str, "exact_quote": str, 
 "drugs": list, "stats": list, "strength": str}
```

### 3. 在 NER 之前过滤输入

```python
# 当前：把整个 full.md 送入 NER（包括目录）
entities = ner_extract(full_md)  # 章节标题也被当成输入

# 应该是：
filtered_text = "\n".join(
    chunk.text for chunk in chunks 
    if chunk.section.priority > 0
)
entities = ner_extract(filtered_text)
```

---

## 总结

> 这篇论文的中间产物证实了之前的诊断：**架构设计没问题，但实现层在三个关键环节出了错**：
> 
> 1. **Phase 0 清洗/过滤未生效**（LaTeX 残留、章节标题未过滤）
> 2. **LLM 调用循环缺失**（只调了 1 次而非 N 次）
> 3. **Prompt schema 与设计文档不一致**（缺少 drugs/stats/strength 等关键字段）
> 
