# 质量验收 PRD v1.0

> 日期: 2026-03-27  
> 范围: Phase 0 → Phase 3 全链路  
> 原则: 每个 Phase 的输出必须通过验收门禁后，才允许进入下一个 Phase  

---

## Phase 0 验收标准：清洗 + 切分 + 分块

### P0-G01 LaTeX 清洗完整性

| 项目 | 规则 |
|------|------|
| 通过条件 | 所有输出文本中不存在 `$...$` 包裹片段、不存在 `\mathsf`、`\mathrm`、`\textit`、`\%` 等 LaTeX 命令 |
| 检查方法 | 正则扫描: `/\$[^$]+\$\|\\math[a-z]+\|\\text[a-z]+\|\\%/` |
| 期望匹配数 | 0 |
| 不通过时 | 阻断，修复清洗规则后重跑 Phase 0 |

正例与反例:

```
✅ 78.54%          ❌ $78.54\%$
✅ I²=82%          ❌ $I^{2}=82\%$
✅ P<.0001         ❌ $P<.0001$
✅ n=7024          ❌ $\mathsf{n}=7024$
✅ 95% CI          ❌ $95\%$ confidence interval
✅ 25kg/m²         ❌ $25\mathrm{kg/m}^{2}$
```

### P0-G02 断词修复

| 项目 | 规则 |
|------|------|
| 通过条件 | 不存在被空格/换行打断的专有名词 |
| 检查方法 | 正则扫描: `/[A-Z]{2,}-\s+\d/` + 药物词典匹配 |
| 必须修复的模式 | `GLP- 1`→`GLP-1`, `SGLT- 2`→`SGLT-2`, `HbA- 1c`→`HbA1c` |
| 不通过时 | 阻断，修复断词规则后重跑 |

### P0-G03 章节类型识别

| 项目 | 规则 |
|------|------|
| 通过条件 | 每个 section 被正确分配类型和优先级 |
| 验证方式 | 抽检 3 篇论文，逐 section 核对 |

必须满足的分类规则:

```
标题含 "abstract"                    → ABSTRACT    priority=1
标题含 "intro"                       → INTRO       priority=2
标题含 "method" 或 "material"        → METHODS     priority=0 (跳过)
标题含 "result"                      → RESULTS     priority=1
标题含 "discussion"                  → DISCUSSION  priority=2
标题含 "conclusion"                  → CONCLUSION  priority=1
标题含 "reference"                   → REFERENCES  priority=0 (跳过)
标题含 "author"/"acknowledg"/"abbreviat"/"ethic"/"funding"
                                     → METADATA    priority=0 (跳过)
标题含 "star★methods"                → METADATA    priority=0 (跳过)
标题含 "highlights"                  → METADATA    priority=0 (跳过)
其他                                 → OTHER       priority=2
```

不通过判据:

```
❌ METHODS 或 REFERENCES 的 priority > 0
❌ METADATA 类章节（funding/ethics/author/acknowledgements）的 priority > 0
❌ ABSTRACT/RESULTS/CONCLUSION 未被识别（priority=0 或未出现）
```

### P0-G04 章节过滤生效

| 项目 | 规则 |
|------|------|
| 通过条件 | priority=0 的章节不产生任何 chunk |
| 检查方法 | 自动断言 |

```python
for chunk in all_chunks:
    assert chunk.section.priority > 0, \
        f"chunk {chunk.id} 来自 priority=0 的 section {chunk.section.type}"
    assert chunk.section.type not in [
        "METHODS", "REFERENCES", "METADATA"
    ], f"chunk {chunk.id} 来自应跳过的 section {chunk.section.type}"
```

### P0-G05 分块质量

| 指标 | 要求 |
|------|------|
| 单个 chunk 长度 | 200 ≤ 字符数 ≤ 2500 |
| 全文论文最少 chunk 数 | ≥ 6 (ABSTRACT≥1 + RESULTS≥2 + DISCUSSION≥2 + CONCLUSION≥1) |
| 仅摘要论文最少 chunk 数 | ≥ 1 |
| 章节标题 | 不作为独立 chunk，附加到所属第一个 chunk 的元数据 |
| chunk 不跨 section | 每个 chunk 只属于一个 section |

### P0-G06 表格提取

| 指标 | 要求 |
|------|------|
| 通过条件 | full.md 中每个 `<table>` 标签被解析为结构化对象 |
| 必须包含字段 | table_id, caption, headers[], rows[][], section_id, text_summary |
| text_summary | 非空，是表格内容的自然语言拼接，可被向量检索 |
| 表格也生成 chunk | 每个表格的 text_summary 作为独立 chunk，chunk_type="table" |

### P0-G07 图片处理

| 指标 | 要求 |
|------|------|
| 通过条件 | full.md 中每个 `![](images/...)` 被提取为图片对象 |
| 必须包含字段 | image_id, file, caption, section_id, type |
| type 推断规则 | caption 含 "forest plot"→forest_plot, "flowchart"→flowchart, "SUCRA"→ranking_chart |
| 图注也生成 chunk | 每个 caption 作为独立 chunk，chunk_type="figure" |

### P0 整体门禁

```
Phase 0 → Phase 1 的放行条件:
━━━━━━━━━━━━━━━━━━━━━━━━━━━

  P0-G01 LaTeX 清洗         PASS
  P0-G02 断词修复           PASS
  P0-G03 章节类型识别       PASS (抽检 3 篇)
  P0-G04 章节过滤           PASS
  P0-G05 分块质量           PASS
  P0-G06 表格提取           PASS (如有表格)
  P0-G07 图片处理           PASS (如有图片)

  任一 FAIL → 阻断，修复后重跑 Phase 0
```

---

## Phase 1 验收标准：LLM 提取

### P1-G01 LLM 调用覆盖率

| 指标 | 要求 |
|------|------|
| 通过条件 | 每个 priority>0 的 chunk 至少被 LLM 处理 1 次 |
| 检查方法 | `attempted_live_calls ≥ len(priority>0 chunks)` |
| 成功率 | `successful_live_calls / attempted_live_calls ≥ 0.9` |

不通过时处理:

```
chunk 调用失败 → 同层模型重试 1 次
仍失败 → 升级到上一层模型
仍失败 → 标记 quality_flag="chunk_skipped"，记录 skipped_chunk_ids[]
skipped_chunks / total_chunks > 0.2 → 整篇论文标记 degraded=true
```

### P1-G02 调用分层正确性

| 指标 | 要求 |
|------|------|
| 通过条件 | 模型分层与设计一致 |
| 检查方法 | 每条 claim 的 provider_tier 字段 |

```
必须满足:
  实体识别 (NER)                    → L1
  论点提取 (ABSTRACT/RESULTS/CONCLUSION) → L2
  论点提取 (INTRO/DISCUSSION)       → L1 (不确定时升级 L2)
  论据提取 + stance 判断            → L2
  同论文 claim 去重                 → L1

验证: 
  assert claims from ABSTRACT/RESULTS/CONCLUSION have provider_tier == "L2"
  如果全部 claims 都是 L1 → quality_flag="tier_violation"
  如果全部 claims 都是 L3 → quality_flag="cost_overrun"
```

### P1-G03 Claim 数量

| 论文类型 | 最低数量 | 预期范围 | 过多阈值 |
|---------|---------|---------|---------|
| 系统综述 / Meta分析 | 8 | 8-20 | >30 |
| RCT | 5 | 5-15 | >25 |
| 观察性研究 | 4 | 4-12 | >20 |
| 仅摘要 | 2 | 2-5 | >8 |

```
不通过处理:
  claim_count < 最低数量 → 触发升级重提取
    - L1 提取的章节 → 用 L2 重新提取
    - 检查是否有 priority>0 的 chunk 被跳过
    - 仍不足 → quality_flag="insufficient_claims"

  claim_count > 过多阈值 → 检查是否有方法描述/定义被误提取
    - 触发 P1-G06 质量过滤
```

### P1-G04 Claim Schema 完整性

每条 claim 必须包含以下字段:

```
┌──────────────────┬──────────────────────────────────────────────┬──────────┐
│ 字段             │ 合法值                                       │ 允许为空 │
├──────────────────┼──────────────────────────────────────────────┼──────────┤
│ claim_id         │ {paper_id}:claim:{NNN}                       │ 否       │
│ chunk_id         │ {paper_id}:chunk:{NNNN}                      │ 否       │
│ section_id       │ {paper_id}:section:{NNN}                     │ 否       │
│ claim_text       │ 非空字符串, len ≥ 20 字符                    │ 否       │
│ claim_type       │ efficacy | comparison | safety | ranking |   │ 否       │
│                  │ limitation | mechanism | observation         │          │
│ direction        │ positive | negative | neutral                │ 否       │
│ exact_quote      │ 原文逐字引用, len ≥ 15 字符                  │ 否       │
│ drugs            │ string[]                                     │ 是*      │
│ stats            │ string[]                                     │ 是*      │
│ strength         │ strong | moderate | weak                     │ 否       │
│ sig_flag         │ significant | not_significant | no_stats     │ 否       │
│ extraction_method│ live-llm | degraded                          │ 否       │
│ provider_tier    │ L1 | L2 | L3                                 │ 否       │
│ char_start       │ int (原文起始位置)                            │ 否       │
│ char_end         │ int (原文结束位置)                            │ 否       │
└──────────────────┴──────────────────────────────────────────────┴──────────┘

* drugs: 仅当 claim 确实不涉及任何药物时允许为 []
* stats: 仅当 claim 确实不含统计数据时允许为 []
```

```python
# 自动验证
VALID_TYPES = {"efficacy","comparison","safety","ranking","limitation","mechanism","observation"}
VALID_DIRECTIONS = {"positive","negative","neutral"}
VALID_STRENGTHS = {"strong","moderate","weak"}
VALID_SIG_FLAGS = {"significant","not_significant","no_stats"}

for claim in claims:
    assert claim.claim_id and re.match(r".+:claim:\d{3}", claim.claim_id)
    assert claim.chunk_id and re.match(r".+:chunk:\d{4}", claim.chunk_id)
    assert len(claim.claim_text) >= 20
    assert claim.claim_type in VALID_TYPES
    assert claim.direction in VALID_DIRECTIONS
    assert len(claim.exact_quote) >= 15
    assert claim.strength in VALID_STRENGTHS
    assert claim.sig_flag in VALID_SIG_FLAGS
    assert isinstance(claim.drugs, list)
    assert isinstance(claim.stats, list)
    assert isinstance(claim.char_start, int) and claim.char_start >= 0
    assert isinstance(claim.char_end, int) and claim.char_end > claim.char_start
```

### P1-G05 Claim 类型分布

| 指标 | 要求 |
|------|------|
| 类型多样性 | 一篇论文的 claims 至少覆盖 2 种不同 claim_type |
| 系统综述 | 必须包含 (efficacy 或 comparison) + (limitation 或 ranking) |
| RCT | 必须包含 (efficacy) + (safety 或 limitation) |

```
不通过处理:
  所有 claims 类型相同 → quality_flag="type_monotony"
  → 人工抽检该论文 prompt 是否正确
```

### P1-G06 Claim 内容质量 (负面过滤)

以下内容不应被提取为 claim，如果出现则自动拒绝:

```
拒绝规则:
━━━━━━━━

(a) 方法描述 → reject
    信号词: "we searched", "was performed", "were included",
            "was conducted", "were extracted", "was registered"
    
(b) 伦理/声明 → reject
    信号词: "ethics approval", "informed consent", "no conflict",
            "funding", "IRB"
    
(c) 定义 → reject
    信号词: "is defined as", "refers to", "is characterized by"
    
(d) 章节标题 → reject
    len(claim_text) < 20 或完全匹配某 section 标题
    
(e) 论文标题 → reject
    claim_text 与论文标题相似度 > 0.9

(f) 元数据 → reject
    信号词: "open access", "creative commons", "received.*accepted",
            "corresponding author", "highlights"

处理方式:
  命中 (a)-(f) → 从 claims[] 中移除
  记录 rejected_claims[] 及 rejection_reason
  rejected_count / (claim_count + rejected_count) > 0.5
    → quality_flag="prompt_quality_issue"，检查 prompt 模板
```

### P1-G07 P 值 / 统计量后处理一致性

```
规则:
  当 claim.stats[] 中包含 P 值:
    P < 0.05  → sig_flag 必须为 "significant"
    P ≥ 0.05  → sig_flag 必须为 "not_significant"
    
  当 claim.stats[] 中包含 CI:
    OR/HR 的 CI 包含 1  → sig_flag = "not_significant"
    MD 的 CI 包含 0     → sig_flag = "not_significant"
    
  当 claim.stats[] 为空:
    sig_flag 必须为 "no_stats"

  strength 联动:
    sig_flag = "not_significant" → strength 最高为 "weak"
    sig_flag = "significant" 且 P < 0.001 → strength 至少为 "moderate"
    
  矛盾检测:
    sig_flag = "not_significant" 且 strength = "strong" → 自动强制降级为 "weak"
    sig_flag = "significant" 且 strength = "weak" → 允许（保守判断合理）
```

### P1-G08 同论文 Claim 去重

```
规则:
  同一篇论文内，任意两条 claim 的嵌入余弦相似度 > 0.85 → 合并

  合并策略:
    保留来自更高优先级 section 的 claim
    优先级: RESULTS > CONCLUSION > ABSTRACT > DISCUSSION > INTRO
    同优先级时保留 stats[] 更丰富的
    
  验证:
    去重后任意两条 claim 的 cos_sim ≤ 0.85
    
  记录:
    merged_claim_pairs[] = [{kept: claim_id, removed: claim_id, similarity: float}]
```

### P1-G09 Evidence Schema 完整性

每条 evidence 必须包含:

```
┌──────────────────┬──────────────────────────────────────────┬──────────┐
│ 字段             │ 合法值                                   │ 允许为空 │
├──────────────────┼──────────────────────────────────────────┼──────────┤
│ evidence_id      │ {paper_id}:evidence:{NNN}                │ 否       │
│ claim_id         │ 指向一条已存在的 claim                    │ 否       │
│ chunk_id         │ 来源 chunk                               │ 否       │
│ text_span        │ 清洗后的证据文本 (无 LaTeX)               │ 否       │
│ exact_quote      │ 原文逐字引用                             │ 否       │
│ stance           │ support | contradict | partial           │ 否       │
│ type             │ statistical | tabular | empirical |      │ 否       │
│                  │ figure | citation | logical              │          │
│ strength         │ 1-5 整数                                 │ 否       │
│ char_start       │ int                                      │ 否       │
│ char_end         │ int                                      │ 否       │
│ confidence       │ 0.0-1.0                                  │ 否       │
└──────────────────┴──────────────────────────────────────────┴──────────┘
```

### P1-G10 Evidence 数量与覆盖

| 指标 | 要求 |
|------|------|
| 每条 claim 的最低 evidence 数 | ≥ 1 (全文论文), ≥ 0 (仅摘要) |
| 全文论文零 evidence 的 claim | 触发扩大检索 (K 从 6 增到 12) + 重新提取 |
| evidence.text_span | 不应包含未清洗的 LaTeX |

```
evidence.text_span 清洗验证:
  与 P0-G01 相同的 regex 扫描
  如果包含 LaTeX → FAIL，说明 Phase 0 清洗未覆盖到 evidence 引用的文本
```

### P1-G11 Evidence Strength 后处理

```
规则:
  type = "statistical" 且含 P < 0.05    → strength ≥ 4
  type = "statistical" 且 P ≥ 0.05     → strength ≤ 2
  type = "citation"                     → strength ≤ 3
  type = "logical"                      → strength ≤ 3
  
  矛盾检测:
    type = "statistical" 且 P < 0.001 且 strength < 4 → 自动升级为 4
    type = "logical" 且 strength = 5                  → 自动降级为 3
```

### P1-G12 Entity 质量

```
拒绝规则 (以下不是合法实体):
━━━━━━━━━━━━━━━━━━━━━━━━━━

  (a) 章节标题 → reject
      "abstract", "1. introduction", "2. materials and methods",
      "2.1. study design", "2.4. ethics", 等
      检查: entity.canonical_name 与任何 section 标题的匹配度

  (b) 论文标题 → reject
      entity.canonical_name 长度 > 50 字符 且与论文标题相似度 > 0.8

  (c) 元数据词汇 → reject
      "open access", "highlights", "creative commons",
      "star★methods", "funding information"

  (d) 普通英文单词 (非领域术语) → reject
      "weight", "loss", "lower", "higher", "research", "study"
      (除非作为复合术语的一部分，如 "weight loss" 是合法 metric 实体)

  (e) 截断的词 → reject 并修复
      "glp-" → 应为 "GLP-1" 或 "GLP-1 receptor agonist"

合法实体类型:
━━━━━━━━━━━

  Drug:       tirzepatide, semaglutide, liraglutide, dapagliflozin, ticagrelor
  Drug_class: GLP-1 receptor agonists, SGLT2 inhibitors
  Metric:     weight loss, BMI, HbA1c, OR, HR, SUCRA, I²
  Population: T2D, obesity, heart failure, PCOS
  Design:     RCT, systematic review, network meta-analysis

验证:
  rejected_entities / total_entities > 0.5
    → quality_flag="ner_quality_issue"，检查 NER 输入是否过滤了 priority=0 章节
```

### P1-G13 Entity 去重与归一化

```
规则:
  大小写归一: "Tirzepatide" = "tirzepatide" → 保留首字母大写
  缩写展开: "GLP-1 RA" 和 "GLP-1 receptor agonist" → 合并
  断词修复: "GLP-1" 不应出现为 "GLP-" 或 "GLP- 1"
  
  验证:
    同一实体不应出现多个 entity_id
    嵌入 cos_sim > 0.9 的两个实体 → 应被合并
```

### P1-G14 跨论文嵌入匹配

```
所有论文的 claims 完成提取后，计算跨论文嵌入矩阵:

  sim > 0.90 → 标记 EQUIVALENT
  0.70 < sim ≤ 0.90 → 标记 SIMILAR
  sim ≤ 0.70 → 不建边

验证:
  15 篇论文中 → EQUIVALENT + SIMILAR 边数 ≥ 10
  (同主题论文之间必然有观点重叠)
  
  如果边数 < 10 → quality_flag="low_cross_paper_overlap"
    可能原因: claim 提取质量差，或论文选题过于分散
```

### P1 整体门禁

```
Phase 1 → Phase 2 的放行条件:
━━━━━━━━━━━━━━━━━━━━━━━━━━━

  P1-G01 LLM 调用覆盖率            PASS
  P1-G02 调用分层正确性             PASS
  P1-G03 Claim 数量                PASS (每篇 ≥ 最低数量)
  P1-G04 Claim Schema 完整性       PASS (所有字段合法)
  P1-G05 Claim 类型分布             PASS
  P1-G06 Claim 内容质量             PASS (rejected < 50%)
  P1-G07 P 值后处理一致性           PASS
  P1-G08 同论文去重                 PASS
  P1-G09 Evidence Schema            PASS
  P1-G10 Evidence 数量              PASS (全文论文 claim 无零 evidence)
  P1-G11 Evidence Strength          PASS
  P1-G12 Entity 质量                PASS (rejected < 50%)
  P1-G13 Entity 去重                PASS
  P1-G14 跨论文匹配                 PASS (边数 ≥ 10)

  允许 soft-fail 的项 (标记 warning 但放行):
    P1-G05 类型分布 (warning, 不阻断)
    P1-G14 跨论文匹配 (warning, 不阻断)

  hard-fail (任一不通过则阻断):
    P1-G01, P1-G03, P1-G04, P1-G06, P1-G07, P1-G09, P1-G12
```

---

## Phase 2 验收标准：图构建 + 置信度传播

### P2-G01 图节点完整性

```
节点验证:
  Paper 节点数 = 输入论文数
  Claim 节点数 = Phase 1 所有论文的 claim 总数
  Evidence 节点数 = Phase 1 所有论文的 evidence 总数
  Drug 节点数 = Phase 1 去重后的 drug entity 数

  assert graph.paper_count == len(papers)
  assert graph.claim_count == sum(p.claim_count for p in papers)
  assert graph.evidence_count == sum(p.evidence_count for p in papers)
  assert graph.drug_count == len(deduplicated_drug_entities)
```

### P2-G02 图边完整性

```
必须存在的边类型:
  Paper ──CONTAINS──→ Claim        (每篇论文至少 1 条)
  Evidence ──SUPPORTS/CONTRADICTS──→ Claim  (每条 evidence 恰好 1 条)
  Claim ──ABOUT_DRUG──→ Drug       (claim.drugs 非空时)
  Claim ──EQUIVALENT/SIMILAR──→ Claim  (跨论文，来自 P1-G14)

验证:
  孤立 Claim 节点 (无任何 evidence 边) 数量:
    全文论文: = 0 (每条 claim 至少有 1 条 evidence)
    仅摘要论文: 允许存在
  
  无 CONTAINS 边的 Paper 节点: = 0
```

### P2-G03 边权计算正确性

```
每条 Evidence → Claim 边的权重 w 计算验证:

  w = (strength / 5) × type_w × section_w × sig_modifier

  type_w:
    statistical = 1.0, tabular = 0.95, empirical = 0.85,
    figure = 0.80, citation = 0.55, logical = 0.35

  section_w:
    RESULTS = 1.0, CONCLUSION = 0.95, ABSTRACT = 0.85,
    DISCUSSION = 0.65, INTRO = 0.40

  sig_modifier:
    P < 0.001 = 1.0, P < 0.01 = 0.95, P < 0.05 = 0.85,
    P ≥ 0.05 = 0.30, 无 P 值 = 0.70

验证:
  随机抽取 10 条边，手工计算 w，与系统输出对比
  误差 < 0.01
  
  w 的范围: 0 < w ≤ 1.0
  assert all(0 < edge.weight <= 1.0 for edge in evidence_edges)
```

### P2-G04 仅摘要论文降权

```
规则:
  is_abstract_only = true 的论文:
    其 CONTAINS 边权重 × 0.6
    paper_weight = 0.6 (用于置信度传播)

验证:
  for paper in papers:
    if paper.is_abstract_only:
      for edge in paper.contains_edges:
        assert edge.weight_modifier == 0.6
```

### P2-G05 跨论文立场判定

```
规则:
  EQUIVALENT 边 (sim > 0.90) → 默认 AGREE，不调用 LLM
  SIMILAR 边 (0.70 < sim ≤ 0.90) → 必须调用 LLM 判定

LLM 判定输出 schema:
  {
    relation: "AGREE" | "CONTRADICT" | "REFINE" | "INDEPENDENT",
    explanation: string (len ≥ 20),
    confidence: float (0-1)
  }

模型分层:
  初筛: L1 (嵌入 sim > 0.90 直接 AGREE, sim < 0.70 直接跳过)
  SIMILAR 区间: L1 先判 → 不确定时升级 L2
  
验证:
  所有 SIMILAR 边都有 relation 字段
  relation 取值在合法范围内
  INDEPENDENT 判定的边: sim 应在 0.70-0.80 区间 (高 sim 不太可能无关)
    sim > 0.85 且 relation="INDEPENDENT" → quality_flag="suspicious_independent"
```

### P2-G06 置信度传播收敛

```
规则:
  初始化: confidence_0 = sigmoid(local_score)
  迭代: 最多 30 轮
  阻尼: confidence = 0.7 × new + 0.3 × old
  收敛条件: max|new - old| < 0.001

验证:
  (a) 所有 Claim 都有 final_confidence 值
  (b) 0.0 < final_confidence < 1.0 (sigmoid 保证)
  (c) 迭代轮数 ≤ 30
  (d) 收敛标志 converged = true
  
  如果 converged = false (30 轮未收敛):
    quality_flag="propagation_not_converged"
    仍然使用第 30 轮结果，但标记 warning
```

### P2-G07 置信度合理性抽检

```
人工抽检 (3-5 条 claim):

  (a) 高置信 claim (confidence > 0.8):
    应该是多篇论文 AGREE + 有统计证据支持
    如果只有 1 篇论文提到 → suspicious

  (b) 低置信 claim (confidence < 0.3):
    应该是证据薄弱或有矛盾
    如果有 P < 0.001 的统计证据 → suspicious

  (c) 已知常识验证:
    "GLP-1 有效减重" → 应为高置信 (> 0.7)
    "P ≥ 0.05 的结论" → 应为低置信 (< 0.5)
```

### P2-G08 反馈闭环执行

```
触发条件验证:

  触发 1: 孤立高置信 Claim
    confidence > 0.7 且无跨论文 AGREE 边
    → 必须触发对其他论文的补检索
    → 记录 feedback_trigger_reason="isolated_high_confidence"

  触发 2: 零证据 Claim (全文论文)
    claim 无任何 evidence 边
    → 必须触发扩大检索 (K=6→12) + 包含 METHODS chunk
    → 记录 feedback_trigger_reason="zero_evidence"

  触发 3: 矛盾簇
    某 claim 的 CONTRADICT 边 > AGREE 边
    → 必须触发 L3 矛盾分析
    → 记录 feedback_trigger_reason="contradiction_cluster"

验证:
  feedback_rounds ≤ 2
  每轮新增实体 / 总实体 < 0.05 → 停止
  所有触发条件都被检查过 (即使没触发，也要记录 checked=true)
```

### P2-G09 L3 矛盾分析质量

```
当 CONTRADICT 边被检测到时，L3 分析必须输出:

  {
    claim_a: {id, text, paper_id},
    claim_b: {id, text, paper_id},
    contradiction_type: "direct" | "conditional" | "methodological",
    root_cause: string (len ≥ 50),
    possible_reasons: string[] (len ≥ 1),
    resolution: "a_stronger" | "b_stronger" | "unresolved" | "conditional",
    conditions: string[] (当 resolution="conditional" 时必填)
  }

验证:
  root_cause 不为空
  possible_reasons 至少 1 条
  如果 resolution="conditional" → conditions 非空
```

### P2 整体门禁

```
Phase 2 → Phase 3 的放行条件:
━━━━━━━━━━━━━━━━━━━━━━━━━━━

  P2-G01 图节点完整性              PASS
  P2-G02 图边完整性                PASS
  P2-G03 边权计算正确性            PASS (抽检 10 条)
  P2-G04 仅摘要论文降权            PASS
  P2-G05 跨论文立场判定            PASS
  P2-G06 置信度传播收敛            PASS
  P2-G07 置信度合理性              PASS (人工抽检)
  P2-G08 反馈闭环执行              PASS
  P2-G09 L3 矛盾分析 (如触发)     PASS

  允许 soft-fail:
    P2-G06 未收敛 (warning, 使用第 30 轮结果)
    P2-G07 合理性 (warning, 标记可疑项)

  hard-fail:
    P2-G01, P2-G02, P2-G03, P2-G05, P2-G08
```

---

## Phase 3 验收标准：聚合输出

### P3-G01 Claim 聚类质量

```
规则:
  按 EQUIVALENT + AGREE 边做连通分量聚类

验证:
  (a) 聚类不退化:
    cluster_count < paper_count (不应是一篇论文一个簇)
    如果 cluster_count == paper_count → FAIL
    
  (b) 跨论文簇存在:
    至少 30% 的 cluster 包含 ≥ 2 篇论文的 claims
    如果所有 cluster 都只含 1 篇论文 → FAIL (说明 Phase 2 跨论文匹配失败)
    
  (c) 簇大小合理:
    最大簇不超过总 claim 数的 50%
    单 claim 簇 (singleton) 占比 < 40%
```

### P3-G02 Cluster 标签质量

```
每个 cluster 必须有:
  representative: 代表性表述 (由 L2 生成或选择)
  global_confidence: 聚合置信度

标签质量验证:
  (a) representative 是完整的、可读的科学论断
      len(representative) ≥ 30 字符
      不是单个词 ("weight", "research", "resistance")
      不是章节名 ("primary outcomes", "star★methods")
      不是元数据 ("funding information", "open access")

  (b) representative 不重复任何论文标题

拒绝标签列表:
  "research", "study", "analysis", "results", "methods",
  "funding information", "star★methods", "highlights",
  "open access", "primary outcomes", "secondary outcomes",
  "introduction", "recommendation"

  如果 cluster 标签命中拒绝列表 → FAIL，L2 需重新生成代表性表述
```

### P3-G03 Cluster 详细输出完整性

```
每个 cluster 必须包含:

  {
    cluster_id: int,
    representative: string (len ≥ 30),
    global_confidence: float (0-1),
    type: efficacy | comparison | safety | ranking | limitation | mechanism,
    direction: positive | negative | neutral,
    
    by_paper: [
      {
        paper_id: string,
        is_full_text: bool,
        claim_text: string,
        exact_quote: string,
        location: {char_start: int, char_end: int},
        local_confidence: float,
        evidences: [
          {
            text: string,
            type: string,
            strength: int,
            quote: string,
            location: {char_start: int, char_end: int}
          }
        ]
      }
    ],
    
    cross_paper_stats: {
      papers_agree: int,
      papers_contradict: int,
      papers_refine: int,
      papers_not_mentioned: int,
      agreement_ratio: float,
      is_controversial: bool,
      avg_evidence_strength: float,
      dominant_evidence_type: string
    }
  }

验证:
  by_paper 中的 paper_id 都存在于输入论文集中
  papers_agree + papers_contradict + papers_refine + papers_not_mentioned = 总论文数
  agreement_ratio = papers_agree / (papers_agree + papers_contradict + papers_refine)
  is_controversial = true 当 papers_contradict ≥ 2 或 papers_contradict / papers_agree > 0.3
```

### P3-G04 横向对比矩阵

```
矩阵结构:
  行 = claim clusters
  列 = papers
  单元格 = {stance: ✓/✗/~/--, confidence: float}
  
  ✓ = 支持 (AGREE)
  ✗ = 矛盾 (CONTRADICT)
  ~ = 细化 (REFINE)
  -- = 未涉及

验证:
  (a) 矩阵维度正确:
    行数 = cluster_count
    列数 = paper_count
    
  (b) 每行至少有 1 个 ✓ (每个 cluster 至少有 1 篇论文支持)
  
  (c) 每列至少有 1 个非 -- 值 (每篇论文至少贡献了 1 个 cluster)
      如果某列全部为 -- → quality_flag="paper_no_contribution"
      (说明该论文的所有 claims 都是 singleton，需排查)
      
  (d) 列不应以不透明数字 (0/2/4/8/10/12) 填充
      必须是 stance + confidence 的组合
```

### P3-G05 争议报告质量

```
争议报告结构:
  {
    controversy_id: int,
    topic: string (len ≥ 20, 描述争议主题),
    side_a: {
      claim: string,
      papers: string[],
      key_evidence: string,
      confidence: float
    },
    side_b: {
      claim: string,
      papers: string[],
      key_evidence: string,
      confidence: float
    },
    possible_reasons: string[] (len ≥ 1),
    severity: "high" | "medium" | "low"
  }

验证:

  (a) 结构完整性:
    topic 不为空，不是泛化词 ("funding information", "research")
    side_a 和 side_b 的 papers[] 不重叠 (同一论文不应同时在两边)
    side_a.papers 和 side_b.papers 各至少 1 篇
    possible_reasons 至少 1 条且每条 len ≥ 20

  (b) 争议必须是跨论文的:
    side_a.papers ∩ side_b.papers = ∅
    如果争议只涉及 1 篇论文 → FAIL
    (单篇论文内的 claim 类型共存不算争议)

  (c) severity 合理性:
    high: 核心疗效结论矛盾 (如"药物 A 最好" vs "药物 B 最好")
    medium: 次要结论或限定条件不同
    low: 表述差异但本质不矛盾
    所有 severity 不应全部相同
    
  (d) summary 不应是模板化占位符:
    拒绝: "claim types observed: benefit, observation" (这不是争议描述)
    必须描述具体的矛盾内容

  (e) L3 生成验证:
    争议报告必须由 L3 模型生成
    如果 route.degraded = true → 整个报告标记 quality_flag="degraded_controversy"
    降级报告不应作为最终输出
```

### P3-G06 不存在降级静默

```
规则:
  任何 Phase 3 输出如果因模型不可用而降级:
    必须在输出中明确标记 degraded=true
    必须记录 degradation_reason
    不允许静默降级后假装正常输出

验证:
  如果 notes 中包含 "degraded heuristic extraction"
    → 所有输出的 degraded 字段必须为 true
    → quality_flag="degraded_output"
    → 该输出不应进入最终展示，需等 L3 恢复后重跑
```

### P3 整体门禁

```
Phase 3 最终交付条件:
━━━━━━━━━━━━━━━━━━━

  P3-G01 聚类不退化                PASS (cluster_count < paper_count)
  P3-G02 标签质量                  PASS (无拒绝词命中)
  P3-G03 详细输出完整性            PASS
  P3-G04 横向对比矩阵              PASS
  P3-G05 争议报告质量              PASS (跨论文 + 具体内容)
  P3-G06 无静默降级                PASS

  hard-fail:
    P3-G01, P3-G02, P3-G05, P3-G06

  soft-fail:
    P3-G03 (部分字段缺失 → warning)
    P3-G04 (矩阵维度问题 → warning)
```

---

## 全链路端到端验证

### E2E-01 当前输出 vs 验收标准对照

以下是当前实际输出在本 PRD 下的验收结果:

```
Phase 0:
  P0-G01 LaTeX 清洗        ❌ FAIL  evidence 中仍含 $\mathsf{n}=7024$
  P0-G02 断词修复          ❌ FAIL  "glp-" 出现在实体中
  P0-G03 章节类型识别      ❌ FAIL  "funding information" 未被标记为 METADATA
  P0-G04 章节过滤          ❌ FAIL  章节标题被 NER 当成实体
  P0-G05 分块质量          ⚠️ 不确定 (仅 776 prompt token → 可能只有 1-2 chunk)
  → Phase 0 门禁: ❌ BLOCKED

Phase 1:
  P1-G01 调用覆盖率        ❌ FAIL  attempted_live_calls=1, 应 ≥6
  P1-G02 分层正确性        ✅ PASS  使用了 L2 (Deepseek-reasoner)
  P1-G03 Claim 数量        ❌ FAIL  2 条 < 最低 8 条 (系统综述)
  P1-G04 Schema 完整性     ❌ FAIL  缺少 direction/exact_quote/drugs/stats/strength/sig_flag
  P1-G05 类型分布          ❌ FAIL  全部为 "benefit"，类型单一
  P1-G06 内容质量          ✅ PASS  2 条 claim 确实是论点
  P1-G07 P 值后处理        ❌ FAIL  无 sig_flag 字段
  P1-G09 Evidence Schema   ❌ FAIL  缺少 stance/type/strength
  P1-G10 Evidence 数量     ⚠️ 勉强 (每条 claim 1 条 evidence)
  P1-G12 Entity 质量       ❌ FAIL  12 个实体中 7 个是章节标题
  → Phase 1 门禁: ❌ BLOCKED

Phase 2:
  → 因 Phase 1 阻断，不应执行

Phase 3:
  → 因 Phase 2 阻断，不应执行
  → 实际上跳过了门禁直接执行，产出了低质量结果
```

### E2E-02 门禁执行强制性

```
规则:
  Phase N 的门禁未通过时，Phase N+1 绝对不允许启动
  不允许 "跳过门禁先跑后面看看"
  不允许 "门禁失败但标记 warning 继续"（soft-fail 项除外）

  违反此规则的运行 → 整个 run 标记 invalid=true
  当前 run (44845836-...) → invalid=true
```

### E2E-03 修复后重新验收流程

```
1. 修复 Phase 0 清洗规则 → 重跑 Phase 0 → 验收 P0-G01~G07
2. Phase 0 PASS → 修复 Phase 1 prompt + 调用循环 → 重跑 Phase 1 → 验收 P1-G01~G14
3. Phase 1 PASS → 实现 Phase 2 图构建 → 跑 Phase 2 → 验收 P2-G01~G09
4. Phase 2 PASS → 跑 Phase 3 → 验收 P3-G01~G06
5. 全部 PASS → 交付
```
