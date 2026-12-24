"""Probe for test_s1_draft_static.py. Run in a fresh interpreter, never imported.

It loads a COPY of the application in which the S1 draft model files replace the
live ones, so the draft is exercised without touching the real ``app`` package
or its metadata. Nothing here connects to a database: the models are only
mapped and compiled to SQL text, and the draft migration is rendered to SQL
text with ``as_sql=True`` (alembic's offline mode, which has no connection).

Usage: python s1_draft_probe.py <draft migration file> [command module ...]
Prints one JSON document.
"""

import importlib.util
import io
import json
import sys

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import configure_mappers
from sqlalchemy.schema import (
    CheckConstraint,
    CreateIndex,
    CreateTable,
    UniqueConstraint,
)

migration_path = sys.argv[1]
command_modules = sys.argv[2:]

result = {}

if command_modules:
    # Import each command module on its own, as the live smoke test does, to
    # prove it still registers every model it needs once the draft is applied.
    for module in command_modules:
        __import__(module)
    configure_mappers()
    result["command_modules_ok"] = True
    print(json.dumps(result))
    sys.exit(0)

from app.db.base import Base  # noqa: E402

configure_mappers()

dialect = postgresql.dialect()
tables = {}

for name, table in Base.metadata.tables.items():
    tables[name] = {
        "ddl": str(CreateTable(table).compile(dialect=dialect)),
        "indexes": {
            index.name: {
                "unique": bool(index.unique),
                "ddl": str(CreateIndex(index).compile(dialect=dialect)),
            }
            for index in table.indexes
        },
        "columns": {
            column.name: {
                "nullable": column.nullable,
                "type": str(column.type.compile(dialect=dialect)),
            }
            for column in table.columns
        },
        "unique": sorted(
            sorted(column.name for column in constraint.columns)
            for constraint in table.constraints
            if isinstance(constraint, UniqueConstraint)
        ),
        "checks": sorted(
            constraint.name
            for constraint in table.constraints
            if isinstance(constraint, CheckConstraint) and constraint.name
        ),
        "foreign_keys": sorted(
            [fk.parent.name, fk.column.table.name, fk.ondelete]
            for fk in table.foreign_keys
        ),
    }

result["tables"] = tables

spec = importlib.util.spec_from_file_location("s1_draft_migration", migration_path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

result["revision"] = module.revision
result["down_revision"] = module.down_revision

for direction in ("upgrade", "downgrade"):
    buffer = io.StringIO()
    context = MigrationContext.configure(
        dialect_name="postgresql",
        opts={"as_sql": True, "output_buffer": buffer},
    )

    with Operations.context(context):
        getattr(module, direction)()

    result[direction] = buffer.getvalue()

print(json.dumps(result))
