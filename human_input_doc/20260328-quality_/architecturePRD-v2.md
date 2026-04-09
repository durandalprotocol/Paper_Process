# 全 LLM 架构 

## 模型分工

```
OCR      图片→原始数据       最快最便宜
L1     清洗/理解/粗提取     快 便宜 高并发
L2                        归并/审核/跨论文     强 贵 控并发
EMB      向量编码            batch
```

## 总架构

```
15 × (full.md + images/)
 │
 ▼
┌────────────────────────────────────────────┐
│ Phase 0: 物理预切 → 三通道并行 → 代码合并   │
│ 模型: OCR + L1                             │
│ 产出: FusedChunks[] + CleanTables[]        │
│       + CleanImages[]                      │
└─────────────────┬──────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────┐
│ Phase 1A: L1 宽口径粗提取                   │
│ 全并行                                     │
│ 产出: RawClaims[]                          │
└─────────────────┬──────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────┐
│ Phase 1B: Embedding + ANN Top10 聚类        │
│ 编码 → 论文内聚类 → 覆盖度 → 二次提取       │
│ → 跨论文聚类 → 每簇 ANN Top10 召回原文      │
│ 产出: ClaimClusters[] + 每簇附带召回材料     │
└─────────────────┬──────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────┐
│ Phase 1C: L2 归并精炼                       │
│ 每个簇 + 召回材料 → L2                      │
│ 产出: MergedClaims[] + Evidence[] + Entity[]│
└─────────────────┬──────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────┐
│ Phase 1D: L2 审核                           │
│ 每个 MergedClaim → 重新 ANN Top5 召回原文   │
│ → L2 审核 + 改进意见                        │
│ 产出: FinalClaims[] + ReviewNotes[]         │
└─────────────────┬──────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────┐
│ Phase 2: 图构建 + L2 跨论文判定 + 置信度传播 │
└─────────────────┬──────────────────────────┘
                  │
                  ▼
┌────────────────────────────────────────────┐
│ Phase 3: 聚合输出                           │
└────────────────────────────────────────────┘
```

---

## Phase 0: 物理预切 → 三通道并行 → 代码合并

```
┌──────────────────────────────────────────────────────────┐
│ Phase 0                                                  │
│                                                          │
│ 模块职责：把 full.md + images/ 变成可分析的 FusedChunks    │
│ 对外接口：接收原始文件，产出结构化 chunks                   │
│ 内部解耦：4 个独立子模块                                   │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 0A: Splitter（物理预切）                           │
│ ─────────────────────────────                            │
│                                                          │
│ 职责：纯机械切分 + 资源索引                               │
│ 依赖：无                                                 │
│ 输入：full.md, images/ 目录                               │
│ 输出：                                                    │
│   TextBlocks[]   原始脏文本块 + 位置信息                   │
│   RawTables[]    原始 HTML + 所属 block + caption          │
│   RawImages[]    图片路径 + caption + 所属 block           │
│   BlockIndex     关联索引（block↔table↔image）            │
│                                                          │
│ 逻辑：                                                    │
│   按 markdown # 切段                                      │
│   段 > 2000 字 → 段落边界切到 ~1500 字                     │
│   段 < 300 字 → 与相邻段合并                               │
│   扫描 <table> → 提取 HTML，记录所属 block                 │
│   扫描 ![](images/) → 记录路径+caption，记录所属 block     │
│   建立双向关联索引                                        │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 0B: TextCleaner（文本清洗）                        │
│ ─────────────────────────────────                        │
│                                                          │
│ 职责：L1 清洗文本 + 理解章节                               │
│ 依赖：0A 的 TextBlocks[]                                 │
│ 模型：L1                                                 │
│ 并发：全部 TextBlocks 并行                                │
│                                                          │
│ L1 任务（单次调用）：                                      │
│   文本清洗（LaTeX→可读、OCR拼写纠错、断词修复）            │
│   章节类型识别                                             │
│   分析价值判断                                             │
│   内容本质分类                                             │
│   标记 table_slots 和 figure_slots                        │
│                                                          │
│ 输出：CleanTexts[]                                        │
│   每个 CleanText = {                                     │
│     block_id, cleaned_text,                              │
│     section_type, analytical_value, content_nature,      │
│     table_slots: [{ position, table_ref }],              │
│     figure_slots: [{ position, figure_ref }]             │
│   }                                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 0C: ImageProcessor（图片处理）                     │
│ ─────────────────────────────────────                    │
│                                                          │
│ 职责：OCR 读图 → L1 清洗纠错                              │
│ 依赖：0A 的 RawImages[]                                  │
│ 模型：OCR + L1                                           │
│ 并发：所有图片并行；每张图片内 OCR→L1 串行                 │
│                                                          │
│ 步骤：                                                    │
│   OCR 读取 → OcrRaw                                      │
│     判断 has_data（是否为数据图）                          │
│     原样转录图中文字和数据点                               │
│                                                          │
│   L1 清洗（仅 has_data=true）→ CleanImage                │
│     纠正 OCR 错误                                        │
│     结构化数据点                                          │
│     生成 text_rendering                                  │
│                                                          │
│   has_data=false → CleanImage 仅含描述，无数据            │
│                                                          │
│ 输出：CleanImages[]                                       │
│   每个 CleanImage = {                                    │
│     image_id, has_data, figure_type,                     │
│     description, key_datapoints: [...],                  │
│     text_rendering                                       │
│   }                                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 0D: TableProcessor（表格处理）                     │
│ ─────────────────────────────────────                    │
│                                                          │
│ 职责：L1 理解表格 + 结构化 + 文字化                       │
│ 依赖：0A 的 RawTables[]                                  │
│ 模型：L1                                                 │
│ 并发：全部 RawTables 并行                                 │
│                                                          │
│ L1 输入：原始 HTML + caption + 上下文文本                  │
│ L1 任务：                                                 │
│   理解结构（合并行列、嵌套维度）                            │
│   识别表格类型                                             │
│   提取结构化数据                                           │
│   生成 text_rendering（忠实转写，不省略）                  │
│                                                          │
│ 输出：CleanTables[]                                       │
│   每个 CleanTable = {                                    │
│     table_id, table_type, caption, summary,              │
│     structured_data: { headers, rows, subgroups },       │
│     key_datapoints: [...],                               │
│     text_rendering                                       │
│   }                                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 0E: Merger（代码合并）                             │
│ ─────────────────────────────                            │
│                                                          │
│ 职责：把 0B/0C/0D 的产出机械合并                          │
│ 依赖：0B CleanTexts[] + 0C CleanImages[] + 0D CleanTables│
│       + 0A BlockIndex                                    │
│ 模型：无（纯代码）                                        │
│                                                          │
│ 逻辑：                                                    │
│   对每个 CleanText：                                      │
│     table_slots 位置 → 插入对应 CleanTable.text_rendering │
│     figure_slots 位置 → 插入对应 CleanImage.text_rendering│
│     用分隔标记包裹：                                       │
│       <<<TABLE: {table_id}>>>                            │
│       {text_rendering}                                   │
│       <<<END TABLE>>>                                    │
│                                                          │
│       <<<FIGURE: {image_id}>>>                           │
│       {text_rendering}                                   │
│       <<<END FIGURE>>>                                   │
│                                                          │
│   未被引用的 table/image → 作为独立 FusedChunk 附加        │
│                                                          │
│ 输出：FusedChunks[]                                       │
│   每个 FusedChunk = {                                    │
│     chunk_id, paper_id,                                  │
│     raw_text,                                            │
│     fused_text,                                          │
│     section_type, analytical_value, content_nature,      │
│     embedded_tables: [table_id, ...],                    │
│     embedded_figures: [image_id, ...],                   │
│     char_start, char_end                                 │
│   }                                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 并发编排                                                  │
│ ─────────                                                │
│                                                          │
│   0A（代码）                                              │
│    │                                                     │
│    ├──→ 0B（L1，全并行）  ─┐                             │
│    ├──→ 0C（OCR+L1，全并行）├──→ 0E（代码）               │
│    └──→ 0D（L1，全并行）  ─┘                             │
│                                                          │
│   0B/0C/0D 三通道同时启动                                 │
│   0E 等三通道全部完成                                     │
│                                                          │
│ ✅ 验证点 M0：                                            │
│   cleaned_text 中 LaTeX/拼写是否修正？                    │
│   CleanTable.text_rendering 是否包含全部数据？             │
│   CleanImage 对数据图是否正确读数？对非数据图是否跳过？     │
│   fused_text 中表格/图片是否在正确位置插入？                │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1A: L1 宽口径粗提取

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1A                                                 │
│                                                          │
│ 模块职责：从 FusedChunks 中提取所有可能的 claims           │
│ 依赖：Phase 0 的 FusedChunks[]                           │
│ 模型：L1                                                 │
│ 并发：全部 FusedChunks 并行，chunk 间零依赖               │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 输入：每个 FusedChunk 的                                  │
│   fused_text（含嵌入的表格/图片文字化数据）                 │
│   section_type, content_nature（上下文提示）               │
│                                                          │
│ L1 任务：                                                 │
│   提取所有事实性断言                                       │
│   包括正文中的断言                                         │
│   包括 <<<TABLE>>> 区域中读到的数据断言                    │
│   包括 <<<FIGURE>>> 区域中读到的数据断言                   │
│   宽口径：宁多勿漏                                        │
│                                                          │
│ 跳过条件：                                                │
│   analytical_value = "none" → 跳过                       │
│   其余全部处理                                             │
│                                                          │
│ 输出：RawClaims[]                                         │
│   每条 RawClaim = {                                      │
│     raw_claim_id, paper_id, source_chunk_id,             │
│     claim_text,                                          │
│     claim_type,                                          │
│     direction,                                           │
│     exact_quote,                                         │
│     drugs: [...],                                        │
│     outcomes: [...],                                     │
│     populations: [...],                                  │
│     statistics: [...],                                   │
│     strength,                                            │
│     significance,                                        │
│     data_source: text | table | figure | mixed           │
│   }                                                      │
│                                                          │
│ ✅ 验证点 M1a：                                           │
│   核心发现是否被提取？                                     │
│   表格/图片中的关键数据是否被提取？                         │
│   遗漏率 < 10%？                                          │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1B: Embedding + ANN Top10 聚类

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1B                                                 │
│                                                          │
│ 模块职责：聚类 + 覆盖度回查 + ANN 原文召回                │
│ 依赖：                                                    │
│   Phase 1A 的 RawClaims[]                                │
│   Phase 0 的 FusedChunks[] + CleanTables[] + CleanImages[]│
│ 模型：EMB + L1（二次提取用）                              │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 1B-Encoder: Embedding 编码                        │
│ ─────────────────────────────────                        │
│                                                          │
│ 编码对象（全部 batch 调用 EMB）：                          │
│                                                          │
│   Claim 向量:   每条 RawClaim.claim_text → embedding     │
│   Chunk 向量:   每个 FusedChunk.fused_text → embedding   │
│   Table 向量:   每个 CleanTable.text_rendering → embedding│
│   Image 向量:   每个 CleanImage.text_rendering → embedding│
│                 (仅 has_data=true)                        │
│                                                          │
│ 构建统一 ANN 索引：                                       │
│   Chunk 向量 + Table 向量 + Image 向量                    │
│   全部放入同一个索引                                       │
│   每个向量带标签：类型(chunk/table/image) + id + paper_id │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 1B-IntraCluster: 论文内聚类                       │
│ ──────────────────────────────────                       │
│                                                          │
│ 依赖：1B-Encoder                                         │
│                                                          │
│ 对每篇论文独立做聚类（论文间并行）：                        │
│   同论文的 RawClaim 向量 → 聚类                           │
│   sim > 0.85 → 归入同一簇                                │
│                                                          │
│ 目的：同一发现在不同章节重复表述 → 聚成一簇                 │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 1B-Coverage: 覆盖度分析 + 二次提取                 │
│ ──────────────────────────────────────────               │
│                                                          │
│ 依赖：1B-Encoder                                         │
│                                                          │
│ 对每个 FusedChunk：                                       │
│   max_sim = max(cos_sim(chunk_vec, all claim_vecs))      │
│   max_sim < 0.5 且 analytical_value != "none"            │
│   → 标记为 GapChunk                                     │
│                                                          │
│ GapChunks → L1 二次提取（全并行）                         │
│   L1 指令侧重：隐含断言、知识缺口、方法学限制              │
│   允许返回空                                               │
│                                                          │
│ 新 claims → 补入 RawClaims[]，重新编码补入 ANN 索引        │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 1B-CrossCluster: 跨论文聚类                       │
│ ──────────────────────────────────                       │
│                                                          │
│ 依赖：1B-IntraCluster + 1B-Coverage                      │
│                                                          │
│ 全部 RawClaims（含二次提取）→ 跨论文聚类                   │
│   sim > 0.90 → EQUIVALENT                                │
│   0.70 < sim ≤ 0.90 → SIMILAR                            │
│   sim ≤ 0.70 → 不同簇                                    │
│                                                          │
│ 产出 ClaimClusters[]                                     │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 1B-Recall: ANN Top10 原文召回                     │
│ ─────────────────────────────────────                    │
│                                                          │
│ 依赖：1B-CrossCluster + 1B-Encoder（ANN 索引）           │
│                                                          │
│ 对每个 ClaimCluster：                                     │
│                                                          │
│ (a) 计算簇中心向量 = 簇内 claim 向量均值                  │
│                                                          │
│ (b) 查 ANN 索引，取 Top10                                │
│     不设相似度阈值                                         │
│     直接取排名前 10 的结果                                 │
│     结果可能混合包含：                                     │
│       FusedChunk（文本段落）                               │
│       CleanTable（表格）                                  │
│       CleanImage（图片）                                  │
│                                                          │
│ (c) 定向补充召回                                           │
│     如果簇内某条 claim 的 data_source = "table"           │
│     且对应 CleanTable 不在 Top10 中                       │
│     → 强制追加                                            │
│     data_source = "figure" 同理                          │
│     追加的不算在 Top10 内，是额外补充                      │
│                                                          │
│ 每个 ClaimCluster 的完整包：                               │
│   {                                                      │
│     cluster_id,                                          │
│     claims: [RawClaim, ...],                             │
│     ann_top10: [                                         │
│       { type: "chunk", id: ..., content: ... },          │
│       { type: "table", id: ..., content: ... },          │
│       { type: "image", id: ..., content: ... },          │
│       ...                                                │
│     ],                                                   │
│     forced_recalls: [...]  // 定向补充的                  │
│   }                                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 并发编排                                                  │
│ ─────────                                                │
│                                                          │
│   1B-Encoder（EMB batch）                                │
│    │                                                     │
│    ├──→ 1B-IntraCluster（并行）──┐                       │
│    └──→ 1B-Coverage（并行）──────┤                       │
│                                  ▼                       │
│                        1B-CrossCluster                   │
│                                  │                       │
│                                  ▼                       │
│                          1B-Recall                       │
│                                                          │
│ ✅ 验证点 M1b：                                           │
│   ANN Top10 是否包含与 claim 相关的原文？                  │
│   表格数据是否被正确召回？                                  │
│   覆盖度分析是否发现了真正的遗漏？                          │
│   聚类是否合理？                                           │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1C: L2 归并精炼

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1C                                                 │
│                                                          │
│ 模块职责：每个聚类 → L2 合并去重 + 交叉验证 + 精炼         │
│ 依赖：Phase 1B 的 ClaimClusters[]（含 ANN Top10 召回）    │
│ 模型：L2                                                 │
│ 并发：cluster 间并行，控制 L2 并发上限                     │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ L2 每次调用收到一个完整"证据包"：                           │
│                                                          │
│   簇内 claims:                                           │
│     所有 RawClaims（含 claim_text, exact_quote,           │
│     statistics, data_source 等）                         │
│                                                          │
│   ANN Top10 召回:                                        │
│     最相关的 10 个原文材料                                 │
│     可能是文本段落、表格、图片描述的混合                     │
│     L2 用这些做交叉验证                                   │
│                                                          │
│   定向补充召回:                                            │
│     claim 引用但 Top10 没覆盖的表格/图片                   │
│                                                          │
│ L2 任务（单次调用）：                                      │
│                                                          │
│ (a) 簇验证                                                │
│     claims 是否真的同义？不是 → 拆分                      │
│                                                          │
│ (b) 数据验证                                              │
│     用召回原文交叉核对 claim 中的数字                      │
│     纠正 L1 粗提时的数据错误                               │
│                                                          │
│ (c) 合并成 MergedClaim                                   │
│     综合所有版本，写出最精确完整的断言                      │
│     选最佳 exact_quote                                    │
│     统一 strength / significance / direction              │
│                                                          │
│ (d) Evidence 提取                                        │
│     从召回原文中提取 support/contradict/partial 证据       │
│     标注来源类型 + stance + strength                      │
│                                                          │
│ (e) Entity 识别                                          │
│     Drug / Drug_class / Outcome / Population              │
│     归一化                                                │
│                                                          │
│ 输出：                                                    │
│   MergedClaims[]                                         │
│   Evidences[]                                            │
│   Entities[]                                             │
│                                                          │
│ MergedClaim = {                                          │
│   merged_claim_id, claim_text, claim_type,               │
│   direction, strength, significance,                     │
│   exact_quote, drugs, outcomes, populations,             │
│   statistics, source_papers: [...],                      │
│   data_sources: [...],                                   │
│   l1_raw_claim_ids: [...],                               │
│   validation_notes: "L2 交叉核对备注"                    │
│ }                                                        │
│                                                          │
│ ✅ 验证点 M1c：                                           │
│   合并后 claim 数量是否合理（应显著少于 RawClaims）？       │
│   数据是否与原文一致？                                     │
│   是否有误合并？                                           │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 1D: L2 审核（新增环节）

```
┌──────────────────────────────────────────────────────────┐
│ Phase 1D: L2 审核                                        │
│                                                          │
│ 模块职责：                                                │
│   对每个 MergedClaim 进行独立审核                          │
│   重新召回原文做二次验证                                    │
│   提出具体改进意见                                         │
│   这是质量保证层，不是提取层                                │
│                                                          │
│ 依赖：                                                    │
│   Phase 1C 的 MergedClaims[] + Evidences[] + Entities[]  │
│   Phase 1B 的 ANN 索引（用于重新召回）                    │
│   Phase 0 的 FusedChunks[] + CleanTables[] + CleanImages[]│
│                                                          │
│ 模型：L2                                                 │
│ 并发：每个 MergedClaim 独立审核，可并行，控制 L2 并发       │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ Step 1D.1 重新 ANN 召回                                  │
│ ────────────────────────                                 │
│                                                          │
│ 对每个 MergedClaim：                                     │
│   用 MergedClaim.claim_text → embedding                  │
│   查 ANN 索引 → Top5                                    │
│   不设相似度阈值，直接取排名前 5                            │
│                                                          │
│ 为什么重新召回而不复用 Phase 1B 的 Top10？                 │
│                                                          │
│   Phase 1B 的 Top10 是基于簇中心向量召回的                 │
│   簇中心 = 多条 raw claims 的均值                         │
│   归并后 MergedClaim.claim_text 已经被 L2 精炼过           │
│   可能与簇中心有偏移                                       │
│   重新用精炼后的文本召回                                   │
│   得到的 Top5 更精准对应最终断言                            │
│                                                          │
│ 为什么是 Top5 不是 Top10？                                │
│   审核阶段不需要广覆盖                                     │
│   需要精准验证                                             │
│   Top5 足够做交叉核对                                     │
│   减少 L2 输入长度 → 降低成本 + 提高专注度                 │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ Step 1D.2 L2 审核调用                                    │
│ ──────────────────────                                   │
│                                                          │
│ L2 收到的输入：                                            │
│                                                          │
│   待审核的 MergedClaim:                                  │
│     完整字段                                               │
│                                                          │
│   该 claim 的 Evidences:                                 │
│     Phase 1C 提取的所有 evidence                          │
│                                                          │
│   ANN Top5 召回的原文:                                    │
│     5 个最相关的原文材料                                   │
│     混合 chunk/table/image                                │
│                                                          │
│   该 claim 关联的 Entities:                               │
│     Phase 1C 识别的实体                                   │
│                                                          │
│ L2 审核任务：                                              │
│                                                          │
│ (a) 事实准确性                                             │
│     claim_text 中的数据是否与原文一致？                    │
│     statistics 中的数值是否正确？                          │
│     是否有张冠李戴（A 论文的数据归到了 B 论文）？            │
│                                                          │
│ (b) 完整性                                                │
│     claim 是否遗漏了重要限定条件？                         │
│     原文说 "在 XX 人群中有效"                              │
│     但 claim 写成 "有效" 丢了限定 → 需要补充               │
│                                                          │
│ (c) 归类准确性                                             │
│     claim_type 是否正确？                                  │
│     direction 是否正确？                                   │
│     strength 是否合理？                                    │
│                                                          │
│ (d) Evidence 质量                                        │
│     evidence 是否真的支持 claim？                         │
│     stance 标注是否正确？                                  │
│     是否有遗漏的重要 evidence（在 Top5 中看到但没提取）？   │
│                                                          │
│ (e) Entity 准确性                                        │
│     drugs 是否正确识别和归一化？                            │
│     outcomes 是否正确？                                   │
│     populations 是否正确？                                 │
│                                                          │
│ L2 输出：                                                 │
│                                                          │
│   ReviewResult = {                                       │
│     merged_claim_id,                                     │
│     verdict: "pass" | "revise" | "reject",               │
│                                                          │
│     // 如果 pass：                                       │
│     final_claim: MergedClaim（原样通过）,                 │
│                                                          │
│     // 如果 revise：                                     │
│     revised_claim: { 修改后的字段 },                      │
│     revision_reasons: [                                  │
│       {                                                  │
│         field: "claim_text",                             │
│         issue: "具体问题描述",                            │
│         fix: "修改后的值",                                │
│         evidence: "修改依据（引用原文）"                   │
│       },                                                 │
│       ...                                                │
│     ],                                                   │
│     additional_evidences: [                               │
│       新发现的 evidence（Top5 中有但 Phase 1C 没提取的）   │
│     ],                                                   │
│                                                          │
│     // 如果 reject：                                     │
│     reject_reason: "为什么这不应该是一个 claim",           │
│     // 可能原因：                                         │
│     //   方法描述被误提为 claim                           │
│     //   定义性陈述被误提为 claim                          │
│     //   数据完全错误无法修正                              │
│   }                                                      │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ Step 1D.3 应用审核结果（代码）                            │
│ ──────────────────────────────                           │
│                                                          │
│ 遍历所有 ReviewResults：                                  │
│                                                          │
│   verdict = "pass"                                       │
│     → MergedClaim 原样进入 FinalClaims[]                 │
│                                                          │
│   verdict = "revise"                                     │
│     → 应用 revised_claim 的修改                          │
│     → 补入 additional_evidences                          │
│     → 修改后的 claim 进入 FinalClaims[]                  │
│     → revision_reasons 进入 ReviewNotes[]                │
│                                                          │
│   verdict = "reject"                                     │
│     → 不进入 FinalClaims[]                               │
│     → 记录 reject_reason 到 ReviewNotes[]                │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ Phase 1D 总产出：                                        │
│                                                          │
│ FinalClaims[]    审核通过或修正后的最终论点                 │
│ Evidences[]      审核补充后的最终证据（含新增的）           │
│ Entities[]       审核校正后的最终实体                      │
│ ReviewNotes[]    所有审核意见（pass/revise/reject 的记录）  │
│                                                          │
│ ReviewNote = {                                           │
│   merged_claim_id,                                       │
│   verdict,                                               │
│   revision_reasons: [...] | reject_reason,               │
│   reviewer_model: "L2",                                  │
│   review_timestamp                                       │
│ }                                                        │
│                                                          │
│ ✅ 验证点 M1d：                                           │
│   审核通过率是否合理？（预期 70-85% pass）                  │
│   revise 的修改是否有理有据？                              │
│   reject 的理由是否成立？                                  │
│   修正后的 claim 是否比修正前更准确？                      │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 2: 图构建 + 跨论文判定 + 置信度传播

```
┌──────────────────────────────────────────────────────────┐
│ Phase 2                                                  │
│                                                          │
│ 模块职责：跨论文关系判定 + 全局置信度计算                   │
│ 依赖：Phase 1D 的 FinalClaims[] + Evidences[] + Entities[]│
│ 模型：L2（跨论文判定用）                                  │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 2A: 建图                                          │
│ ────────────                                             │
│                                                          │
│ 节点：Paper / FinalClaim / Evidence / Entity              │
│                                                          │
│ 边：                                                      │
│   Paper ──CONTAINS──→ FinalClaim                         │
│   Evidence ──SUPPORTS(w)──→ FinalClaim                   │
│   Evidence ──CONTRADICTS(w)──→ FinalClaim                │
│   FinalClaim ──EQUIVALENT──→ FinalClaim（跨论文）        │
│   FinalClaim ──SIMILAR──→ FinalClaim（跨论文）           │
│   FinalClaim ──ABOUT──→ Entity                           │
│                                                          │
│ EQUIVALENT / SIMILAR 来自 Phase 1B 聚类                  │
│ evidence 边权重 w 由 L2 在 Phase 1C 标注的 strength 决定  │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 2B: L2 跨论文关系精判                             │
│ ────────────────────────────                             │
│                                                          │
│ 对每条 SIMILAR 边的 Claim 对 → L2 判定：                  │
│   AGREE / CONTRADICT / REFINE / INDEPENDENT              │
│                                                          │
│ EQUIVALENT 边 → 默认 AGREE，不需要 L2                    │
│ claim 对之间并行                                          │
│                                                          │
│ ═══════════════════════════════════════════════════════   │
│                                                          │
│ 子模块 2C: 置信度传播                                    │
│ ──────────────────                                       │
│                                                          │
│ 初始化：                                                  │
│   每个 FinalClaim 的 local_score：                       │
│     基于其 evidence 的 stance 和 strength 加权             │
│   confidence_0 = sigmoid(local_score)                    │
│                                                          │
│ 迭代（纯数学，无 LLM）：                                  │
│   考虑跨论文 AGREE / CONTRADICT / REFINE 边              │
│   阻尼收敛                                                │
│   max 30 轮或 max|delta| < 0.001                        │
│                                                          │
│ 产出：每个 FinalClaim 的 global_confidence               │
│                                                          │
│ ✅ 验证点 M2：                                            │
│   高置信度 claim 是否确实有充分证据？                      │
│   低置信度 claim 是否确实证据不足或有争议？                 │
│   跨论文矛盾是否被正确检测？                               │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Phase 3: 聚合输出

```
┌──────────────────────────────────────────────────────────┐
│ Phase 3                                                  │
│                                                          │
│ 模块职责：生成人可读的分析结果                              │
│ 依赖：Phase 2 的图 + 置信度                               │
│                                                          │
│ 子模块 3A: Claim 聚类                                    │
│   按 EQUIVALENT + AGREE 边做连通分量                     │
│   每个连通分量 = 一个论点簇                               │
│                                                          │
│ 子模块 3B: 簇详情                                        │
│   每个簇的代表性断言                                       │
│   全局置信度                                               │
│   by_paper 分论文详情                                     │
│   cross_paper_stats                                      │
│                                                          │
│ 子模块 3C: 横向对比矩阵                                  │
│   论文 × 论点簇 的支持/矛盾/未涉及矩阵                    │
│                                                          │
│ 子模块 3D: 争议报告                                      │
│   CONTRADICT 边形成的争议簇                               │
│   正反双方的 evidence                                     │
│   可能的原因分析                                          │
│                                                          │
│ 子模块 3E: 审核报告                                      │
│   Phase 1D 的 ReviewNotes[] 汇总                         │
│   修正了什么、拒绝了什么、为什么                           │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## 模块依赖总览

```
0A ─────┬──→ 0B ──┐
        ├──→ 0C ──┼──→ 0E ──→ 1A ──→ 1B-Enc ──┬──→ 1B-Intra ──┐
        └──→ 0D ──┘                             ├──→ 1B-Cover ──┤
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
                                                         1D-Recall
                                                                │
                                                                ▼
                                                         1D-Review
                                                                │
                                                                ▼
                                                         1D-Apply
                                                                │
                                                                ▼
                                                      2A → 2B → 2C
                                                                │
                                                                ▼
                                                    3A → 3B/3C/3D/3E
```

---

## 文件树

```
paper-claim-extraction/
│
├── README.md
├── config/
│   ├── models.json                  # L1/L2/OCR/EMB 模型配置和 API 密钥
│   ├── thresholds.json              # 聚类阈值、ANN Top-K 参数等
│   └── concurrency.json             # 各模型并发上限、限速策略
│
├── data/
│   ├── input/                       # 原始输入
│   │   ├── paper_001/
│   │   │   ├── full.md
│   │   │   └── images/
│   │   │       ├── d79e9d11...jpg
│   │   │       └── ...
│   │   ├── paper_002/
│   │   │   ├── full.md
│   │   │   └── images/
│   │   └── ...
│   │
│   └── runs/                        # 每次运行的产出
│       └── {run_id}/
│           ├── run_manifest.json    # 运行元数据（时间、配置、状态）
│           │
│           ├── phase0/
│           │   ├── papers/
│           │   │   ├── {paper_id}/
│           │   │   │   ├── text_blocks.json       # 0A 产出
│           │   │   │   ├── raw_tables.json         # 0A 产出
│           │   │   │   ├── raw_images.json          # 0A 产出
│           │   │   │   ├── block_index.json         # 0A 产出
│           │   │   │   ├── clean_texts.json         # 0B 产出
│           │   │   │   ├── clean_images.json        # 0C 产出
│           │   │   │   ├── clean_tables.json        # 0D 产出
│           │   │   │   └── fused_chunks.json        # 0E 产出
│           │   │   └── ...
│           │   └── phase0_summary.json              # 全局统计
│           │
│           ├── phase1a/
│           │   ├── papers/
│           │   │   ├── {paper_id}/
│           │   │   │   └── raw_claims.json          # L1 粗提取
│           │   │   └── ...
│           │   ├── all_raw_claims.json               # 合并后的全量 raw claims
│           │   └── phase1a_summary.json
│           │
│           ├── phase1b/
│           │   ├── embeddings/
│           │   │   ├── claim_vectors.npy             # claim 向量矩阵
│           │   │   ├── chunk_vectors.npy             # chunk 向量矩阵
│           │   │   ├── table_vectors.npy             # table 向量矩阵
│           │   │   ├── image_vectors.npy             # image 向量矩阵
│           │   │   └── ann_index.bin                 # 统一 ANN 索引
│           │   ├── intra_clusters/
│           │   │   ├── {paper_id}_clusters.json      # 论文内聚类结果
│           │   │   └── ...
│           │   ├── coverage/
│           │   │   ├── coverage_report.json          # 覆盖度分析
│           │   │   ├── gap_chunks.json               # GapChunk 列表
│           │   │   └── supplement_claims.json        # 二次提取新增
│           │   ├── cross_clusters.json               # 跨论文聚类结果
│           │   ├── cluster_recalls/
│           │   │   ├── cluster_{id}_recall.json      # 每簇的 ANN Top10
│           │   │   └── ...
│           │   └── phase1b_summary.json
│           │
│           ├── phase1c/
│           │   ├── merged_claims.json                # L2 归并后的 claims
│           │   ├── evidences.json                    # L2 提取的 evidences
│           │   ├── entities.json                     # L2 识别的 entities
│           │   └── phase1c_summary.json
│           │
│           ├── phase1d/
│           │   ├── review_recalls/
│           │   │   ├── claim_{id}_top5.json          # 每个 claim 的审核召回
│           │   │   └── ...
│           │   ├── review_results.json               # L2 审核结果
│           │   ├── final_claims.json                 # 审核后的最终 claims
│           │   ├── final_evidences.json              # 审核补充后的最终 evidences
│           │   ├── final_entities.json               # 审核校正后的最终 entities
│           │   ├── review_notes.json                 # 审核意见汇总
│           │   └── phase1d_summary.json
│           │
│           ├── phase2/
│           │   ├── graph/
│           │   │   ├── nodes.json                   # 图节点
│           │   │   ├── edges.json                   # 图边
│           │   │   └── graph.graphml                # 可导出的图格式
│           │   ├── cross_paper_relations.json        # L2 跨论文关系精判
│           │   ├── confidence_scores.json            # 置信度传播结果
│           │   ├── propagation_log.json              # 迭代收敛日志
│           │   └── phase2_summary.json
│           │
│           └── phase3/
│               ├── claim_clusters.json              # 论点簇
│               ├── cluster_details/
│               │   ├── cluster_{id}_detail.json     # 每个簇的完整详情
│               │   └── ...
│               ├── comparison_matrix.json           # 横向对比矩阵
│               ├── controversy_report.json          # 争议报告
│               ├── review_report.json               # 审核报告汇总
│               ├── final_output.json                # 最终聚合输出
│               └── phase3_summary.json
│
├── src/
│   ├── orchestrator/                # 总编排
│   │   ├── runner.py               # 主入口，驱动全流程
│   │   ├── dag.py                  # DAG 依赖调度
│   │   └── concurrency.py         # 并发控制器
│   │
│   ├── phase0/                      # Phase 0 各子模块
│   │   ├── __init__.py
│   │   ├── splitter.py             # 0A: 物理预切
│   │   ├── text_cleaner.py         # 0B: L1 文本清洗
│   │   ├── image_processor.py      # 0C: OCR→L1 图片处理
│   │   ├── table_processor.py      # 0D: L1 表格处理
│   │   └── merger.py               # 0E: 代码机械合并
│   │
│   ├── phase1a/                     # Phase 1A
│   │   ├── __init__.py
│   │   └── claim_extractor.py      # L1 宽口径粗提取
│   │
│   ├── phase1b/                     # Phase 1B 各子模块
│   │   ├── __init__.py
│   │   ├── encoder.py              # EMB 编码 + ANN 索引构建
│   │   ├── intra_cluster.py        # 论文内聚类
│   │   ├── coverage.py             # 覆盖度分析 + 二次提取
│   │   ├── cross_cluster.py        # 跨论文聚类
│   │   └── recall.py               # ANN Top10 原文召回
│   │
│   ├── phase1c/                     # Phase 1C
│   │   ├── __init__.py
│   │   └── merger.py               # L2 归并精炼
│   │
│   ├── phase1d/                     # Phase 1D
│   │   ├── __init__.py
│   │   ├── review_recall.py        # ANN Top5 重新召回
│   │   ├── reviewer.py             # L2 审核
│   │   └── applicator.py           # 应用审核结果
│   │
│   ├── phase2/                      # Phase 2
│   │   ├── __init__.py
│   │   ├── graph_builder.py        # 建图
│   │   ├── cross_paper_judge.py    # L2 跨论文关系判定
│   │   └── propagation.py          # 置信度传播
│   │
│   ├── phase3/                      # Phase 3
│   │   ├── __init__.py
│   │   ├── cluster_builder.py      # 论点簇构建
│   │   ├── matrix_builder.py       # 横向对比矩阵
│   │   ├── controversy.py          # 争议报告
│   │   ├── review_report.py        # 审核报告
│   │   └── aggregator.py           # 最终聚合
│   │
│   ├── llm/                         # LLM 调用层（解耦）
│   │   ├── __init__.py
│   │   ├── client.py               # 统一 LLM 客户端
│   │   ├── l1.py                   # L1 专用调用封装
│   │   ├── l2.py                   # L2 专用调用封装
│   │   ├── ocr.py                  # OCR 专用调用封装
│   │   ├── embedder.py             # EMB 调用封装
│   │   ├── rate_limiter.py         # 限速器
│   │   └── retry.py               # 重试策略
│   │
│   ├── ann/                         # ANN 索引层（解耦）
│   │   ├── __init__.py
│   │   ├── index_builder.py        # 构建索引
│   │   └── searcher.py             # 查询 Top-K
│   │
│   ├── models/                      # 数据模型定义
│   │   ├── __init__.py
│   │   ├── phase0.py               # TextBlock, CleanText, CleanTable, 
│   │   │                           #   CleanImage, FusedChunk
│   │   ├── phase1.py               # RawClaim, ClaimCluster, MergedClaim,
│   │   │                           #   FinalClaim, Evidence, Entity
│   │   ├── phase1d.py              # ReviewResult, ReviewNote
│   │   ├── phase2.py               # GraphNode, GraphEdge, ConfidenceScore
│   │   └── phase3.py               # ClusterDetail, ComparisonMatrix,
│   │                               #   ControversyReport
│   │
│   └── utils/                       # 通用工具
│       ├── __init__.py
│       ├── io.py                   # 文件读写
│       ├── logging.py              # 日志
│       └── validation.py           # 数据校验
│
├── prompts/                         # 所有 prompt 模板（与代码分离）
│   ├── phase0/
│   │   ├── text_clean.md           # 0B: 文本清洗 prompt
│   │   ├── ocr_read.md             # 0C-B1: OCR 读图 prompt
│   │   ├── ocr_clean.md            # 0C-B2: OCR 清洗 prompt
│   │   └── table_understand.md     # 0D: 表格理解 prompt
│   ├── phase1a/
│   │   └── extract_claims.md       # 1A: 粗提取 prompt
│   ├── phase1b/
│   │   └── re_extract.md           # 1B: 二次提取 prompt
│   ├── phase1c/
│   │   └── merge_refine.md         # 1C: 归并精炼 prompt
│   ├── phase1d/
│   │   └── review.md              # 1D: 审核 prompt
│   └── phase2/
│       └── cross_paper_judge.md    # 2B: 跨论文判定 prompt
│
└── tests/
    ├── test_phase0/
    │   ├── test_splitter.py
    │   ├── test_text_cleaner.py
    │   ├── test_image_processor.py
    │   ├── test_table_processor.py
    │   └── test_merger.py
    ├── test_phase1a/
    │   └── test_claim_extractor.py
    ├── test_phase1b/
    │   ├── test_encoder.py
    │   ├── test_clustering.py
    │   ├── test_coverage.py
    │   └── test_recall.py
    ├── test_phase1c/
    │   └── test_merger.py
    ├── test_phase1d/
    │   └── test_reviewer.py
    ├── test_phase2/
    │   ├── test_graph.py
    │   └── test_propagation.py
    └── test_phase3/
        └── test_aggregator.py
```