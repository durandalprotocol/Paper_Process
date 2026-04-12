from __future__ import annotations

from copy import deepcopy
from typing import Any


class InMemoryAnalysisRepository:
    def __init__(self) -> None:
        self._tables: dict[str, list[dict[str, Any]]] = {}

    def replace_run_outputs(
        self, run_id: str, outputs: dict[str, list[dict[str, Any]]]
    ) -> None:
        output_tables = set(outputs)
        for table_name in output_tables:
            self._tables[table_name] = [
                row
                for row in self._tables.get(table_name, [])
                if row.get("run_id") != run_id
            ]
            self._tables[table_name].extend(deepcopy(outputs[table_name]))

    def count_rows_by_table(self, run_id: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for table_name, rows in self._tables.items():
            if rows and all("run_id" not in row for row in rows):
                counts[table_name] = len(rows)
            else:
                counts[table_name] = sum(
                    1 for row in rows if row.get("run_id") == run_id
                )
        return counts

    def snapshot(self) -> dict[str, list[dict[str, Any]]]:
        return deepcopy(self._tables)
