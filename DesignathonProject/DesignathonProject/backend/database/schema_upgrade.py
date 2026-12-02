"""Brings tables created by older model versions in line with the current models.

`Tortoise.generate_schemas` only creates missing tables, so a field added to or removed from an existing model would
otherwise drift from a database created earlier. New columns are added as nullable; rows written before the upgrade
read those fields as None. Columns no model defines any more are dropped, because a retired NOT NULL column would make
every insert fail.
"""

import logging

from tortoise import Tortoise

logger = logging.getLogger(__name__)


async def _columns(connection, table: str) -> dict[str, bool]:
    """Column name -> whether it is NOT NULL."""
    return {row["name"]: bool(row["notnull"]) for row in await connection.execute_query_dict(f'PRAGMA table_info("{table}")')}


async def add_missing_columns() -> list[str]:
    connection = Tortoise.get_connection("default")
    added = []
    for model in Tortoise.apps["models"].values():
        table = model._meta.db_table
        existing = await _columns(connection, table)
        for field_name, column in model._meta.fields_db_projection.items():
            if column in existing:
                continue
            sql_type = model._meta.fields_map[field_name].get_for_dialect("sqlite", "SQL_TYPE")
            await connection.execute_script(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {sql_type} NULL')
            added.append(f"{table}.{column}")
    if added:
        logger.info("Added %s column(s) to existing tables: %s", len(added), ", ".join(added))
    return added


async def drop_retired_columns() -> list[str]:
    connection = Tortoise.get_connection("default")
    dropped = []
    for model in Tortoise.apps["models"].values():
        table = model._meta.db_table
        current = set(model._meta.fields_db_projection.values())
        existing = await _columns(connection, table)
        for column in sorted(set(existing) - current):
            try:
                await connection.execute_script(f'ALTER TABLE "{table}" DROP COLUMN "{column}"')
                dropped.append(f"{table}.{column}")
            except Exception as error:  # UNIQUE or indexed columns cannot be dropped in place
                # A nullable leftover is harmless: inserts simply leave it NULL.
                log = logger.warning if existing[column] else logger.debug
                log("Could not drop retired column %s.%s: %s", table, column, error)
    if dropped:
        logger.info("Dropped %s retired column(s): %s", len(dropped), ", ".join(dropped))
    return dropped
