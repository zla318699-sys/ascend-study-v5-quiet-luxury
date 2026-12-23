"""Render table DDL from the models into the baseline migration. The rendered SQL is what ships and is reviewed."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))

from ascend_api.core.registry import metadata  # noqa: E402
from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

TARGET = ROOT / "api" / "migrations" / "versions" / "0001_baseline.tables.sql"


def main() -> None:
    dialect = postgresql.dialect()
    parts = [
        "-- Rendered by scripts/render_baseline.py, then frozen. Later changes go into new migrations.\n"
    ]
    for table in metadata.sorted_tables:
        parts.append(str(CreateTable(table).compile(dialect=dialect)).strip().replace(", \n", ",\n") + ";\n")
        for index in sorted(table.indexes, key=lambda item: str(item.name)):
            parts.append(str(CreateIndex(index).compile(dialect=dialect)).strip() + ";\n")
    TARGET.write_text("\n".join(parts), encoding="utf-8", newline="\n")
    print(f"{TARGET.relative_to(ROOT)}: {len(metadata.sorted_tables)} tables")


if __name__ == "__main__":
    main()
