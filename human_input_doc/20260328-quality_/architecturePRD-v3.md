# 全 LLM 文献分析架构 v2（完整版）

---

## 模型角色

```
角色    用途                        选型要求
──────────────────────────────────────────────────
OCR     图片 → 原始文字              多模态、快、便宜
L1      清洗/粗提取/分类/规范化      快、便宜、高并发    默认并发128
L2      归并/审核/判定/去重/报告     强推理、指令遵循好  默认并发64
EMB     向量编码                    高维、batch 友好
```

---

## 总架构

```
15 × (full.md + images/)
│
▼
┌──────────────────────────────────────────────────────────┐
│ Phase 0: 文档处理                                        │
│ 0A 物理预切 → 0B/0C/0D 三通道并行 → 0E 合并 → 0F 跨源校验│
│ 产出: FusedChunks[] + CrossSourceFlags[]                 │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 1A: 宽口径粗提取（含数据溯源）                      │
│ 产出: RawClaims[]                                        │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 1B: Embedding + 聚类 + LLM 仲裁 + 召回             │
│ 产出: VerifiedClusters[]（每簇附带召回材料）              │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 1C: 归并精炼                                       │
│ 产出: MergedClaims[] + Evidence[] + Entity[]             │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 1N: LLM 规范化                                     │
│ 产出: NormalizedClaims[] + EntityRegistry                │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 1D: LLM 审核                                       │
│ 产出: ReviewedClaims[] + ReviewNotes[]                   │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 1F: LLM 语义去重                                   │
│ 产出: FinalClaims[] + DeduplicationLog[]                 │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 2: 图构建 + 跨论文判定 + 置信度传播                  │
│ 产出: Graph + ConfidenceScores[]                         │
└──────────────────┬───────────────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────────────┐
│ Phase 3: 人类可读报告生成                                 │
│ 产出: final_report.txt                                   │
└──────────────────────────────────────────────────────────┘
```

---

## 基础设施层

```
┌──────────────────────────────────────────────────────────┐
│ Infrastructure（贯穿所有 Phase）                          │
│                                                          │
│ 1. Checkpoint + Resume                                   │
│ ──────────────────────                                   │
│                                                          │
│ run_manifest.json:                                       │
│   {                                                      │
│     run_id, created_at, config_snapshot,                  │
│     phase_status: {                                      │
│       "phase0":  { status: "completed", finished_at },   │
│       "phase1a": { status: "running",                    │
│                    completed_items: 142,                  │
│                    total_items: 150 },                    │
│       "phase1b": { status: "pending" },                  │
│       ...                                                │
│     },                                                   │
│     prompt_versions: {                                   │
│       "phase0/text_clean": "v3",                         │
│       "phase1a/extract_claims": "v2",                    │
│       ...                                                │
│     }                                                    │
│   }                                                      │
│                                                          │
│ 启动时:                                                  │
│   读取 manifest → 跳过 completed → 从 running 恢复       │
│   子模块级恢复: 已完成的不重跑                            │
│                                                          │
│ 每个 phase 完成时:                                       │
│   原子性更新 manifest + 写出产出文件                      │
│                                                          │
│ 2. Deterministic Cache                                   │
│ ──────────────────────                                   │
│                                                          │
│ cache_key = hash(model_role + prompt_version              │
│                  + input_content + temperature)           │
│ 调用前查缓存 → 命中跳过 API                              │
│ 调用后写缓存                                             │
│                                                          │
│ 效果: 重跑零消耗 / prompt 变更仅重跑对应 phase            │
│ 存储: data/runs/{run_id}/.cache/                         │
│                                                          │
│ 3. Concurrency Controller                                │
│ ─────────────────────────                                │
│                                                          │
│ 每个模型角色独立限速:                                     │
│   L1:  max_concurrent=128,                      │
│   L2:  max_concurrent=64,                       │
│   OCR: max_concurrent=30,                      │
│   EMB: batch_size=100,                          │
│                                                          │
│ 429/503 → 指数退避 + 动态降并发                          │
│ 连续失败 >5 → 暂停该角色 60s                             │
│                                                          │
│ 4. Prompt Registry                                       │
│ ────────────────────                                     │
│                                                          │
│ prompts/{phase}/{task}/                                   │
│   v1.md, v2.md, ...                                      │
│   current.md → symlink to active version                 │
│                                                          │
│ manifest 记录实际使用版本                                 │
│ prompt 变更 → 对应 phase 缓存失效                        │
│                                                          │
│ 5. Validation Framework                                  │
│ ────────────────────────                                 │
│                                                          │
│ 每个 phase 完成后:                                       │
│   结构验证: JSON 是否符合 schema？                        │
│   枚举验证: 受控字段是否在允许值内？                      │
│   引用完整性: claim 引用的 chunk_id 是否存在？            │
│   统计验证: 数量/比率是否在合理范围？                     │
│ 失败 → phase_status = "failed" + 详细错误日志             │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 0: 文档处理

```
┌──────────────────────────────────────────────────────────┐
│ Phase 0                                                  │
│                                                          │
│ 模块职责: full.md + images/ → 可分析的 FusedChunks       │
│          并检测跨数据源的一致性问题                        │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 0A: Splitter（纯代码）                                   │
│ ──────────────────────                                   │
│                                                          │
│ 输入: full.md, images/                                    │
│ 输出:                                                    │
│   TextBlocks[]   原始脏文本块 + 位置信息                  │
│   RawTables[]    原始 HTML + 所属 block + caption         │
│   RawImages[]    图片路径 + caption + 所属 block          │
│   BlockIndex     双向关联索引 (block ↔ table ↔ image)    │
│                                                          │
│ 逻辑:                                                    │
│   按 markdown # 切段                                     │
│   段 > 2000 字 → 段落边界切到 ~1500 字                    │
│   段 < 300 字 → 与相邻段合并                              │
│   扫描 <table> → 提取 HTML，记录所属 block                │
│   扫描 ![](images/) → 记录路径+caption，记录所属 block    │
│   建立双向关联索引                                        │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 0B: TextCleaner（L1）                                    │
│ ─────────────────────                                    │
│                                                          │
│ 模型: L1，全部 TextBlocks 并行                            │
│ 依赖: 0A                                                  │
│                                                          │
│ L1 任务:                                                  │
│   文本清洗（LaTeX→可读、OCR 拼写纠错、断词修复）          │
│   章节类型识别                                            │
│   分析价值判断                                            │
│   内容本质分类                                            │
│   标记 table_slots 和 figure_slots                        │
│                                                          │
│ 输出: CleanTexts[]                                       │
│   { block_id, cleaned_text, section_type,                │
│     analytical_value, content_nature,                    │
│     table_slots: [{ position, table_ref }],              │
│     figure_slots: [{ position, figure_ref }] }           │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 0C: ImageProcessor（OCR + L1，分类路由）                  │
│ ──────────────────────────────────────────                │
│                                                          │
│ 模型: OCR + L1                                            │
│ 并发: 图片间并行；每张内 OCR→L1 串行                      │
│ 依赖: 0A                                                  │
│                                                          │
│ Step 1: OCR 读取 → OcrRaw                                │
│                                                          │
│ Step 2: L1 分类                                           │
│   figure_type:                                           │
│     forest_plot      森林图                               │
│     km_curve         Kaplan-Meier 生存曲线                │
│     bar_chart        柱状图                               │
│     scatter_plot     散点图                               │
│     box_plot         箱线图                               │
│     flow_diagram     流程图 (CONSORT/PRISMA)              │
│     heatmap          热力图                               │
│     other_data       其他含数据的图                        │
│     non_data         非数据图（示意图、照片等）             │
│                                                          │
│ Step 3: 按 figure_type 路由提取                           │
│                                                          │
│   forest_plot 专用:                                       │
│     studies: [                                           │
│       { label, n, effect_size, ci_lower, ci_upper,       │
│         weight, subgroup }                               │
│     ]                                                    │
│     overall: { effect_size, ci_lower, ci_upper }         │
│     heterogeneity: { I2, Q, p_value, tau2 }              │
│     model_type: "fixed" | "random"                       │
│                                                          │
│   km_curve 专用:                                          │
│     curves: [                                            │
│       { group_label, time_points[], survival_probs[],    │
│         at_risk[], events[] }                            │
│     ]                                                    │
│     median_survival: [{ group, median, ci }]             │
│     hazard_ratio: { hr, ci_lower, ci_upper, p }          │
│                                                          │
│   flow_diagram 专用:                                      │
│     stages: [                                            │
│       { stage_name, n,                                   │
│         exclusions: [{ reason, n }] }                    │
│     ]                                                    │
│     final_included: { total, per_arm: [...] }            │
│                                                          │
│   bar/scatter/box/heatmap/other_data 通用:                │
│     axes: { x_label, y_label, units }                    │
│     data_points: [...]                                   │
│     group_comparisons: [...]                             │
│                                                          │
│   non_data:                                               │
│     description only                                     │
│                                                          │
│ 输出: CleanImages[]                                      │
│   { image_id, figure_type, has_data, description,        │
│     structured_data: {...}, key_datapoints: [...],        │
│     text_rendering, extraction_confidence: 0.0-1.0 }     │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 0D: TableProcessor（L1）                                  │
│ ────────────────────────                                 │
│                                                          │
│ 模型: L1，全部 RawTables 并行                             │
│ 依赖: 0A                                                  │
│                                                          │
│ L1 输入: 原始 HTML + caption + 上下文文本                  │
│ L1 任务:                                                  │
│   理解结构（合并行列、嵌套维度）                           │
│   识别表格类型                                            │
│   提取结构化数据                                          │
│   生成 text_rendering（忠实转写，不省略）                  │
│                                                          │
│ 输出: CleanTables[]                                      │
│   { table_id, table_type, caption, summary,              │
│     structured_data: { headers, rows, subgroups },       │
│     key_datapoints: [...], text_rendering }              │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 0E: Merger（纯代码）                                     │
│ ────────────────────                                     │
│                                                          │
│ 依赖: 0B + 0C + 0D + 0A(BlockIndex)                      │
│                                                          │
│ 逻辑:                                                    │
│   对每个 CleanText:                                       │
│     table_slots → 插入 CleanTable.text_rendering          │
│     figure_slots → 插入 CleanImage.text_rendering         │
│     分隔标记:                                             │
│       <<<TABLE: {table_id}>>>                            │
│       {text_rendering}                                   │
│       <<<END TABLE>>>                                    │
│       <<<FIGURE: {image_id}>>>                           │
│       {text_rendering}                                   │
│       <<<END FIGURE>>>                                   │
│   未引用的 table/image → 独立 FusedChunk                  │
│                                                          │
│ 输出: FusedChunks[]                                      │
│   { chunk_id, paper_id, raw_text, fused_text,            │
│     section_type, analytical_value, content_nature,       │
│     embedded_tables: [...], embedded_figures: [...],      │
│     char_start, char_end }                               │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 0F: CrossSourceChecker（L1）                              │
│ ────────────────────────────                             │
│                                                          │
│ 模型: L1                                                  │
│ 并发: 含多数据源的 FusedChunks 并行                       │
│ 依赖: 0E + 0C + 0D                                       │
│                                                          │
│ 触发: FusedChunk 同时含 embedded_tables 和/或              │
│       embedded_figures → 才校验；纯文本 → 跳过            │
│                                                          │
│ L1 任务:                                                  │
│   text 中数字 vs 嵌入的 table/figure 数据是否一致         │
│                                                          │
│ 输出: CrossSourceFlags[]                                 │
│   { chunk_id, paper_id,                                  │
│     flags: [                                             │
│       { data_point, text_value, table_value,             │
│         figure_value,                                    │
│         status: "CONFLICT"|"CONSISTENT"|"SINGLE_SOURCE", │
│         note }                                           │
│   ] }                                                    │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 并发编排                                                 │
│ ────────                                                 │
│ 0A（代码）                                                │
│   ├──→ 0B（L1）──┐                                       │
│   ├──→ 0C（OCR+L1）├──→ 0E（代码）──→ 0F（L1）           │
│   └──→ 0D（L1）──┘                                       │
│                                                          │
│ ✅ M0 验证:                                              │
│ □ LaTeX/拼写修正？                                        │
│ □ forest_plot 含全部亚组 effect+CI？                      │
│ □ km_curve 含 HR 和 at-risk？                             │
│ □ text_rendering 含全部数据？                             │
│ □ 表格/图片位置正确插入？                                 │
│ □ CrossSourceFlags 检出已知矛盾？                         │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1A: 宽口径粗提取

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1A                                                 │
│                                                          │
│ 模块职责: 从 FusedChunks 提取所有可能的 claims            │
│          每条含精确数据溯源                                │
│                                                          │
│ 依赖: Phase 0 的 FusedChunks[] + CrossSourceFlags[]      │
│ 模型: L1，全部 FusedChunks 并行                           │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 跳过: analytical_value = "none"                          │
│                                                          │
│ L1 任务:                                                  │
│   提取所有事实性断言（正文 + TABLE + FIGURE 区域）         │
│   宽口径: 宁多勿漏                                       │
│                                                          │
│   对每条 claim 的每个 statistic 标注 provenance:          │
│   {                                                      │
│     value: "HR 0.52",                                    │
│     source_type: "text" | "table" | "figure" | "mixed",  │
│     source_id: "table_003" | "image_007" | null,         │
│     location: "Table 2, row 3, col HR"                   │
│               | "paragraph 2, sentence 3"                │
│               | "Forest plot, subgroup: low-IR",          │
│     cross_source_status:                                 │
│       "CONSISTENT" | "CONFLICT" | "SINGLE_SOURCE"        │
│   }                                                      │
│                                                          │
│   CrossSourceFlags 有 CONFLICT → claim 标注 conflict_warning│
│                                                          │
│ 输出: RawClaims[]                                        │
│   { raw_claim_id, paper_id, source_chunk_id,             │
│     claim_text, claim_type, direction,                   │
│     exact_quote,                                         │
│     drugs: [...], outcomes: [...], populations: [...],    │
│     statistics: [                                        │
│       { value, unit, context,                            │
│         provenance: { source_type, source_id,            │
│                       location, cross_source_status } }  │
│     ],                                                   │
│     strength, significance,                              │
│     data_source: "text"|"table"|"figure"|"mixed",        │
│     conflict_warnings: [...] | null }                    │
│                                                          │
│ ✅ M1a 验证:                                             │
│ □ 核心发现被提取？                                        │
│ □ 表格/图片关键数据被提取？                               │
│ □ 每个 statistic 有 provenance？                          │
│ □ CONFLICT 正确传递？                                     │
│ □ 遗漏率 < 10%？                                         │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1B: Embedding + 聚类 + LLM 仲裁 + 召回

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1B                                                 │
│                                                          │
│ 模块职责: 聚类 + LLM 验证边界 + 覆盖度回查 + 召回        │
│                                                          │
│ 依赖:                                                    │
│   Phase 1A 的 RawClaims[]                                │
│   Phase 0 的 FusedChunks[] + CleanTables[] + CleanImages[]│
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1B-Encoder（EMB batch）                                   │
│ ─────────────────────────                                │
│                                                          │
│ 编码:                                                    │
│   Claim 向量:  RawClaim.claim_text → embedding           │
│   Chunk 向量:  FusedChunk.fused_text → embedding         │
│   Table 向量:  CleanTable.text_rendering → embedding     │
│   Image 向量:  CleanImage.text_rendering → embedding     │
│                (has_data=true only)                       │
│                                                          │
│ 构建统一 ANN 索引:                                       │
│   Chunk + Table + Image 向量入同一索引                    │
│   每个带标签: type + id + paper_id                        │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1B-IntraCluster: 论文内聚类 + LLM 仲裁                   │
│ ──────────────────────────────────────────                │
│                                                          │
│ Step 1: 向量预聚类（代码）                                │
│   同论文 RawClaim 向量                                    │
│   sim > 0.80 → 候选同簇                                  │
│                                                          │
│ Step 2: LLM 仲裁（L1）                                   │
│   候选簇（2+ claims）:                                   │
│     L1 判断: 是否说同一个发现？                           │
│     verdict: "confirm" | "split"                         │
│     split → sub_clusters + reason                        │
│                                                          │
│   sim 0.60-0.80 区间的 claim 对（"边界区"）:              │
│     L1 判断: 同一发现不同措辞？                           │
│     是 → 合入同簇                                        │
│     （解决 "reduced mortality" vs "improved survival"）   │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1B-Coverage: 覆盖度分析 + 二次提取                       │
│ ────────────────────────────────────                     │
│                                                          │
│ 每个 FusedChunk:                                         │
│   max_sim = max(cos_sim(chunk_vec, all claim_vecs))      │
│   max_sim < 0.5 且 analytical_value != "none"            │
│   → GapChunk → L1 二次提取（侧重隐含断言、知识缺口）    │
│   新 claims → 补入 RawClaims[]，编码补入 ANN 索引         │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1B-CrossCluster: 跨论文聚类 + LLM 仲裁                   │
│ ──────────────────────────────────────────                │
│                                                          │
│ Step 1: 向量预聚类（代码）                                │
│   sim > 0.85 → 候选 EQUIVALENT                           │
│   0.60 < sim ≤ 0.85 → 候选 SIMILAR                      │
│   sim ≤ 0.60 → 不同簇                                   │
│                                                          │
│ Step 2: LLM 仲裁（L1）                                   │
│   候选 EQUIVALENT:                                       │
│     L1 确认 → "equivalent" | "similar" | "different"     │
│   候选 SIMILAR 中 sim 0.60-0.70:                         │
│     L1 判断是否应归入同簇                                 │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1B-Recall: ANN Top10 召回                                │
│ ──────────────────────────                               │
│                                                          │
│ 每个 CrossCluster:                                       │
│   (a) 簇中心向量 → ANN Top10（不设阈值）                 │
│   (b) 定向补充: claim 引用的 table/image 不在 Top10       │
│       → 强制追加                                         │
│   (c) 冲突追加: 簇内有 conflict_warnings                  │
│       → 追加冲突涉及的 table/figure                       │
│                                                          │
│ 产出: 每簇 = {                                           │
│   cluster_id, cluster_type,                              │
│   claims: [...],                                         │
│   ann_top10: [{ type, id, score, content }],             │
│   forced_recalls: [...],                                 │
│   conflict_materials: [...] }                            │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 并发编排                                                 │
│ ────────                                                 │
│ 1B-Encoder（EMB）                                         │
│   ├──→ 1B-IntraCluster（L1）──┐                          │
│   └──→ 1B-Coverage（L1）──────┤                          │
│                               ▼                          │
│                        1B-CrossCluster（L1）              │
│                               │                          │
│                               ▼                          │
│                        1B-Recall（代码）                   │
│                                                          │
│ ✅ M1b 验证:                                             │
│ □ LLM 仲裁修正了误聚类？                                  │
│ □ LLM 仲裁挽回了被阈值错分的等价 claims？                 │
│ □ 覆盖度发现真正遗漏？                                    │
│ □ ANN Top10 含相关原文？                                  │
│ □ conflict claims 追加了冲突源？                          │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1C: 归并精炼

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1C                                                 │
│                                                          │
│ 模块职责: 每个聚类 → L2 合并 + 交叉验证 + 精炼           │
│                                                          │
│ 依赖: Phase 1B 的 VerifiedClusters[]                     │
│ 模型: L2，cluster 间并行                                  │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ L2 输入（每个簇）:                                       │
│   簇内 RawClaims（含 provenance, conflict_warnings）     │
│   ANN Top10 + forced_recalls + conflict_materials        │
│                                                          │
│ L2 任务:                                                  │
│   (a) 簇验证: claims 同义？不是 → 拆分                   │
│   (b) 数据验证 + 溯源核对:                               │
│       用 provenance 回溯原始数据源                        │
│       conflict_warnings → validation_notes 显式标注      │
│   (c) 合并成 MergedClaim:                                │
│       最精确断言 + 最佳 exact_quote                       │
│   (d) Evidence 提取:                                     │
│       从召回原文提取 support/contradict/partial           │
│   (e) Entity 识别:                                       │
│       Drug / Drug_class / Outcome / Population           │
│       由 L2 自行识别和分类，不依赖预定义词表              │
│                                                          │
│ 输出:                                                    │
│   MergedClaims[]                                         │
│     { merged_claim_id, claim_text, claim_type,           │
│       direction, strength, significance,                 │
│       exact_quote,                                       │
│       drugs, outcomes, populations,                      │
│       statistics: [                                      │
│         { value, unit, context,                          │
│           provenance_chain: [                            │
│             { source_type, source_id, location,          │
│               cross_source_status, verified: bool }      │
│           ] }                                            │
│       ],                                                 │
│       source_papers: [...],                              │
│       l1_raw_claim_ids: [...],                           │
│       conflict_notes: [...],                             │
│       validation_notes }                                 │
│                                                          │
│   Evidences[]                                            │
│     { evidence_id, claim_id,                             │
│       content, source_id, source_type,                   │
│       stance: "support"|"contradict"|"partial",          │
│       strength: 0.0-1.0 }                                │
│                                                          │
│   Entities[]                                             │
│     { entity_id, name, type, aliases,                    │
│       claim_ids: [...] }                                 │
│                                                          │
│ ✅ M1c 验证:                                             │
│ □ 合并后数量 < RawClaims？                                │
│ □ 数据与原文一致？                                        │
│ □ provenance_chain 中 verified=true 比例？                │
│ □ conflict_notes 正确传递？                               │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1N: LLM 规范化

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1N                                                 │
│                                                          │
│ 模块职责:                                                │
│   消除上游归并产生的编码不一致                             │
│   由 LLM 自主建立全局实体注册表（无预定义词表）           │
│   拆分非原子 claim                                        │
│   纯标准化层，不改变语义                                  │
│                                                          │
│ 依赖: Phase 1C 的 MergedClaims[] + Entities[]            │
│ 模型: L1，全部 MergedClaims 并行                          │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1N-Schema: 字段枚举规范化                                │
│ ─────────────────────────                                │
│                                                          │
│ 受控枚举（硬编码允许值，L1 做映射）:                      │
│                                                          │
│   sig_flag:                                              │
│     significant / non_significant / not_reported         │
│     / not_applicable / mixed                             │
│                                                          │
│   strength:                                              │
│     strong / moderate / weak / mixed / preliminary       │
│                                                          │
│   direction:                                             │
│     positive / negative / neutral / mixed                │
│                                                          │
│   claim_type:                                            │
│     efficacy / safety / mechanism / comparison           │
│     / prognostic / epidemiological / limitation          │
│     / gap / methodological                               │
│                                                          │
│   evidence_level（新增字段）:                             │
│     primary_rct / secondary_analysis / meta_analysis     │
│     / observational / preclinical / secondary_citation   │
│     / expert_opinion                                     │
│                                                          │
│   study_design（新增字段）:                               │
│     double_blind_rct / single_blind_rct / open_label_rct │
│     / observational_cohort / case_control                │
│     / cross_sectional / meta_analysis / preclinical      │
│     / not_applicable                                     │
│                                                          │
│ L1 任务:                                                  │
│   当前字段值 → 映射到受控枚举                             │
│   补充 evidence_level 和 study_design                    │
│   无法确定 → 标记 normalization_uncertain                 │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1N-Entity: 实体归一化（LLM 自主发现，无预定义词表）       │
│ ──────────────────────────────────────────────────       │
│                                                          │
│ Step 1: 收集全部 Entities（Phase 1C 产出）                │
│                                                          │
│ Step 2: L1 全局归一化（单次调用，输入全部 entities）      │
│   L1 任务:                                                │
│     审视所有 entities，自主判断:                           │
│       哪些是同一事物的不同写法 → 合并                     │
│       每组选一个 canonical_name                           │
│       记录所有 aliases                                    │
│       分类: drug / drug_class / outcome / population     │
│     示例（L1 自主发现）:                                  │
│       "dapaglifozin", "dapagliflozin" → dapagliflozin    │
│       "SGLT2i", "SGLT2-inhibitors"                       │
│         → SGLT2 inhibitors (drug_class)                  │
│       "LVMi", "left ventricular mass index" → LVMi       │
│       "6MWT", "6-minute walk test distance" → 6MWT       │
│                                                          │
│ Step 3: 全局替换                                         │
│   用 EntityRegistry 替换 MergedClaims 中的 entity 引用    │
│                                                          │
│ 输出:                                                    │
│   EntityRegistry（LLM 自主构建）                          │
│     { canonical_name, aliases: [...],                    │
│       entity_type, claim_ids: [...] }                    │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1N-Atomize: 原子性检查 + 拆分                            │
│ ─────────────────────────────                            │
│                                                          │
│ L1 任务:                                                  │
│   每个 MergedClaim:                                       │
│     含多个独立断言？→ 拆分                                │
│   原子性标准:                                            │
│     一条 claim 只有一个 direction                         │
│     一条 claim 只涉及一个 primary outcome                 │
│     一条 claim 只涉及一个 comparison                      │
│     违反 → 拆分                                          │
│   拆分后每条继承原始 provenance + source 信息              │
│   关系: child ← SPLIT_FROM → parent                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 输出:                                                    │
│   NormalizedClaims[]                                     │
│     { normalized_claim_id,                               │
│       merged_claim_id (parent if split),                 │
│       claim_text, claim_type, direction, strength,       │
│       sig_flag, evidence_level, study_design,            │
│       exact_quote, drugs, outcomes, populations,         │
│       statistics: [... with provenance_chain ...],       │
│       source_papers, l1_raw_claim_ids,                   │
│       conflict_notes, validation_notes,                  │
│       split_from: null | parent_id,                      │
│       split_siblings: [...] | null }                     │
│                                                          │
│   EntityRegistry                                         │
│                                                          │
│   NormalizationLog[]                                     │
│     { claim_id,                                          │
│       changes: [{ field, before, after, reason }],       │
│       split_info: null | { parent_id, child_ids } }      │
│                                                          │
│ ✅ M1n 验证:                                             │
│ □ sig_flag 全属于受控枚举？                               │
│ □ 同一药物跨 claims 用相同 canonical_name？               │
│ □ 拆分后每条只有一个 direction？                          │
│ □ 拆分保留完整 provenance_chain？                         │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1D: LLM 审核

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1D                                                 │
│                                                          │
│ 模块职责:                                                │
│   对每个 NormalizedClaim 独立审核                         │
│   重新召回 + 因果语言审计 + 人群范围验证                  │
│   质量保证层                                              │
│                                                          │
│ 依赖:                                                    │
│   Phase 1N 的 NormalizedClaims[] + EntityRegistry         │
│   Phase 1B 的 ANN 索引                                   │
│   Phase 0 的 CrossSourceFlags[]                          │
│ 模型: L2，每个 claim 独立                                 │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1D.1: 重新 ANN Top5 召回                                 │
│   claim_text → EMB → ANN Top5                            │
│                                                          │
│ 1D.2: L2 审核                                            │
│                                                          │
│ L2 输入:                                                  │
│   NormalizedClaim（含 provenance_chain）                  │
│   ANN Top5 召回材料                                      │
│   CrossSourceFlags（如相关 chunk 有 CONFLICT）            │
│   EntityRegistry 中相关 entities                         │
│                                                          │
│ L2 任务:                                                  │
│                                                          │
│   (a) 事实准确性                                         │
│       数据与原文一致？                                    │
│       用 provenance_chain 精确回溯                        │
│       张冠李戴检测                                        │
│                                                          │
│   (b) 完整性                                             │
│       遗漏重要限定条件？                                  │
│                                                          │
│   (c) 归类准确性                                         │
│       claim_type / direction / strength /                │
│       evidence_level / study_design 正确？                │
│                                                          │
│   (d) 因果语言审计                                       │
│       ┌──────────────────────┬────────────────────┐      │
│       │ 条件                  │ 要求               │      │
│       ├──────────────────────┼────────────────────┤      │
│       │ observational        │ "associated with"  │      │
│       │ secondary_analysis   │ 必须含 "post hoc"  │      │
│       │ preclinical          │ 必须含 "suggests"  │      │
│       │ secondary_citation   │ 必须标注引用来源    │      │
│       │ primary_rct          │ 允许因果措辞        │      │
│       └──────────────────────┴────────────────────┘      │
│                                                          │
│   (e) 人群范围验证                                       │
│       原文有人群限定但 claim 丢了 → flag + fix            │
│                                                          │
│   (f) 跨源一致性                                         │
│       CONFLICT → review_note 显式标注 + claim 体现矛盾   │
│                                                          │
│   (g) Evidence 质量                                      │
│       Top5 中有新 evidence → 补提                        │
│                                                          │
│   (h) Entity 准确性                                      │
│       基于 EntityRegistry 核对                            │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ quality_flags 受控词表:                                   │
│                                                          │
│ data_integrity:                                          │
│   table_narrative_inconsistency                          │
│   figure_narrative_inconsistency                         │
│   cross_source_conflict                                  │
│   ocr_error_detected                                     │
│   statistic_mismatch                                     │
│                                                          │
│ causal_inference:                                        │
│   causal_language_for_observational                      │
│   missing_post_hoc_qualifier                             │
│   missing_preclinical_qualifier                          │
│   mediation_inference_unsupported                        │
│                                                          │
│ scope:                                                   │
│   population_scope_lost                                  │
│   population_scope_broadened                             │
│   timeframe_omitted                                      │
│   intervention_misattributed                             │
│                                                          │
│ statistical_reporting:                                   │
│   significance_not_reported                              │
│   effect_size_not_reported                               │
│   confidence_interval_missing                            │
│   p_value_only_no_effect_size                            │
│                                                          │
│ evidence_quality:                                        │
│   secondary_citation_not_primary                         │
│   single_study_evidence                                  │
│   post_hoc_subgroup_only                                 │
│   hypothesis_generating_only                             │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ L2 输出:                                                  │
│   ReviewResult = {                                       │
│     claim_id,                                            │
│     verdict: "pass" | "revise" | "reject",               │
│     quality_flags: [...],                                │
│     causal_language_flags: [                             │
│       { phrase, issue, suggested_replacement } ],        │
│     population_scope_flags: [...],                       │
│     cross_source_flags: [...],                           │
│     revision_delta: [                                    │
│       { field, before, after, reason, evidence_ref } ],  │
│     reviewed_claim (pass/revise) | reject_reason,        │
│     additional_evidences: [...] }                        │
│                                                          │
│ 1D.3: 应用审核结果（代码）                                │
│   pass   → 原样进 ReviewedClaims[]                       │
│   revise → 修改后进 ReviewedClaims[] + ReviewNotes[]      │
│   reject → 仅进 ReviewNotes[]                            │
│                                                          │
│ 输出:                                                    │
│   ReviewedClaims[]                                       │
│   Evidences[]（含补提的）                                 │
│   ReviewNotes[]                                          │
│     { claim_id, verdict, quality_flags,                  │
│       causal_language_flags, population_scope_flags,     │
│       cross_source_flags, revision_delta,                │
│       reviewer_model, review_timestamp }                 │
│                                                          │
│ ✅ M1d 验证:                                             │
│ □ 通过率 70-85%？                                        │
│ □ revise 修改有理有据？                                   │
│ □ reject 理由成立？                                       │
│ □ 因果审计检出已知问题？                                  │
│ □ 范围验证防止过度泛化？                                  │
│ □ 跨源矛盾显式标注？                                     │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1F: LLM 语义去重

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1F                                                 │
│                                                          │
│ 模块职责:                                                │
│   消除审核后仍存在的语义重复                               │
│   从重复簇中选最佳代表 claim                              │
│   保留完整去重审计日志                                    │
│                                                          │
│ 设计动机:                                                │
│   Phase 1B 聚类在 raw claims 层面做，即使加了 LLM 仲裁    │
│   也可能不够激进                                          │
│   同一发现的变体可能被分到不同簇                           │
│   Phase 1C 各自独立合并 → 语义高度重叠的 claims           │
│   Phase 1D 逐条审核，不做跨 claim 去重                   │
│   → 需要专门的去重层                                     │
│                                                          │
│ 依赖: Phase 1D 的 ReviewedClaims[]                       │
│ 模型: EMB + L2                                            │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1F.1: 向量预筛（代码 + EMB）                             │
│ ────────────────────────────                             │
│                                                          │
│ ReviewedClaims → claim_text → EMB → 向量                 │
│ 所有 claim 对 cosine similarity                          │
│   sim > 0.80 → dedup_candidate_pair                      │
│ 连通分量聚合 → dedup_groups                              │
│ group 仅 1 条 → 跳过                                    │
│ group 2+ 条 → 送 L2                                     │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1F.2: L2 语义去重精判                                    │
│ ──────────────────────                                   │
│                                                          │
│ 模型: L2，dedup_group 间并行                              │
│                                                          │
│ L2 输入（每个 dedup_group）:                              │
│   group 内所有 ReviewedClaims 完整字段                    │
│                                                          │
│ L2 任务:                                                  │
│                                                          │
│   (a) 关系判断（每对 claims）:                            │
│     "duplicate"      完全等价 → 去重                      │
│     "subset"         A 是 B 的子集 → 保留 B               │
│     "complementary"  互补不同侧面 → 都保留                │
│     "different"      实际不同 → 都保留                    │
│                                                          │
│   (b) 代表性 claim 选择（duplicate 组）:                  │
│     优先: 覆盖最多 source_papers                          │
│     其次: 最完整 statistics                               │
│     其次: evidence_level 最高                             │
│     其次: quality_flags 最少                              │
│     其次: claim_text 最精确简洁                           │
│                                                          │
│   (c) 信息合并（duplicate/subset 组）:                    │
│     代表 claim 吸收被淘汰 claims 的:                      │
│       额外 source_papers                                 │
│       额外 evidence                                      │
│       额外 statistics                                    │
│       额外 quality_flags                                 │
│                                                          │
│ L2 输出:                                                  │
│   { group_id,                                            │
│     relationships: [{ claim_a, claim_b, relation,        │
│                       reason }],                         │
│     retained: [{ claim_id,                               │
│                  absorbed_from: [...],                    │
│                  merged_additions: {...} }],              │
│     removed: [{ claim_id, reason, absorbed_by }] }       │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 1F.3: 应用（代码）                                       │
│ ──────────────────                                       │
│                                                          │
│ retained → 应用 merged_additions → FinalClaims[]         │
│ removed → 不进 FinalClaims[]                             │
│ 不在任何 dedup_group → 直接进 FinalClaims[]              │
│                                                          │
│ 输出:                                                    │
│   FinalClaims[]                                          │
│     每个增加: absorbed_claim_ids, dedup_group_id          │
│                                                          │
│   DeduplicationLog[]                                     │
│     { group_id, claims_in_group, relationships,          │
│       retained_ids, removed_ids_with_reasons }           │
│                                                          │
│ ✅ M1f 验证:                                             │
│ □ 去重率 10-30%？                                        │
│ □ 被淘汰 claims 真的与保留的等价？                        │
│ □ 代表 claim 吸收了被淘汰 claims 的关键信息？             │
│ □ complementary/different 正确保留了不同 claims？          │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 2: 图构建 + 跨论文判定 + 置信度传播

```
┌──────────────────────────────────────────────────────────┐
│ Phase 2                                                  │
│                                                          │
│ 依赖: Phase 1F FinalClaims[] + Evidences[]               │
│       + EntityRegistry                                   │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 2A: 建图                                                 │
│ ────────                                                │
│                                                          │
│ 节点: Paper / FinalClaim / Evidence / Entity             │
│ 边:                                                      │
│   Paper ──CONTAINS──→ FinalClaim                         │
│   Evidence ──SUPPORTS(w)──→ FinalClaim                   │
│   Evidence ──CONTRADICTS(w)──→ FinalClaim                │
│   FinalClaim ──EQUIVALENT──→ FinalClaim（跨论文）        │
│   FinalClaim ──SIMILAR──→ FinalClaim（跨论文）           │
│   FinalClaim ──ABOUT──→ Entity                           │
│   FinalClaim ──SPLIT_FROM──→ FinalClaim                  │
│   FinalClaim ──ABSORBED──→ FinalClaim                    │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 2B: L2 跨论文关系精判                                    │
│ ──────────────────────                                   │
│                                                          │
│ 模型: L2，claim 对间并行                                  │
│                                                          │
│ SIMILAR 边的 claim 对 → L2 判定:                         │
│   AGREE / CONTRADICT / REFINE / INDEPENDENT              │
│                                                          │
│ 如果 CONTRADICT:                                         │
│   contradiction_type:                                    │
│     population_difference      人群不同                  │
│     design_difference          研究设计不同              │
│     outcome_difference         结局指标不同              │
│     timeframe_difference       随访时间不同              │
│     dose_difference            剂量/方案不同             │
│     statistical_artifact       统计方法差异              │
│     genuine_disagreement       真正的科学分歧             │
│     unclear                    原因不明                  │
│   explanation: "..."                                     │
│                                                          │
│ EQUIVALENT 边 → 默认 AGREE                               │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 2C: 置信度传播                                           │
│ ────────────────                                         │
│                                                          │
│ 2C.1: 初始化（代码）                                     │
│                                                          │
│   strength → 基础权重:                                   │
│     strong=1.0, moderate=0.7, weak=0.4,                  │
│     preliminary=0.2, mixed=0.5                           │
│                                                          │
│   evidence_level → 系数:                                 │
│     primary_rct=1.0, meta_analysis=1.1,                  │
│     secondary_analysis=0.7, observational=0.6,           │
│     preclinical=0.3, secondary_citation=0.5,             │
│     expert_opinion=0.3                                   │
│                                                          │
│   sig_flag → 系数:                                       │
│     significant=1.0, non_significant=0.5,                │
│     not_reported=0.6, mixed=0.5, not_applicable=0.8      │
│                                                          │
│   quality_flags → 惩罚: 每个 flag ×0.95                  │
│                                                          │
│   local_score = Σ(evidence_strength × stance_sign)       │
│                 × strength_w × evidence_level_c          │
│                 × sig_flag_c × quality_penalty            │
│   confidence_0 = sigmoid(local_score)                    │
│                                                          │
│ 2C.2: 迭代传播（纯数学）                                 │
│   AGREE → 互升 / CONTRADICT → 互降 / REFINE → 微调      │
│   阻尼 d=0.85, max 30 轮或 max|delta|<0.001              │
│                                                          │
│ 2C.3: 鲁棒性校验                                        │
│   confidence_0 ±10% 扰动，重跑 5 次                      │
│   Kendall tau > 0.95 → 稳定                              │
│   tau < 0.95 → 标记 confidence_unstable                  │
│                                                          │
│ 产出:                                                    │
│   ConfidenceScores[]                                     │
│     { claim_id, local_score, global_confidence,          │
│       confidence_stable: bool,                           │
│       score_breakdown: {                                 │
│         strength_w, evidence_level_c, sig_flag_c,        │
│         quality_penalty, n_support, n_contradict,        │
│         n_cross_agree, n_cross_contradict } }            │
│                                                          │
│ ✅ M2 验证:                                              │
│ □ 高置信 claim 确实有充分证据？                           │
│ □ 低置信 claim 确实不足或有争议？                         │
│ □ 跨论文矛盾正确检测？                                    │
│ □ contradiction_type 归因合理？                           │
│ □ tau > 0.95？                                           │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 3: 人类可读报告生成

```
┌──────────────────────────────────────────────────────────┐
│ Phase 3                                                  │
│                                                          │
│ 模块职责:                                                │
│   从结构化数据生成人类可读的 txt 报告                     │
│   最终产出: final_report.txt                             │
│                                                          │
│ 依赖: Phase 2 全部产出 + Phase 1 全部中间产出             │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 3A: 论点簇构建（代码）                                   │
│ ──────────────────────                                   │
│                                                          │
│ 按 EQUIVALENT + AGREE 边做连通分量                        │
│ 每个连通分量 = 一个论点簇                                 │
│ 按 global_confidence 降序排列                             │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 3B: 簇详情组装（代码）                                   │
│ ──────────────────────                                   │
│                                                          │
│ 每个论点簇收集:                                          │
│   representative_claim (置信度最高)                       │
│   all_claims (簇内所有 FinalClaims)                       │
│   by_paper: 每篇论文中该论点的具体表述和原文               │
│   all_evidences: 支持/反对该论点的所有 evidence            │
│   all_statistics: 所有数据点 + provenance                 │
│   cross_paper_relations: AGREE/CONTRADICT/REFINE         │
│   entities_involved                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 3C: L2 报告撰写                                         │
│ ──────────────────                                       │
│                                                          │
│ 模型: L2                                                  │
│ 并发: 每个论点簇独立生成报告段落                          │
│                                                          │
│ L2 输入（每个论点簇）:                                    │
│   3B 组装的完整簇详情                                     │
│                                                          │
│ L2 任务:                                                  │
│   按以下固定格式生成该论点的报告段落（纯文本）:           │
│                                                          │
│ ─────────── 输出格式模板 ───────────                      │
│                                                          │
│   ## 论点 {N}: {论点标题}                                 │
│                                                          │
│   置信度: {global_confidence}                             │
│   证据等级: {evidence_level}                              │
│   涉及论文: {n} 篇                                       │
│                                                          │
│   ### 核心论点                                            │
│   {representative_claim.claim_text 的自然语言改写}        │
│                                                          │
│   ### 各论文中的表述                                      │
│                                                          │
│   **论文 A** ({paper_title}, {year})                      │
│   - 表述: {该论文中 claim 的具体表述}                     │
│   - 原文: "{exact_quote}"                                │
│   - 研究设计: {study_design}                              │
│   - 证据等级: {evidence_level}                            │
│                                                          │
│   **论文 B** ({paper_title}, {year})                      │
│   - 表述: {该论文中 claim 的具体表述}                     │
│   - 原文: "{exact_quote}"                                │
│   - 研究设计: {study_design}                              │
│   - 证据等级: {evidence_level}                            │
│                                                          │
│   ... (所有涉及论文)                                      │
│                                                          │
│   ### 论据与数据                                          │
│                                                          │
│   **支持性证据:**                                         │
│                                                          │
│   1. {evidence_content}                                  │
│      - 数据点: {statistic.value} ({statistic.context})   │
│      - 来源: {provenance: paper_title, source_type,      │
│               location}                                  │
│      - 原文: "{evidence 对应的原文段落}"                   │
│                                                          │
│   2. ...                                                 │
│                                                          │
│   **反对性证据:** (如果有)                                 │
│                                                          │
│   1. {evidence_content}                                  │
│      - 数据点: ...                                       │
│      - 来源: ...                                         │
│      - 原文: "..."                                       │
│                                                          │
│   **部分支持:** (如果有)                                  │
│   ...                                                    │
│                                                          │
│   ### 跨论文关系                                          │
│                                                          │
│   - 论文 A ←→ 论文 B: {AGREE/CONTRADICT/REFINE}          │
│     {如果 CONTRADICT:                                    │
│       矛盾类型: {contradiction_type}                     │
│       解释: {explanation}                                │
│       维度对比:                                          │
│       | 维度     | 论文 A        | 论文 B        |       │
│       |----------|---------------|---------------|       │
│       | 人群     | ...           | ...           |       │
│       | 设计     | ...           | ...           |       │
│       | 结局     | ...           | ...           |       │
│       | 随访     | ...           | ...           |       │
│     }                                                    │
│                                                          │
│   ### 质量标注                                            │
│   - {列出该论点涉及的所有 quality_flags}                  │
│   - {因果语言问题}                                        │
│   - {范围问题}                                            │
│   - {跨源矛盾}                                           │
│                                                          │
│   ---                                                    │
│                                                          │
│ ─────────── 模板结束 ───────────                          │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 3D: 争议专题报告（L2）                                   │
│ ──────────────────────                                   │
│                                                          │
│ 对所有 CONTRADICT 关系:                                   │
│   按 contradiction 严重性分组:                            │
│     high   = genuine_disagreement, 同人群同设计           │
│     medium = 可由设计/人群差异解释                         │
│     low    = 不同结局/时间框架                            │
│                                                          │
│ L2 为每组争议生成专题段落:                                │
│   争议标题                                                │
│   正方 claim + 证据 + 原文                                │
│   反方 claim + 证据 + 原文                                │
│   归因分析                                                │
│   维度对比表                                              │
│   L2 综合评述                                            │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 3E: 报告拼装（代码 + L2）                                │
│ ─────────────────────────                                │
│                                                          │
│ L2 生成报告头部摘要:                                     │
│   输入: 所有论点簇的 representative_claims                │
│        + confidence_scores + 争议汇总                    │
│   输出: 3-5 段的全局摘要                                 │
│                                                          │
│ 代码拼装 final_report.txt:                               │
│                                                          │
│ ═══════════ final_report.txt 完整结构 ═══════════        │
│                                                          │
│   ================================================       │
│   文献分析报告                                           │
│   ================================================       │
│   生成时间: {timestamp}                                   │
│   分析论文: {n} 篇                                       │
│   提取论点: {n} 个                                       │
│   识别争议: {n} 组                                       │
│   ================================================       │
│                                                          │
│   # 摘要                                                 │
│   {L2 生成的全局摘要}                                    │
│                                                          │
│   ================================================       │
│                                                          │
│   # 论点详情                                              │
│                                                          │
│   {3C 输出的每个论点段落，按置信度降序排列}                │
│                                                          │
│   ## 论点 1: ...                                         │
│   ...                                                    │
│   ---                                                    │
│   ## 论点 2: ...                                         │
│   ...                                                    │
│   ---                                                    │
│   ...                                                    │
│                                                          │
│   ================================================       │
│                                                          │
│   # 争议专题                                              │
│                                                          │
│   {3D 输出的每组争议，按严重性降序}                        │
│                                                          │
│   ================================================       │
│                                                          │
│   # 横向对比矩阵                                         │
│                                                          │
│   {代码生成的 论文×论点 文本表格}                          │
│                                                          │
│   | 论点\论文      | 论文A   | 论文B   | 论文C   | ...   │
│   |----------------|---------|---------|---------|----   │
│   | 论点1: ...     | 支持 ✓  | 支持 ✓  | 未涉及  | ...   │
│   | 论点2: ...     | 支持 ✓  | 反对 ✗  | 支持 ✓  | ...   │
│   | 论点3: ...     | 未涉及  | 支持 ✓  | 部分 ~  | ...   │
│                                                          │
│   ================================================       │
│                                                          │
│   # 质量审计摘要                                          │
│                                                          │
│   审核统计:                                               │
│     总审核: {n}, 通过: {n}, 修订: {n}, 拒绝: {n}         │
│                                                          │
│   去重统计:                                               │
│     输入: {n} 条, 输出: {n} 条, 去重: {n} 条             │
│                                                          │
│   主要质量问题:                                           │
│     - 数据完整性问题: {n} 条                              │
│     - 因果语言问题: {n} 条                                │
│     - 范围问题: {n} 条                                   │
│     - 统计报告问题: {n} 条                                │
│     - 证据质量问题: {n} 条                                │
│                                                          │
│   跨源数据矛盾:                                          │
│     {列出所有 cross_source CONFLICT}                     │
│                                                          │
│   ================================================       │
│                                                          │
│   # 实体索引                                              │
│                                                          │
│   药物:                                                   │
│     - dapagliflozin (别名: dapaglifozin)                 │
│       涉及论点: 1, 3, 5, 7                               │
│     - ticagrelor                                         │
│       涉及论点: 8, 9, 10                                 │
│     ...                                                  │
│                                                          │
│   结局指标:                                               │
│     - LVMi (left ventricular mass index)                 │
│       涉及论点: 2, 4                                     │
│     ...                                                  │
│                                                          │
│   人群:                                                   │
│     - CKD stage 4-5                                      │
│       涉及论点: 1, 2, 3, 4, 5                            │
│     ...                                                  │
│                                                          │
│   ================================================       │
│   报告结束                                                │
│   ================================================       │
│                                                          │
│ ═══════════ 格式结束 ═══════════                          │
│                                                          │
│ ✅ M3 验证:                                              │
│ □ 每个论点都有原文引用？                                  │
│ □ 每个数据点都有溯源？                                    │
│ □ 争议报告的归因分析合理？                                │
│ □ 横向矩阵覆盖所有论文×论点？                            │
│ □ 实体索引与报告内容一致？                                │
│ □ 报告可被非专业人士理解？                                │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## 全局依赖图

```
0A ──────┬──→ 0B ──┐
         ├──→ 0C ──┼──→ 0E ──→ 0F ──→ 1A ──→ 1B-Enc ──┬──→ 1B-Intra ──┐
         └──→ 0D ──┘                                    ├──→ 1B-Cover ──┤
                                                        └───────────────┤
                                                                        ▼
                                                                  1B-Cross
                                                                        │
                                                                        ▼
                                                                  1B-Recall
                                                                        │
                                                                        ▼
                                                                       1C
                                                                        │
                                                                        ▼
                                                                       1N
                                                                        │
                                                                        ▼
                                                                  1D-Recall
                                                                        │
                                                                        ▼
                                                                  1D-Review
                                                                        │
                                                                        ▼
                                                                  1D-Apply
                                                                        │
                                                                        ▼
                                                                  1F-PreScreen
                                                                        │
                                                                        ▼
                                                                  1F-Dedup
                                                                        │
                                                                        ▼
                                                                  1F-Apply
                                                                        │
                                                                        ▼
                                                              2A → 2B → 2C
                                                                        │
                                                                        ▼
                                                        3A → 3B → 3C/3D → 3E
                                                                        │
                                                                        ▼
                                                              final_report.txt
```

---

## 文件树

```
paper-claim-extraction/
│
├── README.md
│
├── config/
│   └── controlled_vocab.yaml      # 受控枚举定义
│                                    sig_flag / strength / direction
│                                    claim_type / evidence_level
│                                    study_design / quality_flags
│                                    contradiction_type
│
├── prompts/
│   ├── phase0/
│   │   ├── text_clean/
│   │   │   └── current.md → v{n}.md
│   │   ├── ocr_read/
│   │   │   └── current.md
│   │   ├── ocr_classify/
│   │   │   └── current.md
│   │   ├── ocr_forest_plot/
│   │   │   └── current.md
│   │   ├── ocr_km_curve/
│   │   │   └── current.md
│   │   ├── ocr_general_chart/
│   │   │   └── current.md
│   │   ├── ocr_flow_diagram/
│   │   │   └── current.md
│   │   ├── table_understand/
│   │   │   └── current.md
│   │   └── cross_source_check/
│   │       └── current.md
│   ├── phase1a/
│   │   └── extract_claims/
│   │       └── current.md
│   ├── phase1b/
│   │   ├── cluster_arbitrate/
│   │   │   └── current.md
│   │   ├── boundary_judge/
│   │   │   └── current.md
│   │   └── re_extract/
│   │       └── current.md
│   ├── phase1c/
│   │   └── merge_refine/
│   │       └── current.md
│   ├── phase1n/
│   │   ├── schema_normalize/
│   │   │   └── current.md
│   │   ├── entity_normalize/
│   │   │   └── current.md
│   │   └── atomize/
│   │       └── current.md
│   ├── phase1d/
│   │   └── review/
│   │       └── current.md
│   ├── phase1f/
│   │   └── semantic_dedup/
│   │       └── current.md
│   ├── phase2/
│   │   └── cross_paper_judge/
│   │       └── current.md
│   └── phase3/
│       ├── report_section/
│       │   └── current.md
│       ├── controversy_section/
│       │   └── current.md
│       └── summary/
│           └── current.md
│
├── data/
│   ├── input/
│   │   ├── paper_001/
│   │   │   ├── full.md
│   │   │   └── images/
│   │   └── ...
│   │
│   └── runs/
│       └── {run_id}/
│           ├── run_manifest.json
│           ├── .cache/
│           │
│           ├── phase0/
│           │   └── papers/
│           │       └── {paper_id}/
│           │           ├── text_blocks.json
│           │           ├── raw_tables.json
│           │           ├── raw_images.json
│           │           ├── block_index.json
│           │           ├── clean_texts.json
│           │           ├── clean_images.json
│           │           ├── clean_tables.json
│           │           ├── fused_chunks.json
│           │           └── cross_source_flags.json
│           │
│           ├── phase1a/
│           │   ├── papers/
│           │   │   └── {paper_id}/
│           │   │       └── raw_claims.json
│           │   └── all_raw_claims.json
│           │
│           ├── phase1b/
│           │   ├── embeddings/
│           │   │   ├── claim_vectors.npy
│           │   │   ├── chunk_vectors.npy
│           │   │   ├── table_vectors.npy
│           │   │   ├── image_vectors.npy
│           │   │   └── ann_index.bin
│           │   ├── intra_clusters/
│           │   │   ├── {paper_id}_clusters.json
│           │   │   └── {paper_id}_arbitration.json
│           │   ├── coverage/
│           │   │   ├── gap_chunks.json
│           │   │   └── supplement_claims.json
│           │   ├── cross_clusters.json
│           │   ├── cross_arbitration.json
│           │   └── cluster_recalls/
│           │       └── cluster_{id}.json
│           │
│           ├── phase1c/
│           │   ├── merged_claims.json
│           │   ├── evidences.json
│           │   └── entities.json
│           │
│           ├── phase1n/
│           │   ├── normalized_claims.json
│           │   ├── entity_registry.json
│           │   └── normalization_log.json
│           │
│           ├── phase1d/
│           │   ├── review_recalls/
│           │   │   └── claim_{id}_top5.json
│           │   ├── review_results.json
│           │   ├── reviewed_claims.json
│           │   ├── reviewed_evidences.json
│           │   └── review_notes.json
│           │
│           ├── phase1f/
│           │   ├── dedup_candidates.json
│           │   ├── dedup_decisions.json
│           │   ├── final_claims.json
│           │   └── deduplication_log.json
│           │
│           ├── phase2/
│           │   ├── graph/
│           │   │   ├── nodes.json
│           │   │   ├── edges.json
│           │   │   └── graph.graphml
│           │   ├── cross_paper_relations.json
│           │   ├── confidence_scores.json
│           │   ├── propagation_log.json
│           │   └── robustness_check.json
│           │
│           └── phase3/
│               ├── claim_clusters.json
│               ├── cluster_details/
│               │   └── cluster_{id}.json
│               ├── report_sections/
│               │   └── section_{id}.txt
│               ├── controversy_sections/
│               │   └── controversy_{id}.txt
│               ├── comparison_matrix.txt
│               ├── summary.txt
│               └── final_report.txt      ← 最终输出
│
├── src/
│   ├── orchestrator/
│   │   ├── runner.py              # 主入口
│   │   ├── dag.py                 # DAG 依赖调度
│   │   └── checkpoint.py          # checkpoint + resume
│   │
│   ├── phase0/
│   │   ├── splitter.py            # 0A
│   │   ├── text_cleaner.py        # 0B
│   │   ├── image_processor.py     # 0C (含分类路由)
│   │   ├── table_processor.py     # 0D
│   │   ├── merger.py              # 0E
│   │   └── cross_source_checker.py # 0F
│   │
│   ├── phase1a/
│   │   └── claim_extractor.py
│   │
│   ├── phase1b/
│   │   ├── encoder.py
│   │   ├── intra_cluster.py       # 含 LLM 仲裁
│   │   ├── coverage.py
│   │   ├── cross_cluster.py       # 含 LLM 仲裁
│   │   └── recall.py
│   │
│   ├── phase1c/
│   │   └── merger.py
│   │
│   ├── phase1n/
│   │   ├── schema_normalizer.py
│   │   ├── entity_normalizer.py   # LLM 自主归一化
│   │   └── atomizer.py
│   │
│   ├── phase1d/
│   │   ├── review_recall.py
│   │   ├── reviewer.py            # 含因果审计+范围验证
│   │   └── applicator.py
│   │
│   ├── phase1f/
│   │   ├── pre_screener.py        # 向量预筛
│   │   ├── deduplicator.py        # L2 精判
│   │   └── applicator.py
│   │
│   ├── phase2/
│   │   ├── graph_builder.py
│   │   ├── cross_paper_judge.py
│   │   └── propagation.py         # 含鲁棒性校验
│   │
│   ├── phase3/
│   │   ├── cluster_builder.py
│   │   ├── detail_assembler.py
│   │   ├── report_writer.py       # L2 报告撰写
│   │   ├── controversy_writer.py  # L2 争议专题
│   │   ├── matrix_builder.py
│   │   └── assembler.py           # 拼装 final_report.txt
│   │
│   ├── llm/
│   │   ├── client.py              # 统一客户端
│   │   ├── l1.py
│   │   ├── l2.py
│   │   ├── ocr.py
│   │   ├── embedder.py
│   │   ├── rate_limiter.py
│   │   ├── retry.py
│   │   └── cache.py               # deterministic cache
│   │
│   ├── ann/
│   │   ├── index_builder.py
│   │   └── searcher.py
│   │
│   ├── models/                    # Pydantic 数据模型
│   │   ├── phase0.py
│   │   ├── phase1.py
│   │   ├── phase1n.py
│   │   ├── phase1d.py
│   │   ├── phase1f.py
│   │   ├── phase2.py
│   │   └── phase3.py
│   │
│   └── utils/
│       ├── io.py
│       ├── logging.py
│       └── validation.py          # schema + 枚举校验
│
└── tests/
    ├── test_phase0/
    ├── test_phase1a/
    ├── test_phase1b/
    ├── test_phase1c/
    ├── test_phase1n/
    ├── test_phase1d/
    ├── test_phase1f/
    ├── test_phase2/
    └── test_phase3/
