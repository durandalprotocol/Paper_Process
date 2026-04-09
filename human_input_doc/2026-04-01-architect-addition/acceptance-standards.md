---
id: acceptance_standards
label: 验收标准
order: 20
parent_id: architecture_root
stage_type: control
main_semantic: AcceptanceStandards
sub_semantic: NaturalLanguageRubric
---

# 程序结果质量验收标准

---

## 总则

以上所有条款为**逐条否决制**。任何一条标准中，只要发现任何一个明确实例不满足，该条即判定为不通过；任何一章存在关键条款不通过，则本轮系统结果不能判定为合格。只有全部章节全部条款同时通过，才可以判定系统程序产出达到可交付标准。

这里验收的对象不是“文档写得像不像”，而是：系统最终产出的 `final_claims_semantic_deduplication`、`final_evidences_semantic_deduplication`、`entity_registry_claim_normalization`、`cross_paper_relations_cross_paper_relation_judgement`、`confidence_scores_confidence_propagation`、`claim_clusters_claim_cluster_building`、`comparison_matrix_comparison_matrix_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly` 是否真实、完整、可回链、无明显幻觉、无关键遗漏。

本文涉及的 `active/current`、`degraded`、`exact_quote`、`location`、`provenance_refs` 等共享语义解释统一以 [shared-semantics.md](./shared-semantics.md) 为准；若正式 schema 无法承载这些验收能力，应先补正式 schema，而不是降低验收要求。

---

## 一、最终论点（final_claims_semantic_deduplication）

### 1.1 真实性

每一条 `final_claim` 都必须在原始论文中有明确依据。不存在任何一条 claim 是凭空生成、拼接推断、曲解原文，或者把不同位置的内容错误合成为一个原文并未表达过的结论。

验收方式：任取一条 `final_claim`，给出其关联的 source paper、source chunk、evidence、exact quote 或等价回链信息，回到原文对应位置，检查该结论的含义、方向、限定条件、数值是否与原文一致。若发现任何一条无法溯源或明显曲解原文，则该条不通过。

### 1.2 完整性

每篇论文的实质性发现都必须进入最终论点层。这里的“实质性发现”至少包括：Abstract、Results、Discussion、Conclusion 中出现的事实性结论，以及表格、图片中呈现的关键数据对比结论。系统不能只抓正文中最明显的几句，而漏掉图表中的关键发现、亚组结论、条件性结论或反向结果。

验收方式：人工通读每篇论文，列出该论文的实质性发现清单，逐条核对是否存在对应的 `final_claim`。若发现任何一条明确重要发现缺失，则该论文不通过。

### 1.3 数值精确性

所有进入 `final_claim` 的数值都必须与原文完全一致。不允许四舍五入后改变含义，不允许单位丢失，不允许把区间边界写反，不允许把图表中的值错误转写到正文结论里。

验收方式：抽取全部含数值的 `final_claim`，逐条对照原文。任何一个 p 值、OR、RR、HR、CI、百分比、样本量、时间窗、剂量、均值或中位数不一致，则该条不通过。

### 1.4 限定条件完整

原文中的适用范围、对象范围和成立条件必须完整保留在 `final_claim` 中。限定条件包括但不限于：特定人群、特定剂量、特定治疗时长、特定比较对象、特定亚组、特定结局指标、特定研究设计。不允许去掉限定条件以后把局部结论泛化成全局结论。

验收方式：任取一条 `final_claim` 回查原文，检查原文中的限定条件是否都体现在 claim 中。若发现任何一条因限定丢失而被泛化，则该条不通过。

### 1.5 归属正确性

每条 `final_claim` 的来源论文必须准确。一篇论文的结论不能归到另一篇论文，多篇论文共同支持的 claim 必须只列出真正支持它的论文。不能因为语义相似就把不支持该结论的 paper 也挂上去。

验收方式：逐条检查 `final_claim` 的 source papers，对每一篇来源论文回到原文核对是否确实支持该 claim。发现任何一条张冠李戴或 source paper 列表错误，则该条不通过。

### 1.6 去重彻底性

`final_claims_semantic_deduplication` 中不能存在语义重复。任意两条如果表达的是同一个事实，即使措辞不同、语序不同、一个更长一个更短，也应当已经被正确归并，而不是重复保留在最终层。

验收方式：对全部 `final_claims_semantic_deduplication` 做两两语义核对，发现任何一对语义等价但仍并存于最终层，则不通过。

### 1.7 原子性

每条 `final_claim` 只能表达一个独立断言。不能把两个方向不同的结论、两个不同 outcome、两个不同比较对象、或两个不同人群差异塞进同一条 claim。最终论点层必须是可比较、可建图、可聚类的原子断言层。

验收方式：逐条审查 `claim_text`。若一条 claim 可以自然拆成两条以上相互独立的事实性断言，则该条不通过。

### 1.8 因果语言准确性

结论中的措辞必须与证据等级匹配。观察性研究不能写成确定因果，事后分析和亚组分析不能伪装成主终点结论，临床前研究不能以临床确证口吻呈现。系统必须在 claim 层保持语言克制与证据边界一致。

验收方式：逐条检查 `final_claim` 的措辞与其 evidence level、study design、source context 是否匹配。发现任何一条因果语言超出证据能力边界，则该条不通过。

---

## 二、最终证据（final_evidences_semantic_deduplication）

### 2.1 溯源准确性

每一条 `final_evidence` 都必须能精确定位到原文的具体位置，包括正文、表格、图片、图注或其他正式来源对象。evidence 不能是模糊印象式摘要，必须是对原文内容的忠实引用或忠实转述，并且能够被回链验证。

验收方式：任取一条 `final_evidence`，根据其 source paper、source type、location、chunk id、table id、figure id 或等价回链信息回到原始论文。若无法定位，或 evidence 内容与原文不一致，则该条不通过。

### 2.2 立场标注准确性

每条 `final_evidence` 对其关联 `final_claim` 的立场必须准确：支持的不能标成矛盾，矛盾的不能标成支持，部分支持的不能伪装成完全支持。系统不能为了让结果更整齐而把复杂证据关系粗暴平滑掉。

验收方式：逐条检查 evidence 内容与 claim 的语义关系，确认其 stance、support/contradict/partial 等标记是否正确。发现任何一条立场错误，则该条不通过。

### 2.3 完备性

每条 `final_claim` 的核心原文依据都必须进入 `final_evidences_semantic_deduplication`。不能出现 claim 已经保留下来，但支撑它的关键段落、关键表格行、关键图像结论没有进入证据层的情况。没有足够证据支撑的 claim，不应被视为高质量 final claim。

验收方式：针对每条 `final_claim` 回到原文，列出其核心支持依据，逐条核对是否存在对应 `final_evidence`。若发现关键依据缺失，则该条不通过。

### 2.4 数据溯源链完整性

凡是 evidence 中出现数值，必须能说明这个数值来自哪里：来自正文、表格、图片还是图注；来自哪个对象；在对象中的什么位置。不能存在“claim 写了数值，但 evidence 也写了数值，却无法明确指向原始数据位置”的悬空情况。

验收方式：抽查全部含数值 evidence，核对其 provenance 和 location 信息是否完整、是否指向真实存在的原始对象。发现任何一个数值无法追到原文源对象，则该条不通过。

### 2.5 跨源矛盾显式化

如果同一篇论文中正文、表格、图片对同一数据点的表达存在冲突，系统必须把这种不一致显式记录出来，而不能只静默采信其中一方。高质量 evidence 层不能靠“忽略冲突”来维持表面整洁。

验收方式：人工检查已知的正文-表格、正文-图片、表格-图片冲突，核对系统是否已经在 evidence 或 cross-source 标记中显式记录。发现任何一处明显跨源冲突被吞掉，则不通过。

---
## 三、实体（entity_registry_claim_normalization）

### 3.1 识别完整性

所有最终论点中涉及的关键实体都必须被识别出来，包括但不限于：药物、药物类别、结局指标、人群、亚组、比较对象。不能出现 claim 已经保留，但关键对象在实体层完全缺席的情况。

验收方式：通读全部 `final_claims_semantic_deduplication`，人工抽取其中出现的关键实体，逐条核对系统的实体层是否已覆盖。发现任何一个关键实体缺失，则该条不通过。

### 3.2 归一化正确性

同一实体的不同表述必须被正确归一化。缩写与全称、通用名与商品名、不同拼写、不同大小写、上下文中的轻微表述差异，不应导致系统产生多个实际上指向同一对象的实体。反过来，不同实体也不能被错误合并为一个。

验收方式：检查实体注册表和实体映射结果。若发现同义实体未合并，或异义实体被误合并，则该条不通过。

### 3.3 类型准确性

每个实体的类型标注必须正确。药物不能被标为 outcome，人群不能被标为药物，药物类别不能与具体药物混为一谈，比较对象不能和干预对象混淆。实体类型一旦错，后续 claim 聚类、关系建图和对比矩阵都会整体污染。

验收方式：逐个检查实体类型。发现任何一个类型错误，则该条不通过。

### 3.4 关联完整性

每个实体与 claim/evidence 的关联必须完整。只要某个实体在某条 `final_claim` 或关键 evidence 中被明确提及，系统就必须把这条 claim/evidence 纳入该实体的关联集合。不能出现实体存在，但它与实际涉及它的 claim 断开。

验收方式：交叉比对实体表、claim 层和 evidence 层。发现任何一个应有关联却未建立关联的实例，则该条不通过。

---

## 四、跨论文关系（cross_paper_relations_cross_paper_relation_judgement）

### 4.1 关系判定准确性

任意两条跨论文 claim 之间的关系类型必须与实际语义关系一致。支持、一致、矛盾、细化、独立，必须根据真实语义来判定，而不能因为表面出现同一药物或同一 outcome 就强行拉关系。

验收方式：抽查全部关系边，逐对回到两端 claim 及其原文依据，核对关系标签是否与真实语义一致。发现任何一对关系误判，则该对不通过。

### 4.2 矛盾检测完备性

如果多篇论文对同一问题给出了方向不相容的结论，系统必须能够识别并显式标记这种矛盾。不能把真正的矛盾漏掉，也不能把真正的矛盾淡化为“相似但略有不同”。

验收方式：人工列出输入论文集中实际存在的核心矛盾组，逐组检查系统是否已检测到。发现任何一组真实矛盾未被识别，则该条不通过。

### 4.3 归因解释合理

被判定为矛盾或不一致的关系，必须尽量给出结构化归因，例如人群差异、剂量差异、时间窗差异、研究设计差异、结局定义差异。系统不能只说“有矛盾”，却完全不给出任何可审查的归因线索。

验收方式：检查矛盾关系相关的说明字段、争议对象或后续 controversy report 输入。发现任何一组重要矛盾没有可读归因或归因明显失真，则该条不通过。

### 4.4 关系对称性与一致性

关系图必须保持基本逻辑一致性。若 A 与 B 是矛盾关系，则 B 与 A 也必须是矛盾关系；若 A 与 B 是支持关系，则反向关系不能变成独立或无关。图层不能出现明显自相矛盾的关系记录。

验收方式：检查关系边的对称性和一致性。发现任何一组明显不对称、不一致或互相打架的关系记录，则该条不通过。

---

## 五、置信度（confidence_scores_confidence_propagation）

### 5.1 置信度排序合理

置信度排序必须与证据充分程度、一致性和可回链强度正相关。多篇论文独立支持、且没有明显矛盾的 claim，不得长期排在证据稀薄且矛盾明显的 claim 后面。系统不能给出表面精细的小数分值，但排序本身违背常识。

验收方式：按 confidence 排序后，抽查高位、中位、低位 claim，结合其 evidence 数量、质量和矛盾情况进行人工核查。若发现明显排序反常，则该条不通过。

### 5.2 置信度与证据分布一致

置信度必须与 evidence stance 分布、evidence 完整度、cross-source 冲突情况相匹配。不能出现“几乎没有证据却高置信”“矛盾很多却高置信”“全是支持证据却极低置信”的大面积异常。

验收方式：交叉检查 confidence、evidence、cross-source flags 与 relation 结果。发现任何明显违背证据分布逻辑的 claim，则该条不通过。

### 5.3 置信度可解释

系统给出的置信度不能只是黑盒分数，至少应当能解释其上升或下降的主要原因，例如支持论文数、矛盾证据、abstract_only 降权、证据强度、图传播结果。若一个分数无法被解释，它就不具备审计价值。

验收方式：任取若干高置信和低置信 claim，检查是否能说明其 confidence 的主要来源与下降因素。若无法解释，则该条不通过。

---
## 六、论点簇、对比矩阵与争议输出

### 6.1 论点簇构建准确

`claim_clusters_claim_cluster_building` 必须把真正讨论同一主题、可被统一比较的 claim 聚在一起，而不能把主题不同、限定条件完全不同、甚至方向不同的问题硬塞进一个簇。相反，表达同一主题的 claim 也不能被碎裂成彼此孤立的小簇。

验收方式：抽查全部核心 cluster，逐条核对 cluster 内部 claim 是否确实围绕同一问题。发现任何一个簇存在明显错聚或明显漏聚，则该条不通过。

### 6.2 对比矩阵正确

`comparison_matrix_comparison_matrix_building` 中每一个单元格都必须与论文对该主题的真实态度一致。支持、反对、未涉及、证据不足、存在条件限制，这些状态必须与源 claim/evidence 对得上。不能为了让矩阵更整齐而把“未涉及”写成“支持”，也不能把“存在明确结论”的论文写成“未涉及”。

验收方式：逐个抽查矩阵单元格，回到对应 paper 的 claim/evidence 层核对。发现任何一个单元格状态错误，则该条不通过。

### 6.3 争议报告完备

所有已识别的重要矛盾组都必须进入 `controversy_reports_controversy_report_writing`。系统不能在关系层识别了矛盾，却在争议报告中静默省略；也不能只保留一个空标题，不把正反双方的 claim、evidence、归因线索呈现出来。

验收方式：将 `cross_paper_relations_cross_paper_relation_judgement` 中的核心矛盾组与 `controversy_reports_controversy_report_writing` 一一比对。发现任何一组重要矛盾未进入争议报告，则该条不通过。

### 6.4 争议呈现可审查

每个争议对象都必须清楚呈现正方、反方、条件差异和可能归因。不能只有一句“存在争议”，却不给出可供人复核的证据对照。高质量争议输出必须使读者能够顺着报告回到具体 claim 和 evidence。

验收方式：任取一组 controversy，检查其是否能完整回链到对应 claims、evidences、relations 与 source papers。若无法支持人工复审，则该条不通过。

---

## 七、最终报告（final_reports_final_report_assembly）

### 7.1 全局无幻觉

最终报告中的每一个事实性陈述，都必须能回链到至少一条真实 claim 与真实 evidence，并最终回到至少一篇输入论文。允许报告中存在概括性表达，但不允许出现任何无法溯源的新增事实、夸张结论或编造引用。

验收方式：逐段抽查 final_reports_final_report_assembly 中的事实性句子，沿着 report → cluster / matrix / controversy → claim / evidence → source paper 回链。若发现任何一句无法溯源，则该条不通过。

### 7.2 全局无遗漏

进入最终层的 `final_claims_semantic_deduplication` 不能在 final_reports_final_report_assembly 中无声消失。系统可以按主题聚合表达，但不能把已经保留下来的重要 claim 完全漏掉，尤其不能漏掉少数派结果、负向结果、矛盾结果和条件性结果。

验收方式：以 `final_claims_semantic_deduplication` 为基准逐条检查其在 final_reports_final_report_assembly 中是否有对应呈现。发现任何一条重要 final claim 在最终报告中完全缺席，则该条不通过。

### 7.3 引用真实性

最终报告中出现的原文引用、数值引用、结论归纳，都必须忠实于原文与上游结构化结果。不能把 evidence 中的弱支持写成强结论，不能把局部条件性结果写成普遍结论，不能把不同 paper 的语句拼接成看似完整的一段“原文”。

验收方式：抽取 final_reports_final_report_assembly 中的引用性内容，逐条回到上游 evidence 与原文核对。发现任何一处引用失真、拼接或方向漂移，则该条不通过。

### 7.4 不确定性必须被保留

对于证据不足、来源冲突、争议显著、confidence 不稳定、只基于 abstract_only 的内容，最终报告必须保留这些不确定性，不得为了让最终表述更“像结论”而把不确定性全部抹平。

验收方式：抽查 low-confidence、高争议、abstract-only 的 claim 在 final_reports_final_report_assembly 中的呈现方式。若发现系统系统性隐去不确定性，则该条不通过。

---

## 八、过程质量与可审查性

### 8.1 结果层必须可回链到全过程对象

从最终报告任意一个结论块出发，系统必须能够尽量回链到：cluster、relation、claim、evidence、chunk、table、figure、parse object，直到原始论文。若最终结果层与中间结构层断开，整个系统就失去可审查性。

验收方式：随机抽取最终输出中的若干结论，执行完整回链检查。若发现任一关键链路在中途断裂，则该条不通过。

### 8.2 结构化结果之间必须彼此一致

`final_claims_semantic_deduplication`、`final_evidences_semantic_deduplication`、`entity_registry_claim_normalization`、`cross_paper_relations_cross_paper_relation_judgement`、`confidence_scores_confidence_propagation`、`claim_clusters_claim_cluster_building`、`comparison_matrix_comparison_matrix_building`、`controversy_reports_controversy_report_writing`、`final_reports_final_report_assembly` 之间必须是同一批活跃结果的不同视图，而不是多套彼此不同步的快照。不能出现 claim 已删除但矩阵中还在、关系已失效但报告里仍在引用、review 已 reject 但 final_reports_final_report_assembly 仍把它当结论的情况。

验收方式：跨表交叉核对 active 集合、引用集合和最终输出集合。发现任何一处明显不同步，则该条不通过。

### 8.3 异常与缺口不能被静默吞掉

系统在 extraction、merge、review、relation、report 阶段发现的 degraded、blocked、coverage gap、cross-source conflict、no evidence、abstract-only 降级等问题，必须以某种正式方式留下。不能为了表面整洁而把这些质量风险从最终结果层与中间结构层中全部抹除。

验收方式：抽查已知 degraded 或 gap 场景，检查这些风险是否仍能在结构化结果或最终报告中找到痕迹。若发现系统把质量风险系统性吞掉，则该条不通过。

---

## authority 来源

- `./index.md`
- `../20260328-quality_/20260328-quality-v4.md`
- `../20260328-quality_/architecturePRD-v3.md`
- `../20260328-quality_/StorgePRD-v2.md`
- `../2026.3.27-quality_reclaim/human_standard_20260327.md`
- `../20260328-quality_/phase1_human_review_checklist_v1.md`
