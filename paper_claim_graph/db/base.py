from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TableBinding:
    schema: str
    table: str
    purpose: str

    @property
    def fq_name(self) -> str:
        return f"{self.schema}.{self.table}"


@dataclass(frozen=True)
class RepositorySurface:
    repository: str
    tables: tuple[TableBinding, ...]
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "repository": self.repository,
            "tables": [table.fq_name for table in self.tables],
            "notes": list(self.notes),
        }


class BaseRepository:
    surface: RepositorySurface

    @classmethod
    def describe_surface(cls) -> dict[str, Any]:
        return cls.surface.as_dict()
