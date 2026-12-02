"""Startup schema upgrade: columns a model no longer defines are dropped, so inserts keep working."""

from tortoise import Tortoise

from database.schema_upgrade import drop_retired_columns


async def _columns(table: str) -> set[str]:
    rows = await Tortoise.get_connection("default").execute_query_dict(f'PRAGMA table_info("{table}")')
    return {row["name"] for row in rows}


def test_retired_not_null_column_is_dropped(client):
    async def scenario():
        connection = Tortoise.get_connection("default")
        await connection.execute_script(
            "ALTER TABLE \"assistant_exchange\" ADD COLUMN \"prompt_version\" VARCHAR(32) NOT NULL DEFAULT 'v1'"
        )
        assert "prompt_version" in await _columns("assistant_exchange")
        dropped = await drop_retired_columns()
        return dropped, await _columns("assistant_exchange")

    dropped, columns = client.portal.call(scenario)
    assert "assistant_exchange.prompt_version" in dropped
    assert "prompt_version" not in columns
