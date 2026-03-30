from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MigrationFile:
    version: str
    name: str
    path: Path


def migration_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent / "migrations"


def discover_migrations(root: Path | None = None) -> list[MigrationFile]:
    root = root or migration_root()
    migrations: list[MigrationFile] = []
    for path in sorted(root.glob("*.sql")):
        stem = path.stem
        version, _, name = stem.partition("_")
        migrations.append(
            MigrationFile(version=version or stem, name=name or stem, path=path)
        )
    return migrations


def build_migration_plan() -> dict[str, Any]:
    migrations = discover_migrations()
    return {
        "entrypoint": "python -m paper_claim_graph.cli db-migrations",
        "migration_root": migration_root().as_posix(),
        "migration_count": len(migrations),
        "migrations": [
            {"version": item.version, "name": item.name, "path": item.path.as_posix()}
            for item in migrations
        ],
    }


def apply_migrations(connection, *, root: Path | None = None) -> list[str]:
    root = root or migration_root()
    applied_versions: list[str] = []
    with connection.cursor() as cursor:
        cursor.execute("CREATE SCHEMA IF NOT EXISTS meta")
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS meta.schema_migrations (version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"
        )
        cursor.execute("SELECT version FROM meta.schema_migrations")
        existing = {str(row[0]) for row in cursor.fetchall()}
        for migration in discover_migrations(root):
            if migration.version in existing:
                continue
            cursor.execute(migration.path.read_text(encoding="utf-8"))
            cursor.execute(
                "INSERT INTO meta.schema_migrations (version) VALUES (%s)",
                (migration.version,),
            )
            applied_versions.append(migration.version)
    connection.commit()
    return applied_versions
