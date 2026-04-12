# Legacy runtime marker

`paper-assets/.runtime/` 不再是 architect-addition 正式入口的运行态写入面。

- formal `paper-assets` 入口现在把 runtime 副产物写到 `.cache/paper_claim_graph/paper-assets-runtime/`
- `paper-assets/{paper_id}/parse/mineru/` 仍是 parse authority
- 这里仅保留为历史遗留标记，避免把旧残留误读成当前 authoritative/runtime surface
- 如需清理旧残留，使用 `python -m paper_claim_graph.cli runtime-legacy-cleanup --input-root paper-assets --apply`

只有在显式构造 `PaperAssetWorkspace(..., runtime_root=None)` 的非正式/自定义工作区里，`.runtime/` 才会作为 fallback runtime 根目录继续存在。
