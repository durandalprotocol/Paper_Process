# 论文分析流水线架构 PRD

---

## 输入

```
15篇论文 × 2样东西：
  full.md     → 全部文字内容
  images/     → 全部图表图片
```

---

## 模型配置

```
L1 (轻量模型): GPT-4o-mini / Claude Haiku 级别
  用途: Phase 0 文本清洗 + 图表理解
  特点: 便宜、快、支持多模态

L2 (旗舰模型): GPT-5.4 / Claude Opus 级别
  用途: Phase 1 及之后所有环节
  特点: 强理解、长上下文、高准确率
```

---

## 总架构

```
15 × (full.md + images/)
          │
          ├───────────────────────┐
          ▼                      ▼
┌───────────────────┐  ┌───────────────────┐
│  Phase 0a (L1)    │  │  Phase 0b (L1)    │
│  按段落并发清洗     │  │  图表理解(多模态)  │
│  → text.json      │  │  → visuals.json   │
│  (~5s/篇)         │  │  (~15s/篇)        │
└────────┬──────────┘  └────────┬──────────┘
         │                      │
         └───────────┬──────────┘
                     ▼
          ┌──────────────────┐
          │  组装程序 (纯代码) │
          │  json → md+标签   │
          │  (<1s/篇)         │
          └────────┬─────────┘
                   ▼
          ┌──────────────────────┐
          │  Phase 1 (L2模型)     │
          │  全文直喂 md+标签      │
          │  一次调用提取全部       │
          │  (~30-60s/篇, 并发)   │
          └────────┬─────────────┘
                   ▼
          ┌──────────────────────┐     ┌──────────┐
          │  Phase 2 (L2模型)     │◄────│ 反馈补提取│
          │  验证 + 跨论文         │────►│          │
          │  图构建 + 置信度传播    │     └──────────┘
          └────────┬─────────────┘
                   ▼
          ┌──────────────────────┐
          │  Phase 3 (L2模型)     │
          │  聚合输出              │
          └──────────────────────┘
```

---

## Phase 0a：按段落并发清洗 (L1模型)

```
┌─────────────────────────────────────────────────────────┐
│  输入：full.md 原文                                      │
│  输出：text.json                                         │
│  模型：L1                                                │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Step 1: 代码预切分（纯规则，零LLM）                     │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  按 Markdown 标题(#/##/###) 切分为段落组：               │
│                                                         │
│  full.md                                                │
│    │                                                    │
│    ├─ 段落组1: # Title ... 到下一个 # 之前               │
│    ├─ 段落组2: ## Abstract ... 到下一个 ## 之前           │
│    ├─ 段落组3: ## Methods ... 到下一个 ## 之前            │
│    ├─ 段落组4: ## Results ... 到下一个 ## 之前            │
│    ├─ 段落组5: ### 3.1 Medication ... 到下一个 ### 之前   │
│    └─ ...                                               │
│                                                         │
│  切分规则：                                              │
│    1. 遇到 #/##/### 标题行 → 开始新段落组                │
│    2. 每个段落组 = 标题行 + 该标题下所有正文               │
│    3. 如果某段落组超过 3000 字符 → 按空行再拆              │
│    4. 如果某段落组少于 200 字符 → 和下一组合并             │
│    5. 记录每个段落组的 char_start / char_end              │
│       （在原始 full.md 中的位置）                         │
│                                                         │
│  输出：paragraphs[] 数组                                 │
│  每个元素：                                              │
│  {                                                      │
│    "para_id": "P01",                                    │
│    "heading": "## Abstract" | null,                     │
│    "raw_text": 原始文本,                                 │
│    "char_start": 在full.md中的起始位置,                   │
│    "char_end": 在full.md中的结束位置                      │
│  }                                                      │
│                                                         │
│  典型一篇论文 → 15~40 个段落组                           │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Step 2: L1并发清洗（每个段落组一次调用）                 │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  所有段落组同时并发调用 L1：                              │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │                                                 │    │
│  │  SYSTEM:                                        │    │
│  │  你是学术论文文本清洗专家。                       │    │
│  │  你会收到论文中的一个段落。                       │    │
│  │  只做清洗，不做分析、总结或提取。                 │    │
│  │  完整保留所有内容，不截断不省略。                 │    │
│  │                                                 │    │
│  │  清洗规则：                                      │    │
│  │  1. OCR纠错：eDect→effect, diDerence→difference  │    │
│  │     |2=→I²=, 95% C |→95% CI, 等所有你能识别的   │    │
│  │  2. LaTeX清理：$78.54\%$→78.54%, 等              │    │
│  │  3. 统计符号修复：数值粘连拆分、单位修复、P值补零 │    │
│  │  4. 断词修复：GLP- 1→GLP-1, 跨行断词合并         │    │
│  │  5. 去除页眉页脚、页码、水印                      │    │
│  │  6. 保留原文全部内容，一字不删（除上述垃圾外）    │    │
│  │                                                 │    │
│  │  USER:                                          │    │
│  │  段落标题：{heading or "无标题"}                  │    │
│  │  段落原文：                                      │    │
│  │  ---                                            │    │
│  │  {raw_text}                                     │    │
│  │  ---                                            │    │
│  │                                                 │    │
│  │  输出 JSON：                                     │    │
│  │  {                                              │    │
│  │    "section_type": "ABSTRACT" | "INTRODUCTION"   │    │
│  │                  | "METHODS" | "RESULTS"         │    │
│  │                  | "DISCUSSION" | "CONCLUSION"   │    │
│  │                  | "REFERENCES" | "METADATA"     │    │
│  │                  | "OTHER",                     │    │
│  │    "heading_cleaned": 清洗后的标题,              │    │
│  │    "cleaned_text": 清洗后的完整段落文本,          │    │
│  │    "has_table": true/false,                     │    │
│  │    "tables": [                                  │    │
│  │      若段落中包含<table>标签则解析：              │    │
│  │      {                                          │    │
│  │        "caption": 表格标题,                     │    │
│  │        "headers": [列名],                       │    │
│  │        "rows": [[单元格值, ...], ...]           │    │
│  │      }                                          │    │
│  │    ]                                            │    │
│  │  }                                              │    │
│  │                                                 │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  并发策略：                                              │
│    单篇论文内：所有段落组同时调用（~20-30个并发）         │
│    跨论文：15篇同时处理                                   │
│    L1模型便宜，不限并发                                   │
│    单次调用 ~2-3s，整篇论文 ~3-5s（并发后取决于最慢那个） │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Step 3: 代码合并组装（纯规则，零LLM）                   │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  收集所有段落组的 L1 返回结果                             │
│  按原始 para_id 顺序排列                                 │
│  合并为 text.json：                                      │
│                                                         │
│  {                                                      │
│    "paper_id": "paper_01",                              │
│    "paper_meta": {                                      │
│      从第一个段落组(通常是标题段)提取：                   │
│      "title": 论文标题,                                 │
│      "paper_type": 从ABSTRACT段落组的返回值推断           │
│    },                                                   │
│    "sections": [                                        │
│      {                                                  │
│        "id": "S01",                                     │
│        "heading": 清洗后标题,                            │
│        "type": "ABSTRACT",                              │
│        "cleaned_text": 清洗后完整文本,                   │
│        "char_start": 原始full.md中的位置,                │
│        "char_end": ...,                                 │
│        "source_para_ids": ["P01"]                       │
│           或合并多段: ["P05","P06","P07"]                │
│      },                                                 │
│      ...                                                │
│    ],                                                   │
│    "tables": [                                          │
│      从各段落组的tables字段收集汇总,                      │
│      {                                                  │
│        "id": "T1",                                      │
│        "caption": ...,                                  │
│        "section_id": "S03",                             │
│        "headers": [...],                                │
│        "rows": [...]                                    │
│      }                                                  │
│    ]                                                    │
│  }                                                      │
│                                                         │
│  合并规则：                                              │
│    1. 相邻段落组的 section_type 相同                      │
│       → 合并为同一个 section                              │
│       例：P05(RESULTS) + P06(RESULTS) + P07(RESULTS)    │
│       → 一个 section S03(RESULTS)                        │
│    2. section_type 不同 → 新 section                     │
│    3. paper_meta 从标题段 + ABSTRACT段拼合                │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 0b：图表理解 (L1模型 多模态)

```
┌─────────────────────────────────────────────────────────┐
│  输入：images/ 目录下所有图片 + full.md 中的图注          │
│  输出：visuals.json                                      │
│  模型：L1（多模态）                                      │
│  调用：每张图 1 次（通常 3-8 张/篇）                     │
│  并发：同一篇论文所有图片同时调用                         │
│  与 Phase 0a 并行执行                                    │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  图注提取（代码预处理）                                   │
│  ─────────────────────                                  │
│                                                         │
│  扫描 full.md 中的 ![](images/xxx.jpg)                   │
│  图片引用后的最近文本行作为 caption                        │
│  记录所属位置（在哪个标题下）                             │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  L1 多模态调用 Prompt                                    │
│  ─────────────────────                                  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │                                                 │    │
│  │  SYSTEM:                                        │    │
│  │  你是医学论文图表分析专家。                       │    │
│  │  请分析这张图片，结合图注提取结构化信息。         │    │
│  │                                                 │    │
│  │  USER:                                          │    │
│  │  [图片附件]                                      │    │
│  │                                                 │    │
│  │  图注: {caption_text}                            │    │
│  │  所属章节: {section_heading}                     │    │
│  │                                                 │    │
│  │  输出 JSON：                                     │    │
│  │  {                                              │    │
│  │    "figure_type": "forest_plot"                  │    │
│  │                 | "funnel_plot"                  │    │
│  │                 | "network_plot"                 │    │
│  │                 | "flow_diagram"                 │    │
│  │                 | "bar_chart"                    │    │
│  │                 | "line_chart"                   │    │
│  │                 | "kaplan_meier"                 │    │
│  │                 | "sucra_rankogram"              │    │
│  │                 | "table_image"                  │    │
│  │                 | "other",                      │    │
│  │                                                 │    │
│  │    "description": 用自然语言完整描述图中展示的    │    │
│  │                   所有信息和关键发现,             │    │
│  │                                                 │    │
│  │    "extracted_data": {                           │    │
│  │                                                 │    │
│  │      若 forest_plot：                            │    │
│  │      "outcome": 结局指标,                        │    │
│  │      "overall_effect": {                        │    │
│  │        "measure": "OR"|"RR"|"MD"|"SMD",         │    │
│  │        "value": 数值,                           │    │
│  │        "ci_lower": 下限,                        │    │
│  │        "ci_upper": 上限,                        │    │
│  │        "p_value": P值或null                     │    │
│  │      },                                         │    │
│  │      "heterogeneity": {                         │    │
│  │        "i_squared": I²值,                       │    │
│  │        "p_value": P值或null                     │    │
│  │      },                                         │    │
│  │      "studies": [                               │    │
│  │        {"name":..,"effect":..,"ci_lower":..,    │    │
│  │         "ci_upper":..,"weight":..}              │    │
│  │      ],                                         │    │
│  │      "favors_left": 左侧组别名,                 │    │
│  │      "favors_right": 右侧组别名                 │    │
│  │                                                 │    │
│  │      若 flow_diagram：                           │    │
│  │      "initial_records": 数,                     │    │
│  │      "after_dedup": 数,                         │    │
│  │      "screened": 数,                            │    │
│  │      "excluded_screening": 数,                  │    │
│  │      "full_text_assessed": 数,                  │    │
│  │      "excluded_full_text": 数,                  │    │
│  │      "included_studies": 数,                    │    │
│  │      "included_in_meta": 数                     │    │
│  │                                                 │    │
│  │      若 funnel_plot：                            │    │
│  │      "symmetry": "symmetric"                    │    │
│  │                | "asymmetric_left"              │    │
│  │                | "asymmetric_right",            │    │
│  │      "suggests_pub_bias": true|false            │    │
│  │                                                 │    │
│  │      若 sucra_rankogram：                        │    │
│  │      "rankings": [                              │    │
│  │        {"treatment":.., "sucra":.., "rank":..}  │    │
│  │      ]                                          │    │
│  │                                                 │    │
│  │      若无法结构化提取：                           │    │
│  │      "raw_observations": 自由文本                │    │
│  │    }                                            │    │
│  │  }                                              │    │
│  │                                                 │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  输出: visuals.json                                      │
│  ────────────────────                                   │
│                                                         │
│  [                                                      │
│    {                                                    │
│      "id": "F1",                                        │
│      "file": "images/xxx.jpg",                          │
│      "caption": "Figure 2. Forest plot...",             │
│      "section_heading": "Results",                      │
│      "figure_type": "forest_plot",                      │
│      "description": "Forest plot showing...",           │
│      "extracted_data": { ... }                          │
│    },                                                   │
│    ...                                                  │
│  ]                                                      │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## 组装程序：json → md+标签 (纯代码)

```
┌─────────────────────────────────────────────────────────┐
│  输入：text.json + visuals.json                          │
│  输出：prepared.md（md+标签格式，喂给 L2）               │
│  工具：纯代码，零模型调用                                 │
│  耗时：< 1s                                             │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  组装逻辑                                                │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  1. 遍历 text.json 的 sections                           │
│  2. 跳过 type 为 REFERENCES / METADATA / METHODS 的章节  │
│  3. 其余章节按顺序拼接，用标签包裹                        │
│  4. 表格数据和图表数据插入到所属章节末尾                   │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  输出格式示例                                            │
│  ────────────                                           │
│                                                         │
│  <paper>                                                │
│  <meta>                                                 │
│  title: Mobile phone text messaging for medication...   │
│  year: 2024                                             │
│  journal: Cochrane Database of Systematic Reviews       │
│  type: systematic_review                                │
│  </meta>                                                │
│                                                         │
│  <section type="ABSTRACT">                              │
│  ## Abstract                                            │
│                                                         │
│  Background: Cardiovascular disease is the leading      │
│  cause of death globally...                             │
│                                                         │
│  Main results: We included 18 RCTs involving a total    │
│  of 8136 participants with CVDs...                      │
│  </section>                                             │
│                                                         │
│  <section type="RESULTS">                               │
│  ## Results                                             │
│                                                         │
│  We included 18 RCTs involving a total of 8136          │
│  participants. Text messaging may have little to no     │
│  effect on fatal cardiovascular events compared to      │
│  usual care (OR 0.83, 95% CI 0.47 to 1.45; 4 studies,  │
│  1654 participants; low-certainty evidence).            │
│                                                         │
│  ...完整的 RESULTS 章节文本...                           │
│                                                         │
│  <table id="T1">                                        │
│  caption: Summary of findings for the main comparison   │
│  | Outcome | OR | 95% CI | Participants | Certainty |   │
│  |---------|-----|---------|-------------|-----------|   │
│  | Fatal CVD | 0.83 | 0.47-1.45 | 1654 | Low |         │
│  | LDL | MD -1.79 | -4.71-1.12 | 4983 | Very low |     │
│  </table>                                               │
│                                                         │
│  <figure id="F1">                                       │
│  file: images/xxx.jpg                                   │
│  type: forest_plot                                      │
│  caption: Figure 2. Forest plot of fatal CVD events     │
│  description: Forest plot showing 4 studies comparing   │
│  text messaging vs usual care. Overall OR 0.83 (95% CI  │
│  0.47-1.45), I²=0%. No significant effect.              │
│  data:                                                  │
│    outcome: Fatal cardiovascular events                 │
│    overall: OR=0.83, 95% CI 0.47-1.45                  │
│    heterogeneity: I²=0%                                 │
│    studies:                                             │
│      - Bermon 2021: OR=1.00 (0.14-7.21)                │
│      - Chen 2019: OR=0.60 (0.21-1.73)                  │
│      - Khonsari 2015: OR=3.07 (0.12-76.95)             │
│      - Passaglia 2021: OR=1.00 (0.06-16.44)            │
│  </figure>                                              │
│                                                         │
│  </section>                                             │
│                                                         │
│  <section type="DISCUSSION">                            │
│  ## Discussion                                          │
│  ...完整的 DISCUSSION 章节文本...                        │
│  </section>                                             │
│                                                         │
│  <section type="CONCLUSION">                            │
│  ## Authors' conclusions                                │
│  ...完整的 CONCLUSION 章节文本...                        │
│  </section>                                             │
│                                                         │
│  </paper>                                               │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  为什么用 md+标签 而不是 JSON？                          │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  1. 省 token：JSON 的 key/引号/转义 占 ~30% 开销        │
│     md+标签 几乎零开销，正文就是正文                      │
│  2. 模型更擅长读 md：自然语言格式，理解更准               │
│  3. 表格用 md 表格语法：比 JSON 数组省 ~50% token        │
│  4. 标签只用于标记边界：<section>/<table>/<figure>        │
│     不引入嵌套 JSON 结构                                 │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 1：全文直喂提取 (L2模型)

```
┌─────────────────────────────────────────────────────────┐
│  输入：prepared.md（md+标签格式的清洗后全文）             │
│  输出：extraction.json                                   │
│  模型：L2（旗舰模型）                                    │
│  调用：每篇论文 1 次                                      │
│  并发：15篇同时                                          │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Prompt                                                 │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │                                                 │    │
│  │  SYSTEM:                                        │    │
│  │  你是医学论文分析专家。                           │    │
│  │  你会收到一篇完整的医学论文（已清洗，带结构标签）。│    │
│  │  请从全文中提取论点、论据和实体。                 │    │
│  │                                                 │    │
│  │  USER:                                          │    │
│  │  以下是论文全文：                                │    │
│  │  ---                                            │    │
│  │  {prepared_md_content}                          │    │
│  │  ---                                            │    │
│  │                                                 │    │
│  │  请完成以下三个任务，输出 JSON：                  │    │
│  │                                                 │    │
│  │  ═══════════════════════════════                 │    │
│  │  任务 1：提取论点 (claims)                       │    │
│  │  ═══════════════════════════════                 │    │
│  │                                                 │    │
│  │  论点 = 作者基于证据做出的可证伪断言              │    │
│  │                                                 │    │
│  │  ✅ 提取这些：                                   │    │
│  │    - 疗效发现（某干预有效/无效）                  │    │
│  │    - 比较结论（A优于B / A与B无差异）              │    │
│  │    - 含统计量的结论（OR/RR/MD/HR + CI + P值）    │    │
│  │    - 安全性观察                                  │    │
│  │    - 排名结论（SUCRA等）                         │    │
│  │    - 局限性发现（证据质量低、异质性高等）         │    │
│  │    - 亚组分析结论                                │    │
│  │                                                 │    │
│  │  ❌ 不提取这些：                                 │    │
│  │    - 方法描述（"我们搜索了PubMed"）              │    │
│  │    - 定义（"CVD定义为..."）                      │    │
│  │    - 背景知识（"CVD是全球第一死因"）              │    │
│  │    - 伦理声明、致谢、作者信息                    │    │
│  │                                                 │    │
│  │  ⚠️ 去重规则：                                  │    │
│  │    同一发现在 ABSTRACT、RESULTS、DISCUSSION       │    │
│  │    中重复出现时，只提取一次。                     │    │
│  │    优先取 RESULTS 版本 > ABSTRACT > DISCUSSION    │    │
│  │                                                 │    │
│  │  每条论点：                                      │    │
│  │  {                                              │    │
│  │    "id": "C01",                                 │    │
│  │    "claim": 规范化论点陈述,                      │    │
│  │    "type": "efficacy" | "comparison" | "safety"  │    │
│  │          | "ranking" | "limitation"              │    │
│  │          | "mechanism" | "subgroup",             │    │
│  │    "direction": "positive" | "negative"          │    │
│  │               | "neutral",                      │    │
│  │    "strength": "strong" | "moderate" | "weak",   │    │
│  │    "section": 来源章节类型,                      │    │
│  │    "quote": 支撑该论点的原文关键句                │    │
│  │            （逐字引用，可多句）,                  │    │
│  │    "drugs": [涉及的药物/干预名],                 │    │
│  │    "population": 研究人群描述,                    │    │
│  │    "stats": {                                   │    │
│  │      "measure": "OR"|"RR"|"MD"|"HR"|null,       │    │
│  │      "value": 数值或null,                       │    │
│  │      "ci_lower": 下限或null,                    │    │
│  │      "ci_upper": 上限或null,                    │    │
│  │      "p_value": P值或null,                      │    │
│  │      "i_squared": I²值或null,                   │    │
│  │      "n_studies": 纳入研究数或null,              │    │
│  │      "n_participants": 参与者数或null,           │    │
│  │      "sig_flag": "significant"                  │    │
│  │               | "not_significant"               │    │
│  │               | "no_stats"                      │    │
│  │    }                                            │    │
│  │  }                                              │    │
│  │                                                 │    │
│  │  sig_flag 判断标准：                              │    │
│  │    P < 0.05 → significant                       │    │
│  │    P >= 0.05 → not_significant                  │    │
│  │    CI for OR/RR 包含1 → not_significant          │    │
│  │    CI for MD 包含0 → not_significant             │    │
│  │    无统计量 → no_stats                           │    │
│  │                                                 │    │
│  │  strength 与 sig_flag 一致性：                    │    │
│  │    如果 sig_flag = not_significant，              │    │
│  │    则 strength 最高为 "weak"                     │    │
│  │                                                 │    │
│  │  ═══════════════════════════════                 │    │
│  │  任务 2：提取论据 (evidences)                    │    │
│  │  ═══════════════════════════════                 │    │
│  │                                                 │    │
│  │  为每条论点找出支撑或反对的证据。                 │    │
│  │  证据来源：正文段落、表格数据、图表数据。         │    │
│  │                                                 │    │
│  │  每条论据：                                      │    │
│  │  {                                              │    │
│  │    "id": "E01",                                 │    │
│  │    "claim_id": 对应的论点id,                     │    │
│  │    "evidence": 论据内容描述,                     │    │
│  │    "quote": 原文逐字引用,                        │    │
│  │    "source_type": "text" | "table" | "figure",  │    │
│  │    "source_id": 来源的table id或figure id或null, │    │
│  │    "section": 来源章节类型,                      │    │
│  │    "stance": "support" | "contradict"            │    │
│  │            | "partial",                         │    │
│  │    "strength": 1-5                              │    │
│  │  }                                              │    │
│  │                                                 │    │
│  │  strength 与统计显著性挂钩：                      │    │
│  │    有统计量且P<0.05 → strength >= 4              │    │
│  │    有统计量但P>=0.05 → strength <= 2             │    │
│  │    表格/图中的数据 → strength >= 3               │    │
│  │    纯文字论述无数据 → strength <= 2              │    │
│  │                                                 │    │
│  │  ═══════════════════════════════                 │    │
│  │  任务 3：提取实体 (entities)                     │    │
│  │  ═══════════════════════════════                 │    │
│  │                                                 │    │
│  │  {                                              │    │
│  │    "drugs": [                                   │    │
│  │      {                                          │    │
│  │        "name": 标准药名,                        │    │
│  │        "aliases": [论文中出现的其他叫法],         │    │
│  │        "class": 药物类别（如"GLP-1 RA"）        │    │
│  │      }                                          │    │
│  │    ],                                           │    │
│  │    "outcomes": [                                 │    │
│  │      {                                          │    │
│  │        "name": 结局指标标准名,                   │    │
│  │        "aliases": [其他叫法],                    │    │
│  │        "type": "primary" | "secondary"          │    │
│  │      }                                          │    │
│  │    ],                                           │    │
│  │    "populations": [                              │    │
│  │      {                                          │    │
│  │        "description": 人群描述,                  │    │
│  │        "conditions": [疾病名],                   │    │
│  │        "n_total": 总参与人数,                    │    │
│  │        "age_range": 年龄范围,                    │    │
│  │        "inclusion_criteria": 简述纳入标准        │    │
│  │      }                                          │    │
│  │    ],                                           │    │
│  │    "study_design": {                             │    │
│  │      "type": 研究类型,                           │    │
│  │      "n_included_studies": 纳入研究数,           │    │
│  │      "search_date": 检索截止日期,                │    │
│  │      "databases": [检索的数据库]                 │    │
│  │    }                                            │    │
│  │  }                                              │    │
│  │                                                 │    │
│  │  ═══════════════════════════════                 │    │
│  │  输出格式                                        │    │
│  │  ═══════════════════════════════                 │    │
│  │                                                 │    │
│  │  {                                              │    │
│  │    "claims": [...],                             │    │
│  │    "evidences": [...],                          │    │
│  │    "entities": { ... }                          │    │
│  │  }                                              │    │
│  │                                                 │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Phase 1 输出示例                                        │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  {                                                      │
│    "claims": [                                          │
│      {                                                  │
│        "id": "C01",                                     │
│        "claim": "Text messaging may have little to      │
│          no effect on fatal cardiovascular events        │
│          compared to usual care",                       │
│        "type": "efficacy",                              │
│        "direction": "neutral",                          │
│        "strength": "weak",                              │
│        "section": "RESULTS",                            │
│        "quote": "Text messaging may have little to      │
│          no effect on fatal cardiovascular events        │
│          compared to usual care (odds ratio 0.83,       │
│          95% confidence interval (CI) 0.47 to 1.45;    │
│          4 studies, 1654 participants; low-certainty    │
│          evidence).",                                   │
│        "drugs": ["text messaging"],                     │
│        "population": "people with CVDs",                │
│        "stats": {                                       │
│          "measure": "OR",                               │
│          "value": 0.83,                                 │
│          "ci_lower": 0.47,                              │
│          "ci_upper": 1.45,                              │
│          "p_value": null,                               │
│          "i_squared": 0,                                │
│          "n_studies": 4,                                │
│          "n_participants": 1654,                        │
│          "sig_flag": "not_significant"                  │
│        }                                                │
│      },                                                 │
│      {                                                  │
│        "id": "C02",                                     │
│        "claim": "Text messaging may have little to      │
│          no effect on LDL cholesterol compared to       │
│          usual care",                                   │
│        "type": "efficacy",                              │
│        "direction": "neutral",                          │
│        "strength": "weak",                              │
│        "section": "RESULTS",                            │
│        "quote": "Text messaging may have little to      │
│          no effect on low-density lipoprotein           │
│          cholesterol compared to usual care (mean       │
│          difference −1.79 mg/dL, 95% CI −4.71 to       │
│          1.12; 8 studies, 4983 participants; very       │
│          low-certainty evidence).",                     │
│        "drugs": ["text messaging"],                     │
│        "population": "people with CVDs",                │
│        "stats": {                                       │
│          "measure": "MD",                               │
│          "value": -1.79,                                │
│          "ci_lower": -4.71,                             │
│          "ci_upper": 1.12,                              │
│          "p_value": null,                               │
│          "i_squared": 61,                               │
│          "n_studies": 8,                                │
│          "n_participants": 4983,                        │
│          "sig_flag": "not_significant"                  │
│        }                                                │
│      },                                                 │
│      ...                                                │
│    ],                                                   │
│                                                         │
│    "evidences": [                                       │
│      {                                                  │
│        "id": "E01",                                     │
│        "claim_id": "C01",                               │
│        "evidence": "Meta-analysis of 4 studies with     │
│          1654 participants showed OR 0.83 (95% CI       │
│          0.47-1.45, I²=0%) for fatal cardiovascular     │
│          events, with CI crossing the null",            │
│        "quote": "Meta-analysis using a random-effects   │
│          model found that text messaging may have       │
│          little to no effect on fatal cardiovascular    │
│          events compared to usual care (OR 0.83,        │
│          95% CI 0.47 to 1.45; I²=0%; 4 studies,        │
│          1654 participants; low-certainty evidence;     │
│          Analysis 1.1).",                               │
│        "source_type": "text",                           │
│        "source_id": null,                               │
│        "section": "RESULTS",                            │
│        "stance": "support",                             │
│        "strength": 3                                    │
│      },                                                 │
│      {                                                  │
│        "id": "E02",                                     │
│        "claim_id": "C01",                               │
│        "evidence": "Forest plot shows 4 studies         │
│          with overall OR 0.83, I²=0%, all CIs           │
│          crossing the null line",                       │
│        "quote": null,                                   │
│        "source_type": "figure",                         │
│        "source_id": "F1",                               │
│        "section": "RESULTS",                            │
│        "stance": "support",                             │
│        "strength": 4                                    │
│      },                                                 │
│      ...                                                │
│    ],                                                   │
│                                                         │
│    "entities": {                                        │
│      "drugs": [                                         │
│        {                                                │
│          "name": "mobile phone text messaging",         │
│          "aliases": ["SMS", "text messaging",           │
│            "text message reminders"],                   │
│          "class": "mHealth intervention"                │
│        }                                                │
│      ],                                                 │
│      "outcomes": [                                      │
│        {                                                │
│          "name": "medication adherence",                │
│          "aliases": ["medication compliance"],          │
│          "type": "primary"                              │
│        },                                               │
│        {                                                │
│          "name": "fatal cardiovascular events",         │
│          "aliases": ["CVD mortality",                   │
│            "cardiovascular death"],                     │
│          "type": "primary"                              │
│        },                                               │
│        {                                                │
│          "name": "LDL cholesterol",                     │
│          "aliases": ["low-density lipoprotein"],        │
│          "type": "secondary"                            │
│        }                                                │
│      ],                                                 │
│      "populations": [                                   │
│        {                                                │
│          "description": "Adults with established        │
│            cardiovascular diseases",                    │
│          "conditions": ["acute coronary syndrome",      │
│            "coronary heart disease", "stroke",          │
│            "myocardial infarction", "angina",           │
│            "heart failure"],                            │
│          "n_total": 8136,                               │
│          "age_range": "53-64 years (mean)",             │
│          "inclusion_criteria": "Adults with CVDs        │
│            owning mobile phones"                        │
│        }                                                │
│      ],                                                 │
│      "study_design": {                                  │
│        "type": "systematic_review",                     │
│        "n_included_studies": 18,                        │
│        "search_date": "August 2023",                    │
│        "databases": ["CENTRAL", "MEDLINE",              │
│          "Embase", "CINAHL"]                            │
│      }                                                  │
│    }                                                    │
│  }                                                      │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  验证点 M1                                               │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  人工检查 3 篇论文：                                     │
│  □ 论点是否真的是论点（不是方法描述/定义）？               │
│  □ 同一发现是否只提取了一次（无重复）？                   │
│  □ sig_flag 与实际统计量一致？                            │
│  □ CI包含null时strength不超过weak？                       │
│  □ 论据是否真的支撑对应论点？                             │
│  □ 表格/图表数据是否被用作论据？                          │
│  □ 实体药物名/结局名是否完整？                            │
│  通过 → 进入 Phase 2                                     │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 2：验证 + 跨论文 + 图构建 + 置信度传播 (L2模型)

```
┌─────────────────────────────────────────────────────────┐
│  输入：15篇论文的 extraction.json                        │
│  输出：graph.json（含置信度的完整关系图）                 │
│  模型：L2                                                │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Step 2.1  嵌入编码 + 跨论文匹配                         │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  所有15篇论文的所有 claim.claim → embedding               │
│                                                         │
│  跨论文两两计算 cos_sim：                                 │
│    sim > 0.90 → EQUIVALENT（说的是同一件事）              │
│    0.70 < sim < 0.90 → SIMILAR（相关，需LLM判断）        │
│    sim < 0.70 → 无关，不建边                             │
│                                                         │
│  同论文内：                                              │
│    sim > 0.85 → 标记可能重复（Phase 1 应已去重，          │
│                 此处兜底检查）                            │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.2  跨论文立场判定 (L2)                           │
│  ──────────────────────────                             │
│                                                         │
│  对每条 SIMILAR 边的 claim 对调用 L2：                    │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │  Paper A claims: {claim_a}                      │    │
│  │  Paper B claims: {claim_b}                      │    │
│  │                                                 │    │
│  │  关系类型：                                      │    │
│  │  AGREE - 结论一致                                │    │
│  │  CONTRADICT - 结论相反                           │    │
│  │  REFINE - 一方细化/限定另一方                    │    │
│  │  INDEPENDENT - 话题相关但无立场关系              │    │
│  │                                                 │    │
│  │  输出：                                          │    │
│  │  { "relation": ...,                             │    │
│  │    "explanation": ...,                          │    │
│  │    "confidence": 0-1 }                          │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  EQUIVALENT 边 → 默认 AGREE，不需要 LLM                  │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.3  建图                                         │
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
│        figure      = 0.90                               │
│        text        = 0.60                               │
│                                                         │
│      section_w:                                         │
│        RESULTS    = 1.0                                 │
│        CONCLUSION = 0.95                                │
│        ABSTRACT   = 0.85                                │
│        DISCUSSION = 0.65                                │
│        INTRO      = 0.40                                │
│        OTHER      = 0.50                                │
│                                                         │
│      sig_modifier:                                      │
│        P < 0.001  → 1.0                                 │
│        P < 0.01   → 0.95                                │
│        P < 0.05   → 0.85                                │
│        P >= 0.05  → 0.30                                │
│        无P值      → 0.70                                │
│                                                         │
│    Claim ──AGREE/CONTRADICT/REFINE──→ Claim (跨论文)    │
│    Claim ──ABOUT_DRUG──→ Drug                           │
│                                                         │
│  仅摘要论文标记：                                        │
│    Paper.is_abstract_only = true                        │
│    其 CONTAINS 边权重 × 0.6                              │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.4  置信度传播                                    │
│  ────────────────────                                   │
│                                                         │
│  初始化：                                                │
│    每个 Claim：                                          │
│      local = Σ(support边.w) - Σ(contradict边.w)         │
│              ─────────────────────────────────           │
│                  Σ(所有evidence边.w)                     │
│                                                         │
│      无 evidence 的 Claim: local = 0.5                   │
│      confidence_0 = sigmoid(local)                      │
│                                                         │
│  迭代（最多30轮）：                                      │
│                                                         │
│    for each Claim_i:                                    │
│                                                         │
│      S_internal = local_score(i)                        │
│                                                         │
│      S_cross = 0                                        │
│        for Claim_j in AGREE neighbors:                  │
│          S_cross += confidence(j) × edge.sim            │
│                     × paper_weight(j)                   │
│        for Claim_j in CONTRADICT neighbors:             │
│          S_cross -= confidence(j) × edge.sim            │
│                     × paper_weight(j)                   │
│        for Claim_j in REFINE neighbors:                 │
│          S_cross += 0.5 × confidence(j) × edge.sim     │
│                                                         │
│      raw = 0.4 × S_internal + 0.6 × S_cross            │
│      confidence_new(i) = sigmoid(raw)                   │
│                                                         │
│    阻尼：confidence = 0.7 × new + 0.3 × old            │
│    收敛：max|new - old| < 0.001 → 停止                  │
│                                                         │
│  paper_weight:                                          │
│    全文论文 = 1.0                                       │
│    摘要论文 = 0.6                                       │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 2.5  反馈触发                                      │
│  ──────────────                                         │
│                                                         │
│  检查图结构异常，触发 L2 补充调用：                       │
│                                                         │
│  触发1：孤立高置信 Claim                                 │
│    某 Claim 置信度>0.7 但无跨论文 AGREE 边               │
│    → 对其他论文重新检查是否遗漏等价论点                   │
│                                                         │
│  触发2：零证据 Claim（全文论文）                          │
│    全文论文的某 Claim 无任何 Evidence                     │
│    → 重新阅读该论文补提取                                │
│                                                         │
│  触发3：矛盾簇                                          │
│    某 Claim 簇中 CONTRADICT 边 > AGREE 边                │
│    → L2 深入分析矛盾原因                                │
│    → 可能细化为条件关系                                  │
│      （不同人群/不同剂量/不同随访时间）                   │
│                                                         │
│  反馈上限：最多 2 轮                                     │
│  收敛条件：新增实体 < 5% 总量                            │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  验证点 M2                                               │
│  ──────────                                             │
│  □ 置信度最高的论点是否符合医学常识？                     │
│  □ P>=0.05 的论点置信度是否偏低？                        │
│  □ 跨论文矛盾是否被正确检测？                            │
│  □ 孤立论点是否触发了反馈补提取？                        │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Phase 3：聚合输出 (L2模型)

```
┌─────────────────────────────────────────────────────────┐
│  输入：graph.json（含置信度的完整关系图）                 │
│  输出：最终分析结果                                       │
│                                                         │
│  ══════════════════════════════════════════════════      │
│  Step 3.1  Claim 聚类                                   │
│  ══════════════════════════════════════════════════      │
│                                                         │
│  按 EQUIVALENT + AGREE 边做连通分量                      │
│  每个连通分量 = 一个"论点簇"                              │
│                                                         │
│  每个簇选代表性论点（取置信度最高的 claim 文本）          │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 3.2  每个簇的详细输出                              │
│  ────────────────────────                               │
│                                                         │
│  {                                                      │
│    "cluster_id": 1,                                     │
│    "representative": 代表性论点文本,                     │
│    "global_confidence": 全局置信度,                      │
│    "type": "efficacy" | ...,                            │
│    "direction": "positive" | ...,                       │
│                                                         │
│    "by_paper": [                                        │
│      {                                                  │
│        "paper_id": "paper_01",                          │
│        "is_full_text": true,                            │
│        "claim_text": 该论文中的论点文本,                 │
│        "quote": 原文引用,                               │
│        "local_confidence": 局部置信度,                   │
│        "evidences": [                                   │
│          {                                              │
│            "evidence": 论据描述,                        │
│            "source_type": "text"|"table"|"figure",     │
│            "strength": 1-5,                             │
│            "quote": 原文引用                            │
│          }                                              │
│        ]                                                │
│      }                                                  │
│    ],                                                   │
│                                                         │
│    "cross_paper_stats": {                               │
│      "papers_agree": 数量,                              │
│      "papers_contradict": 数量,                         │
│      "papers_refine": 数量,                             │
│      "papers_not_mentioned": 数量,                      │
│      "agreement_ratio": 比例,                           │
│      "is_controversial": true|false                     │
│    }                                                    │
│  }                                                      │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 3.3  横向对比矩阵                                  │
│  ────────────────────                                   │
│                                                         │
│              P01   P02   P03   P04  ...  P15            │
│  簇1:        ✓.93  ✓.88  ✓.91  ✓.85      ✓.60*        │
│  主效应                                                 │
│                                                         │
│  簇2:        ✓.78  ✓.72  -.--  ✗.65      -.--          │
│  药A最好                                               │
│                                                         │
│  簇3:        ✗.45  -.--  ✓.70  ✓.68      -.--          │
│  药B最好                                               │
│                                                         │
│  ✓=支持  ✗=矛盾  -=未涉及  *=仅摘要论文                 │
│  数字=该论文对该论点的局部置信度                          │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  Step 3.4  争议报告 (L2)                                 │
│  ──────────────────                                     │
│                                                         │
│  对每个 is_controversial=true 的簇，调用 L2：            │
│                                                         │
│  ┌─────────────────────────────────────────────────┐    │
│  │  以下论点存在跨论文争议：                        │    │
│  │                                                 │    │
│  │  支持方：                                        │    │
│  │  {papers + claims + key evidence}               │    │
│  │                                                 │    │
│  │  反对方：                                        │    │
│  │  {papers + claims + key evidence}               │    │
│  │                                                 │    │
│  │  请分析：                                        │    │
│  │  1. 矛盾的可能原因（人群差异？方法差异？         │    │
│  │     指标差异？随访时间？）                        │    │
│  │  2. 哪方的证据更强？为什么？                     │    │
│  │  3. 是否可以调和（如条件化结论）？                │    │
│  └─────────────────────────────────────────────────┘    │
│                                                         │
│  输出：                                                  │
│  {                                                      │
│    "controversy_id": 1,                                 │
│    "topic": 争议话题,                                   │
│    "side_a": {                                          │
│      "position": 立场A,                                 │
│      "papers": [...],                                   │
│      "key_evidence": ...,                               │
│      "confidence": 数值                                 │
│    },                                                   │
│    "side_b": {                                          │
│      "position": 立场B,                                 │
│      "papers": [...],                                   │
│      "key_evidence": ...,                               │
│      "confidence": 数值                                 │
│    },                                                   │
│    "analysis": {                                        │
│      "possible_reasons": [原因列表],                    │
│      "stronger_side": "A"|"B"|"inconclusive",          │
│      "reconciliation": 能否调和的分析                    │
│    }                                                    │
│  }                                                      │
│                                                         │
│  ──────────────────────────────────────────────────      │
│                                                         │
│  验证点 M3                                               │
│  ──────────                                             │
│  □ 论点簇是否合理（不应把不相关的论点归为一簇）？         │
│  □ 争议报告是否有实质分析（不是套话）？                   │
│  □ 对比矩阵是否覆盖所有论文和主要论点？                   │
│  □ 置信度排序是否符合领域常识？                           │
│                                                         │
└─────────────────────────────────────────────────────────┘
