import logging

from config import settings

try:
    from neo4j import AsyncGraphDatabase
    from neo4j.exceptions import ClientError, DriverError, Neo4jError, ServiceUnavailable
except ImportError:  # the driver is only needed while NEO4J_FLAG is true
    AsyncGraphDatabase = None

    class Neo4jError(Exception):
        """Stand-in so error handling still imports when the neo4j package is not installed."""

    class ClientError(Neo4jError):
        pass

    class DriverError(Exception):
        pass

    class ServiceUnavailable(DriverError):
        pass

__all__ = [
    "ClientError", "DriverError", "Neo4jError", "ServiceUnavailable", "close_driver", "get_driver", "get_session",
]

logger = logging.getLogger(__name__)

_driver = None


def get_driver():
    global _driver
    if _driver is None:
        if AsyncGraphDatabase is None:
            raise RuntimeError(
                "The neo4j package is not installed. Install it, or set NEO4J_FLAG=false to use SQLite instead."
            )
        _driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
    return _driver


def get_session():
    return get_driver().session(database=settings.neo4j_database)


async def close_driver() -> None:
    global _driver
    if _driver is not None:
        await _driver.close()
        _driver = None
        logger.info("Neo4j driver closed")
