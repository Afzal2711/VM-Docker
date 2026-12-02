import logging

from tortoise import Tortoise

from config import settings
from database.integrity import check_database_file
from database.schema_upgrade import add_missing_columns, drop_retired_columns

logger = logging.getLogger(__name__)


async def init_db():
    check_database_file(settings.sqlite_path)
    await Tortoise.init(
        # WAL is Tortoise's default; NORMAL sync is durable under WAL, and the busy timeout makes concurrent
        # writers wait instead of failing with "database is locked".
        db_url=f"sqlite://{settings.sqlite_path.as_posix()}?busy_timeout=5000&synchronous=NORMAL",
        modules={"models": ["database.models"]},
        _create_db=True,
        _enable_global_fallback=True,
    )
    await Tortoise.generate_schemas()
    await add_missing_columns()
    await drop_retired_columns()


async def close_db():
    await Tortoise.close_connections()
    logger.info("SQLite (Tortoise) connections closed")
