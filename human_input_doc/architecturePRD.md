# 极简架构：仅 full.md + images/

---

## 输入

```
15篇论文 × 2样东西：
  full.md     → 全部文字内容
  images/     → 全部图表图片


---

## 总架构

```
15 × (full.md + images/)
          │
          ▼
┌─────────────────────┐
│  Phase 0            │
│  清洗 + 切分 + 分块  │
│  (纯规则)           │
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐
│  Phase 1            │
│  LLM 提取           │
│  论点 + 论据 + 实体  │
└────────┬────────────┘
         │
         ▼
┌─────────────────────┐     ┌──────────┐
│  Phase 2            │◄────│ 反馈补提取│
│  图构建 + 置信度传播  │────►│          │
└────────┬────────────┘     └──────────┘
         │
         ▼
┌─────────────────────┐
│  Phase 3            │
│  聚合输出            │
└─────────────────────┘
```

---

## Phase 0：清洗 + 切分 + 分块

```
┌─────────────────────────────────────────────────────────┐
│  输入：full.md + images/                                 │
│  输出：Sections[] + Chunks[] + Tables[] + ImageDescs[]   │
│  工具：正则 + HTML解析器，零LLM                          │
│                                                         │
│  Step 0.1  文本清洗                                      │
│  ─────────────────                                      │
│                                                         │
│  (a) LaTeX → 纯文本                                     │
│      $78.54\%$           → 78.54%                       │
│      $I^{2}=82\%$        → I²=82%                       │
│      $P<.0001$           → P<.0001                      │
│      $\mathrm{CI}$       → CI                           │
│      $\mathsf{n}=7024$   → n=7024                       │
│      $95\%$              → 95%                          │
│      $25\mathrm{kg/m}^{2}$ → 25kg/m²                    │
│                                                         │
│  (b) 断词修复                                            │
│      "GLP- 1" → "GLP-1"                                │
│      "weight\nreduction" → "weight reduction"           │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 0.2  章节切分                                      │
│  ─────────────────                                      │
│                                                         │
│  按 # 标题切，识别章节类型：                              │
│                                                         │
│  标题文本 → 类型判断规则：                                │
│    含 "abstract"          → ABSTRACT    (分析)           │
│    含 "intro"             → INTRO       (分析)           │
│    含 "method"/"material" → METHODS     (跳过)           │
│    含 "result"            → RESULTS     (分析)           │
│    含 "discussion"        → DISCUSSION  (分析)           │
│    含 "conclusion"        → CONCLUSION  (分析)           │
│    含 "reference"         → REFERENCES  (跳过)           │
│    含 "author"/"acknowledg"/"abbreviat"                  │
│                           → METADATA    (跳过)           │
│    含 "ethic"             → METADATA    (跳过)           │
│    其他                   → OTHER       (分析)           │
│                                                         │
│  输出：                                                  │
│  sections = [                                           │
│    { id:"s0", type:"ABSTRACT",   priority:1, text:""}, │
│    { id:"s1", type:"INTRO",      priority:2, text:""}, │
│    { id:"s2", type:"METHODS",    priority:0, text:""}, │
│    { id:"s3", type:"RESULTS",    priority:1, text:""}, │
│    { id:"s4", type:"DISCUSSION", priority:2, text:""}, │
│    { id:"s5", type:"CONCLUSION", priority:1, text:""}, │
│  ]                                                      │
│  priority: 1=最先处理  2=次优先  0=跳过                  │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 0.3  表格提取                                      │
│  ─────────────────                                      │
│                                                         │
│  full.md 中的 <table> 标签 → 解析为结构化数据             │
│                                                         │
│  每个表格生成：                                          │
│  {                                                      │
│    table_id: "T1",                                      │
│    caption: 表格上方最近的文本,                           │
│    headers: ["Study","Event","Total",...],               │
│    rows: [[...], [...], ...],                           │
│    section_id: 所属章节,                                 │
│    text_summary: 把表格转成一段自然语言描述               │
│                  (规则拼接，不用LLM)                      │
│  }                                                      │
│                                                         │
│  text_summary示例：                                      │
│  "Table 2: Zhang2024: Mazdutide 38/49(77.5%)            │
│   vs Placebo 10/51(19.6%); Wadden2023: Tirzepatide      │
│   251/287(87.5%) vs Placebo 48/282(17.0%); ..."         │
│                                                         │
│  为什么要转成文本？                                      │
│    因为后面LLM检索论据时                                  │
│    表格数据也需要被搜到                                   │
│    但向量检索是基于文本的                                 │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 0.4  图片处理                                      │
│  ─────────────────                                      │
│                                                         │
│  full.md 中的 ![](images/xxx.jpg) → 找到图注             │
│                                                         │
│  图注在full.md中通常紧跟在图片引用后面：                   │
│    ![](images/277776ae...)                               │
│    Figure 2. Forest plot (the rate of weight loss...)    │
│                                                         │
│  提取为：                                                │
│  {                                                      │
│    image_id: "F2",                                      │
│    file: "images/277776ae...jpg",                       │
│    caption: "Figure 2. Forest plot...",                  │
│    section_id: 所属章节,                                 │
│    type: 从caption推断                                   │
│          含"forest plot" → forest_plot                   │
│          含"flowchart"   → flowchart                     │
│          含"SUCRA"       → ranking_chart                 │
│          其他            → general                       │
│  }                                                      │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 0.5  分块                                          │
│  ────────────                                           │
│                                                         │
│  对每个 priority>0 的 section：                           │
│    按段落自然分块                                         │
│    段落太长(>2000字) → 按句号切分再合并到~1500字           │
│    段落太短(<200字) → 和下一段合并                        │
│                                                         │
│  每个chunk附加：                                         │
│  {                                                      │
│    chunk_id: "paper01_C03",                             │
│    paper_id: "paper01",                                 │
│    section_type: "RESULTS",                             │
│    text: "...",                                         │
│    has_stats: true/false,                               │
│      (正则检测: 含OR/CI/P值/百分比/I²)                    │
│    referenced_tables: ["T2"],                           │
│      (正则检测: 含"Table X")                              │
│    referenced_figures: ["F2"],                           │
│      (正则检测: 含"Figure X"/"Fig. X")                   │
│  }                                                      │
│                                                         │
│  表格和图注也生成独立chunk：                              │
│    表格chunk = table.text_summary                        │
│    图注chunk = image.caption                             │
│    标记 chunk_type = "table" / "figure"                  │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Phase 0 总输出（每篇论文）：                             │
│                                                         │
│    Sections[]  → 章节结构+类型+优先级                    │
│    Chunks[]    → 分块文本+元数据                         │
│    Tables[]    → 结构化表格+文本摘要                     │
│    Figures[]   → 图片信息+图注                           │
│                                                         │
│  ✅ 验证点 M0：                                          │
│    随机看3篇论文的清洗结果                                │
│    LaTeX是否清干净？章节是否切对？表格是否解析完整？      │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 1：LLM + 嵌入 实体提取

```
┌─────────────────────────────────────────────────────────┐
│  输入：Phase 0 的 Sections[] + Chunks[] + Tables[]       │
│  输出：Claims[] + Evidences[] + Entities[]               │
│                                                         │
│  Step 1.1  LLM论点提取                                  │
│  ──────────────────────                                 │
│                                                         │
│  调用顺序（按priority）：                                │
│    第一轮：ABSTRACT + CONCLUSION + RESULTS               │
│    第二轮：INTRO + DISCUSSION                            │
│    第三轮：只在反馈闭环触发时才处理其他                    │
│                                                         │
│  对每个待处理section的每个chunk调用LLM：                  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │  Prompt：                                       │    │
│  │                                                 │    │
│  │  SYSTEM:                                        │    │
│  │  "You extract scientific claims from medical    │    │
│  │   research papers. A claim is a falsifiable     │    │
│  │   assertion the authors make based on evidence."│    │
│  │                                                 │    │
│  │  USER:                                          │    │
│  │  "Paper: {paper_id}                             │    │
│  │   Section: {section_type}                       │    │
│  │                                                 │    │
│  │   Text:                                         │    │
│  │   ---                                           │    │
│  │   {chunk_text}                                  │    │
│  │   ---                                           │    │
│  │                                                 │    │
│  │   IGNORE these (NOT claims):                    │    │
│  │   - titles, author names                        │    │
│  │   - method descriptions ('we searched PubMed')  │    │
│  │   - definitions ('obesity is defined as...')    │    │
│  │   - ethics statements                           │    │
│  │                                                 │    │
│  │   EXTRACT these (ARE claims):                   │    │
│  │   - efficacy findings                           │    │
│  │   - comparative results (drug A > drug B)       │    │
│  │   - statistical conclusions                     │    │
│  │   - safety observations                         │    │
│  │   - rankings                                    │    │
│  │   - limitations found                           │    │
│  │                                                 │    │
│  │   Return JSON array:                            │    │
│  │   [{                                            │    │
│  │     'claim': normalized claim statement,        │    │
│  │     'type': efficacy|comparison|safety|          │    │
│  │             ranking|limitation|mechanism,        │    │
│  │     'direction': positive|negative|neutral,     │    │
│  │     'exact_quote': verbatim sentence(s),        │    │
│  │     'drugs': [drug names mentioned],            │    │
│  │     'stats': [statistical values cited],        │    │
│  │     'strength': strong|moderate|weak            │    │
│  │   }]                                            │    │
│  │                                                 │    │
│  │   If no claims found, return []"                │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  P值显著性自动标记（规则后处理，不依赖LLM判断）：         │
│    stats中含P值 → 解析数字                               │
│      P < 0.05  → sig_flag = significant                 │
│      P >= 0.05 → sig_flag = not_significant             │
│      CI含1(OR) 或含0(MD) → sig_flag = not_significant   │
│    strength自动降级：                                    │
│      LLM说strong但sig_flag=not_significant              │
│      → 强制改为 weak                                    │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 1.2  LLM论据提取                                  │
│  ──────────────────────                                 │
│                                                         │
│  对每个Claim找论据：                                     │
│                                                         │
│  (a) 嵌入检索                                            │
│      Claim.claim_text → embedding                       │
│      同论文所有Chunks → embeddings                       │
│      取 cos_sim Top6                                    │
│      表格chunk和图注chunk也参与检索                       │
│                                                         │
│  (b) LLM提取                                            │
│  ┌─────────────────────────────────────────────────┐    │
│  │  "Claim: {claim_text}                           │    │
│  │                                                 │    │
│  │   Candidate evidence passages:                  │    │
│  │   [1] {chunk_1}                                 │    │
│  │   [2] {chunk_2}                                 │    │
│  │   ...                                           │    │
│  │   [6] {chunk_6}                                 │    │
│  │                                                 │    │
│  │   For each passage that contains evidence       │    │
│  │   for or against the claim, extract:            │    │
│  │   {                                             │    │
│  │     'evidence_text': what the evidence says,    │    │
│  │     'exact_quote': verbatim,                    │    │
│  │     'source_chunk': [1]-[6],                    │    │
│  │     'stance': support|contradict|partial,       │    │
│  │     'type': statistical|tabular|empirical|      │    │
│  │             figure|citation|logical,            │    │
│  │     'strength': 1-5                             │    │
│  │   }"                                            │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  统计证据自动加强（规则后处理）：                         │
│    evidence.type=statistical 且含 P<0.05                 │
│    → strength 至少为 4                                   │
│                                                         │
│    evidence.type=statistical 且 P>=0.05                  │
│    → strength 最高为 2                                   │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 1.3  实体收集                                      │
│  ──────────────────                                     │
│                                                         │
│  从所有Claim的drugs/stats字段收集：                       │
│                                                         │
│  Drug实体（嵌入去重）：                                   │
│    "tirzepatide" / "Tirzepatide" → 合并                  │
│    "semaglutide" / "Semaglutide" → 合并                  │
│    "GLP-1 agonists" → 保留为类别实体                     │
│                                                         │
│  Metric实体：                                            │
│    weight_loss_rate / OR / SUCRA / I² / BMI              │
│                                                         │
│  Population实体（从section文本中提取）：                   │
│    T2D / obesity_without_diabetes / PCOS                 │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 1.4  嵌入编码 + 跨论文匹配                         │
│  ────────────────────────────────                       │
│                                                         │
│  所有15篇论文的所有Claim → embedding矩阵                  │
│                                                         │
│  跨论文两两计算cos_sim：                                  │
│    sim > 0.90 → EQUIVALENT（说的是同一件事）              │
│    0.70 < sim < 0.90 → SIMILAR（相关，需进一步判断）      │
│    sim < 0.70 → 无关，不建边                             │
│                                                         │
│  同论文内：                                              │
│    sim > 0.85 → 合并去重（同一论点说了两遍）              │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 1.5  原文定位                                      │
│  ──────────────────                                     │
│                                                         │
│  每个exact_quote → fuzzy match回full.md                  │
│    记录 char_start, char_end                             │
│    记录 所属chunk_id → 可追溯到section                   │
│                                                         │
│  没有layout.json也能定位：                                │
│    通过char_offset + 段落号                              │
│    前端展示时可以在full.md中高亮                           │
│    如果需要PDF定位 → 未来再接layout.json                  │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Phase 1 总输出（所有15篇论文合并）：                     │
│                                                         │
│    Claims[] ≈ 150条                                     │
│      每条含: text, type, direction, strength,            │
│              drugs, stats, sig_flag,                     │
│              exact_quote, paper_id, section_type,        │
│              char_start, char_end                        │
│                                                         │
│    Evidences[] ≈ 500条                                   │
│      每条含: text, quote, stance, type, strength,        │
│              claim_id, chunk_id, paper_id                │
│                                                         │
│    Entities{drugs:[], metrics:[], populations:[]}        │
│                                                         │
│    CrossLinks[] ≈ 论点间的EQUIVALENT和SIMILAR关系        │
│                                                         │
│  ✅ 验证点 M1：                                          │
│    人工检查3篇论文：                                      │
│    论点是否真的是论点（不是方法描述/定义）？               │
│    论据是否真的支持对应论点？                              │
│    P>0.05的论点是否被标记为weak？                         │
│    通过 → 进入Phase 2                                    │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 2：图构建 + 置信度传播

```
┌─────────────────────────────────────────────────────────┐
│  输入：Phase 1 的全部输出                                │
│  输出：每个Claim的全局置信度 + 关系网络                   │
│                                                         │
│  Step 2.1  建图                                         │
│  ──────────                                             │
│                                                         │
│  节点：                                                  │
│    Paper     × 15                                       │
│    Claim     × ~150                                     │
│    Evidence  × ~500                                     │
│    Drug      × ~10                                      │
│                                                         │
│  边：                                                    │
│    Paper ──CONTAINS──→ Claim                            │
│                                                         │
│    Evidence ──SUPPORTS(w)──→ Claim                      │
│    Evidence ──CONTRADICTS(w)──→ Claim                   │
│                                                         │
│      w = (strength/5)                                   │
│          × type_w                                       │
│          × section_w                                    │
│          × sig_modifier                                 │
│                                                         │
│      type_w:                                            │
│        statistical = 1.0                                │
│        tabular     = 0.95                               │
│        empirical   = 0.85                               │
│        figure      = 0.80                               │
│        citation    = 0.55                               │
│        logical     = 0.35                               │
│                                                         │
│      section_w:                                         │
│        RESULTS    = 1.0                                 │
│        CONCLUSION = 0.95                                │
│        ABSTRACT   = 0.85                                │
│        DISCUSSION = 0.65                                │
│        INTRO      = 0.40                                │
│                                                         │
│      sig_modifier:                                      │
│        P < 0.001  → 1.0                                 │
│        P < 0.01   → 0.95                                │
│        P < 0.05   → 0.85                                │
│        P >= 0.05  → 0.30   ← 大幅降权                   │
│        无P值      → 0.70   ← 中等                       │
│                                                         │
│    Claim ──EQUIVALENT(sim)──→ Claim  (跨论文)           │
│    Claim ──SIMILAR(sim)──→ Claim     (跨论文)           │
│    Claim ──ABOUT_DRUG──→ Drug                           │
│                                                         │
│  仅摘要论文特殊处理：                                    │
│    该Paper节点标记 is_abstract_only = true               │
│    其CONTAINS边权重 × 0.6                               │
│    原因：有论点但缺论据，影响力打折                       │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.2  跨论文立场判定                                │
│  ────────────────────────                               │
│                                                         │
│  对每条 SIMILAR 边的Claim对 调用LLM：                    │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │  "Paper A claims: {claim_a}                     │    │
│  │   Paper B claims: {claim_b}                     │    │
│  │                                                 │    │
│  │   Relationship:                                 │    │
│  │   AGREE - same conclusion                       │    │
│  │   CONTRADICT - opposite conclusions             │    │
│  │   REFINE - one extends/qualifies the other      │    │
│  │   INDEPENDENT - related topic but no stance     │    │
│  │                                                 │    │
│  │   Return:                                       │    │
│  │   { relation, explanation, confidence(0-1) }"   │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  SIMILAR边 → 替换为具体关系类型                          │
│  EQUIVALENT边 → 默认AGREE，不需要LLM判断                 │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.3  置信度传播                                    │
│  ────────────────────                                   │
│                                                         │
│  初始化：                                                │
│    每个Claim初始分：                                     │
│      local = Σ(support边.w) - Σ(contradict边.w)         │
│              ─────────────────────────────────           │
│                  Σ(所有evidence边.w)                     │
│                                                         │
│      无evidence的Claim(常见于摘要论文):                   │
│        local = 0.5 (中性起点)                            │
│                                                         │
│      confidence_0 = sigmoid(local)                      │
│                                                         │
│  迭代：                                                  │
│  ┌─────────────────────────────────────────────────┐    │
│  │  repeat (max 30轮):                             │    │
│  │                                                 │    │
│  │    for each Claim_i:                            │    │
│  │                                                 │    │
│  │      S_internal = local_score(i)                │    │
│  │        # 本论文内证据得分（已算好，不变）         │    │
│  │                                                 │    │
│  │      S_cross = 0                                │    │
│  │        for Claim_j in AGREE neighbors:          │    │
│  │          S_cross += confidence(j)               │    │
│  │                     × edge.sim                  │    │
│  │                     × paper_weight(j)           │    │
│  │                                                 │    │
│  │        for Claim_j in CONTRADICT neighbors:     │    │
│  │          S_cross -= confidence(j)               │    │
│  │                     × edge.sim                  │    │
│  │                     × paper_weight(j)           │    │
│  │                                                 │    │
│  │        for Claim_j in REFINE neighbors:         │    │
│  │          S_cross += 0.5 × confidence(j)         │    │
│  │                     × edge.sim                  │    │
│  │                                                 │    │
│  │      raw = 0.4 × S_internal                     │    │
│  │          + 0.6 × S_cross                        │    │
│  │        # 跨论文权重更大                          │    │
│  │        # 因为同行佐证比自己说有效更可信           │    │
│  │                                                 │    │
│  │      confidence_new(i) = sigmoid(raw)           │    │
│  │                                                 │    │
│  │    阻尼：                                       │    │
│  │      confidence = 0.7 × new + 0.3 × old         │    │
│  │                                                 │    │
│  │    收敛检查：                                    │    │
│  │      max|new - old| < 0.001 → 停止              │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  paper_weight:                                          │
│    全文论文 = 1.0                                       │
│    摘要论文 = 0.6                                       │
│    (未来可接入引用数/IF加权)                              │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.4  反馈触发                                      │
│  ──────────────                                         │
│                                                         │
│  检查图结构异常：                                        │
│                                                         │
│  触发1：孤立高置信Claim                                  │
│    某Claim置信度>0.7但无跨论文AGREE边                    │
│    → 对其他论文的相关section重新LLM搜索                   │
│    → 可能发现被遗漏的等价论点                             │
│                                                         │
│  触发2：零证据Claim(全文论文)                             │
│    全文论文的某Claim找不到任何Evidence                    │
│    → 扩大chunk检索范围(K从6增到12)                       │
│    → 包含METHODS章节的chunk                              │
│    → 重新LLM提取                                        │
│                                                         │
│  触发3：矛盾簇                                          │
│    某Claim簇中CONTRADICT边 > AGREE边                    │
│    → LLM深入分析矛盾原因                                │
│    → 可能细化为CONDITION关系                             │
│      （不同人群/不同药物剂量/不同随访时间导致）            │
│                                                         │
│  反馈上限：最多2轮                                       │
│  收敛条件：新增实体 < 5% 总量                            │
│                                                         │
│  ✅ 验证点 M2：                                          │
│    检查置信度排序是否合理：                                │
│    "GLP-1有效减重"应该是最高置信度                        │
│    "Semaglutide优于其他药(P=0.08)"应该是低置信度         │
│    跨论文矛盾是否被正确检测？                              │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 3：聚合输出

```
┌─────────────────────────────────────────────────────────┐
│  输入：图 + 置信度 + 所有实体                            │
│  输出：人可读的分析结果                                   │
│                                                         │
│  Step 3.1  Claim聚类                                    │
│  ───────────────────                                    │
│                                                         │
│  按 EQUIVALENT + AGREE 边做连通分量                      │
│  每个连通分量 = 一个"论点簇"                              │
│                                                         │
│  这篇GLP-1论文预期的簇：                                 │
│                                                         │
│  簇1: "GLP-1类药物有效减重(vs安慰剂)"                    │
│    参与论文: 可能12/15篇都提到                           │
│    全局置信度: ~0.95 (几乎所有论文都同意)                 │
│    证据总量: 很多统计证据                                 │
│                                                         │
│  簇2: "Tirzepatide效果最好"                              │
│    参与论文: 可能5/15篇提到                              │
│    全局置信度: ~0.75                                     │
│    可能与"Semaglutide最好"矛盾                           │
│                                                         │
│  簇3: "Semaglutide效果优于其他药"                        │
│    参与论文: 可能4/15篇提到                              │
│    全局置信度: ~0.50 (有P=0.08不显著的问题)              │
│                                                         │
│  簇4: "研究间存在高异质性"                                │
│    参与论文: 可能8/15篇提到                              │
│    全局置信度: ~0.85                                     │
│    这是limitation类论点                                  │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 3.2  每个簇的详细输出                              │
│  ────────────────────────                               │
│                                                         │
│  {                                                      │
│    cluster_id: 1,                                       │
│    representative: "GLP-1 receptor agonists             │
│      significantly increase weight loss                 │
│      compared to placebo",                              │
│    global_confidence: 0.95,                             │
│    type: "efficacy",                                    │
│    direction: "positive",                               │
│                                                         │
│    by_paper: [                                          │
│      {                                                  │
│        paper_id: "paper_01",                            │
│        is_full_text: true,                              │
│        claim_text: "GLP-1 receptor agonists             │
│          significantly increase the likelihood          │
│          of weight loss versus placebo",                │
│        exact_quote: "Weight loss rates were             │
│          significantly higher...(OR:11.37...)",         │
│        location: {char_start:4523, char_end:4621},      │
│        local_confidence: 0.93,                          │
│                                                         │
│        evidences: [                                     │
│          {                                              │
│            text: "OR=11.37, 95%CI:8.10-15.98,           │
│                   P<.0001",                             │
│            type: "statistical",                         │
│            strength: 5,                                 │
│            quote: "...",                                │
│            location: {char_start:..., char_end:...}     │
│          },                                             │
│          {                                              │
│            text: "78.54% vs 26.53%",                    │
│            type: "empirical",                           │
│            strength: 4,                                 │
│            ...                                          │
│          }                                              │
│        ]                                                │
│      },                                                 │
│      {                                                  │
│        paper_id: "paper_03",                            │
│        claim_text: "...",                               │
│        ...                                              │
│      }                                                  │
│    ],                                                   │
│                                                         │
│    cross_paper_stats: {                                 │
│      papers_agree: 12,                                  │
│      papers_contradict: 0,                              │
│      papers_refine: 2,                                  │
│      papers_not_mentioned: 1,                           │
│      agreement_ratio: 0.86,                             │
│      is_controversial: false,                           │
│      avg_evidence_strength: 4.2,                        │
│      dominant_evidence_type: "statistical"              │
│    }                                                    │
│  }                                                      │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 3.3  横向对比矩阵                                  │
│  ────────────────────                                   │
│                                                         │
│              P01   P02   P03   P04  ...  P15            │
│  簇1:GLP-1   ✓.93  ✓.88  ✓.91  ✓.85      ✓.60*        │
│  有效减重                                               │
│                                                         │
│  簇2:替尔泊  ✓.78  ✓.72  -.--  ✗.65      -.--          │
│  肽最好                                                 │
│                                                         │
│  簇3:司美格  ✗.45  -.--  ✓.70  ✓.68      -.--          │
│  鲁肽最好                                               │
│                                                         │
│  簇4:高异    ✓.82  ✓.79  -.--  ✓.85      -.--          │
│  质性                                                   │
│                                                         │
│  ✓=支持  ✗=矛盾  -=未涉及  *=仅摘要论文                 │
│  数字=该论文对该论点的局部置信度                          │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 3.4  争议报告                                      │
│  ──────────────                                         │
│                                                         │
│  自动生成：                                              │
│  {                                                      │
│    controversy_id: 1,                                   │
│    topic: "哪种GLP-1药物减重效果最好",                   │
│    side_a: {                                            │
│      claim: "Tirzepatide最好",                          │
│      papers: ["P01","P02","P08"],                       │
│      key_evidence: "SUCRA 91.2%, prob_best 68%",       │
│      confidence: 0.75                                   │
│    },                                                   │
│    side_b: {                                            │
│      claim: "Semaglutide最好",                          │
│      papers: ["P03","P04","P11"],                       │
│      key_evidence: "...",                               │
│      confidence: 0.50                                   │
│    },                                                   │
│    possible_reasons: [                                  │
│      "纳入的原始试验不同",                               │
│      "评价指标不同(SUCRA vs 直接OR)",                    │
│      "人群不同(T2D vs 非糖尿病肥胖)"                    │
│    ]                                                    │
│  }                                                      │
│                                                         │
│  ✅ 最终验证 M3：                                        │
│    争议报告是否有意义？                                   │
│    对比矩阵是否能辅助人类做综述决策？                      │
│    置信度排序是否符合医学常识？                            │
│                                                         │
└─────────────────────────────────────────────────────────┘
```