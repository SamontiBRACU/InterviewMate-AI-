"""Regenerate docs/er-diagram.md from the models: python -m scripts.make_er_diagram"""
from pathlib import Path

from app.models import Base

lines = ["# Entity relationship diagram", "", "```mermaid", "erDiagram"]
for table in Base.metadata.sorted_tables:
    lines.append(f"    {table.name} {{")
    for col in table.columns:
        key = "PK" if col.primary_key else "FK" if col.foreign_keys else ""
        kind = type(col.type).__name__.lower()
        lines.append(f"        {kind} {col.name} {key}".rstrip())
    lines.append("    }")
for table in Base.metadata.sorted_tables:
    for key in sorted(table.foreign_keys, key=lambda k: k.parent.name):
        left = "|o" if key.parent.nullable else "||"
        lines.append(f'    {key.column.table.name} {left}--o{{ {table.name} : "{key.parent.name}"')
lines.append("```")
out = Path(__file__).resolve().parents[2] / "docs" / "er-diagram.md"
out.write_text("\n".join(lines) + "\n")
print(f"wrote {out.name}: {len(Base.metadata.tables)} tables")
