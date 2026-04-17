---
id: static_file_tree
label: 静态文件树
order: 10
parent_id: architecture_root
stage_type: control
main_semantic: StaticFileTree
sub_semantic: ProgramScriptLayout
---

# 内部程序静态文件树

本文件只描述**内部实现所需的最小程序文件树**。

当前明确约束：
- 不考虑对外发布目录
- 不保留任何测试、测试占位、测试目录
- 不保留任何兼容层、shim 层、过渡层
- 不精确规定最终真实文件名，只规定**文件夹层级**与 **`[module-x].py` 占位方式**
- 目标是让静态树足够约束实现拆分，但不把命名提前锁死

---

## 总体约束

### 1. 单文件行数预算

- 任意 `.py` / `.ts` / `.tsx` / `.sql` / `.sh` / `.ps1` 文件最多 **1000 行**。
- 接近 **800 行** 就应主动拆分，不允许先堆成巨型文件再补救。
- 编排、规则、对象定义、存储读写、外部 provider 调用必须拆开。

### 2. 拆分原则

- 一个文件只承载一个稳定职责。
- API 路由、application service、domain model、repository、storage、worker 入口必须分层。
- 若同一阶段下存在多个稳定子语义，优先按子语义拆文件，而不是塞进一个万能 service。
- 静态树只约束到“文件夹 + 占位模块”粒度，不提前锁死精确文件名。

### 3. 正式对象与资产边界

- 正式对象命名统一按 `主对象_阶段子语义`。
- 共享字段主名、`active/current` 语义与失败/阻断记录约束统一以 [shared-semantics.md](./shared-semantics.md) 为准。
- 正式结构化状态、对象索引、阶段状态以数据库为主。
- `paper-assets/{paper_id}/parse/mineru/` 是 `MineruStructuredExtraction` 首次生产时就必须直接落成的**被数据库索引的正式 parse 大对象资产**。
- 后续阶段必须先通过 `paper_parses_mineru_structured_extraction` / `parse_bundles_mineru_structured_extraction` 定位该目录，再消费 bundle 内容。
- `runs/` 只保存调试、副本、日志、排障快照，不承担正式中继。

### 4. 不保留测试层

- 不创建 `tests/`、`test/`、`__tests__/`、`fixtures/`、`mocks/`、`testdata/` 等目录。
- 不保留任何测试占位文件、样例测试、回归测试空壳。
- 若未来确有验证需要，也应通过真实入口脚本或运行产物校验完成，而不是先在静态树里预留测试骨架。

### 5. 扁平化原则

- 不保留 `app/`、`backend/`、`src/` 之间互相套壳的结构。
- 正式程序根目录只保留**一套主实现根**。
- 不为了“以后可能兼容旧系统”而预留平行入口、兼容入口、转发入口。
- 能直接放在一层文件夹解决的，不再额外套一层“语义重复”的目录。

---

## 建议最小内部文件树

```text
project-root/
├─ server/
│  ├─ api/
│  │  ├─ [module-1].py
│  │  ├─ [module-2].py
│  │  └─ [module-3].py
│  │
│  ├─ orchestrator/
│  │  ├─ [module-1].py
│  │  ├─ [module-2].py
│  │  └─ [module-3].py
│  │
│  ├─ stages/
│  │  ├─ paper_intake/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  └─ [module-3].py
│  │  │
│  │  ├─ plugin_preprocess/
│  │  │  ├─ [module-1].py
│  │  │  └─ [module-2].py
│  │  │
│  │  ├─ paper_parse/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  └─ [module-3].py
│  │  │
│  │  ├─ structured_preprocess/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  ├─ [module-3].py
│  │  │  ├─ [module-4].py
│  │  │  ├─ [module-5].py
│  │  │  └─ [module-6].py
│  │  │
│  │  ├─ final_claim_extract/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  ├─ [module-3].py
│  │  │  ├─ [module-4].py
│  │  │  ├─ [module-5].py
│  │  │  └─ [module-6].py
│  │  │
│  │  ├─ claim_relation_build/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  ├─ [module-3].py
│  │  │  └─ [module-4].py
│  │  │
│  │  └─ report_assemble/
│  │     ├─ [module-1].py
│  │     ├─ [module-2].py
│  │     ├─ [module-3].py
│  │     ├─ [module-4].py
│  │     └─ [module-5].py
│  │
│  ├─ domain/
│  │  ├─ enums/
│  │  │  ├─ [module-1].py
│  │  │  └─ [module-2].py
│  │  ├─ models/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  ├─ [module-3].py
│  │  │  └─ [module-4].py
│  │  └─ contracts/
│  │     ├─ [module-1].py
│  │     ├─ [module-2].py
│  │     ├─ [module-3].py
│  │     └─ [module-4].py
│  │
│  ├─ infrastructure/
│  │  ├─ db/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  ├─ models/
│  │  │  │  ├─ [module-1].py
│  │  │  │  ├─ [module-2].py
│  │  │  │  ├─ [module-3].py
│  │  │  │  └─ [module-4].py
│  │  │  ├─ repositories/
│  │  │  │  ├─ [module-1].py
│  │  │  │  ├─ [module-2].py
│  │  │  │  ├─ [module-3].py
│  │  │  │  └─ [module-4].py
│  │  │  └─ migrations/
│  │  │     └─ versions/
│  │  │
│  │  ├─ clients/
│  │  │  ├─ [module-1].py
│  │  │  ├─ [module-2].py
│  │  │  ├─ [module-3].py
│  │  │  └─ [module-4].py
│  │  │
│  │  └─ storage/
│  │     ├─ [module-1].py
│  │     ├─ [module-2].py
│  │     └─ [module-3].py
│  │
│  ├─ workers/
│  │  ├─ [module-1].py
│  │  ├─ [module-2].py
│  │  └─ [module-3].py
│  │
│  └─ core/
│     ├─ [module-1].py
│     ├─ [module-2].py
│     ├─ [module-3].py
│     └─ [module-4].py
│
├─ scripts/
│  ├─ [module-1].py
│  ├─ [module-2].py
│  └─ [module-3].py
│
├─ paper-assets/
│  └─ {paper_id}/
│     ├─ source/
│     └─ parse/
│        └─ mineru/
│           ├─ full.md
│           ├─ content_list_v2.json
│           ├─ layout.json
│           ├─ *_content_list.json
│           ├─ *_model.json
│           ├─ *_origin.pdf  # 可选源文件镜像/调试副本，不属于结构化 authority 核心清单
│           ├─ result.zip
│           └─ images/
│
├─ runs/
│  └─ {run_id}/
│     ├─ logs/
│     ├─ debug/
│     └─ snapshots/
│
└─ docs/
   └─ runs/
```

---

## 静态树补充约束

### 1. stage 层

- `server/stages/` 按主阶段拆文件夹，不允许把多个主阶段混写在同一目录。
- 每个阶段目录下只放该阶段直接拥有的子语义模块。
- 若某阶段内部模块继续膨胀，应优先在该阶段目录内继续拆 `[module-x].py`，而不是把逻辑抽到含义模糊的 `utils.py` 大杂烩。

### 2. service / orchestrator 层

- 编排层与阶段实现层分开。
- `orchestrator/` 只负责 run 级推进、阶段衔接、blocked 判断、重跑规划。
- `stages/` 只负责具体业务语义，不承担全链路调度。
- 不允许在单个 orchestrator 文件中混入 provider 调用、SQL 细节、对象清洗规则。

### 3. repository 与 ORM 层

- repository 按稳定对象域拆分，不能把 run、paper、claim、report 混进同一个仓储文件。
- ORM model 注释、命名、对象分组要与正式对象名保持一致。
- 不再使用缺少阶段后缀的裸对象名，正式主名必须显式带阶段子语义。
- `models/` 与 `repositories/` 都必须继续遵守单文件 1000 行上限。

### 4. parse 资产层

- `MineruStructuredExtraction` 首次成功时就必须直接写入 `paper-assets/{paper_id}/parse/mineru/`。
- 不允许先落临时 parse 目录，再由后处理重排成正式目录。
- 下游必须同时可读取 `full.md`、结构化 json 与 `images/`，不能只依赖 markdown。
- `*_origin.pdf` 若保留，只能作为 source 镜像或调试副本；正式 parse authority 仍以 `full.md / content_list_v2.json / *_content_list.json / layout.json / *_model.json / images/` 为准。

### 5. runs 与 docs 层

- `runs/` 仅用于日志、调试快照、人工核查副本。
- `docs/runs/` 只沉淀运行过程文档，不承担业务正式数据传递。
- 最终对人展示的报告文件只是 `final_reports_final_report_assembly` 的渲染结果，不额外形成一套平行正式结构。

### 6. 扁平化边界

- 不保留 `app/`、`backend/`、`src/` 三套并存结构。
- 不保留“兼容旧入口”“兼容旧部署”“兼容旧包名”的过渡层目录。
- 若某一层级不提供独立稳定语义，就不应保留该层目录。
- 静态树的目标是约束真实实现，而不是为未来想象中的迁移成本预留空壳。

## authority 来源

- `./index.md`
- `./PaperParse/index.md`
- `./FinalClaimExtract/index.md`
- `./ClaimRelationBuild/index.md`
- `./ReportAssemble/index.md`
