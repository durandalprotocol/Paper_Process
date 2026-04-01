---
id: PaperIntake_paper_retrieval
label: 论文检索与 canonical 化
order: 101
parent_id: PaperIntake
stage_type: module
main_semantic: PaperIntake
sub_semantic: PaperRetrieval
inputs:
  - retrieval_request
outputs:
  - papers
  - run_paper_links
---

# PaperIntake + PaperRetrieval

## 模块定位

`PaperRetrieval` 把用户问题转成正式候选论文集合。它的目标不是“搜到一些 PMID 就结束”，而是：

- 构建稳定 query
- 获取 PubMed 候选集
- 提取 PMID / PMCID / DOI / title 等标识
- 归一成稳定 `canonical_key`
- 建立可跨 run 复用的 `papers` 主记录
- 建立本轮 run 的 `run_paper_links`

引用关系统一写成语义名 + md 链接：
- 下游模块：`PaperIntake + ContentAcquisition` → [PaperIntake-content-acquisition.md](./PaperIntake-content-acquisition.md)

## 执行者 / 并发

- 类型：纯代码 + 外部 API 调用
- 主入口：PubMed search / summary / abstract API
- 并发：query 级串行，paper 级可并行落库

## 上游依赖

- `RetrievalRequest { run_id, question, keywords[], filters }`
- PubMed provider 连通性

## 输入对象

```text
RetrievalRequest
  { run_id, question, keywords[], filters }
```

## 核心任务

1. 把 `question + keywords + publication_year_range` 组装成稳定 PubMed query
2. 调用 PubMed search 拿到 `pmid` 候选列表
3. 调用 PubMed summary / abstract 补齐 metadata
4. 从 `articleids` 中提取 `doi`、`pmcid`
5. 生成 `canonical_key` 与 `dedup_hash`
6. upsert `papers`
7. upsert `run_paper_links`
8. 为后续内容获取阶段补齐 `source_basis=abstract_only` 的默认初始状态

## 输出对象

### Papers[]

```text
{ paper_id, pmid, pmcid, doi, title, abstract, journal,
  publication_date, canonical_key, dedup_hash, metadata_status }
```

### RunPaperLinks[]

```text
{ run_id, paper_id, source, source_id, retrieval_rank,
  selection_status, source_basis, content_status,
  parse_status, extraction_status, score_snapshot,
  asset_reuse_status }
```

## 数据流

```text
RetrievalRequest
  -> query build
  -> PubMed id list
  -> PubMed summaries / abstracts
  -> canonical key resolve
  -> papers
  -> run_paper_links
```

## 数据库写入

### 主表
- `papers`
- `run_paper_links`

### papers 细化
```text
papers
  paper_id UUID PK
  pmid TEXT NULL
  pmcid TEXT NULL
  doi TEXT NULL
  title TEXT NOT NULL
  abstract TEXT NULL
  journal TEXT NULL
  publication_date TEXT NULL
  canonical_key TEXT UNIQUE NOT NULL
  dedup_hash TEXT NULL
  metadata_status TEXT NOT NULL
  created_at TIMESTAMPTZ
  updated_at TIMESTAMPTZ
```

### run_paper_links 细化
```text
run_paper_links
  id UUID PK
  run_id UUID FK -> runs
  paper_id UUID FK -> papers
  source TEXT
  source_id TEXT
  retrieval_rank INT
  selection_status TEXT
  source_basis TEXT
  content_status TEXT
  parse_status TEXT
  extraction_status TEXT
  score_snapshot JSONB
  asset_reuse_status TEXT
  created_at TIMESTAMPTZ
  updated_at TIMESTAMPTZ
  UNIQUE (run_id, paper_id)
```

## 幂等设计

### papers
- 唯一标识：`canonical_key`
- canonical key 优先级：`pmid > pmcid > doi > hashed_title`
- 同一 canonical key 再次出现时，不新建 paper，只更新元信息

### run_paper_links
- 唯一键：`(run_id, paper_id)`
- 同一 run 重跑 retrieval 时，覆盖 `retrieval_rank / selection_status / score_snapshot / asset_reuse_status`

## 失败处理与恢复

- PubMed search 失败：run 级 blocked
- summary 或 abstract 局部失败：paper 可以保留，但必须打 `metadata_incomplete`
- article id 缺失：允许回退到 title hash，但必须在 `canonical_key_strategy` 中留痕
- 同一 title hash 指向多论文：必须显式标记 `canonical_collision_risk`

## 下游消费者

- `PaperIntake + ContentAcquisition` → [PaperIntake-content-acquisition.md](./PaperIntake-content-acquisition.md)
- `PluginPreprocess + AssetNormalization` → [../PluginPreprocess/PluginPreprocess-asset-normalization.md](../PluginPreprocess/PluginPreprocess-asset-normalization.md)
- `PaperParse + MineruStructuredExtraction` → [../PaperParse/PaperParse-mineru-structured-extraction.md](../PaperParse/PaperParse-mineru-structured-extraction.md)

## 质量要求

本模块产物必须满足以下最低质量底线：

- 任一进入后续链路的 paper 必须有稳定 `paper_id`
- 不能把一次性检索结果当成正式资产主记录
- 不能因为缺 DOI 或 PMCID 就静默制造重复 paper
- run 内的候选顺序、来源和复用状态必须可回溯

## failure_conditions

- 检索结果已返回，但 `papers` 与 `run_paper_links` 未完整落库
- 同一篇论文在一个 run 内被重复创建多个 `paper_id`
- 检索元数据明显缺损，却仍被当成正常 full candidate 放行

## authority 来源

- `../index.md`
- `./index.md`
- `../../old/Server/Medical/backtend/backend/application/services/retrieval_service.py`
- `../../old/Server/Medical/backtend/backend/infrastructure/db/models.py`
