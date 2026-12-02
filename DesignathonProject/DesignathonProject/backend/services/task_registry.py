"""Keeps references to background tasks so they are not garbage-collected and can be cancelled on shutdown."""

import asyncio
import logging
from collections.abc import Coroutine

logger = logging.getLogger(__name__)


class TaskRegistry:
    def __init__(self) -> None:
        self._tasks: dict[object, asyncio.Task] = {}

    def is_running(self, key: object) -> bool:
        task = self._tasks.get(key)
        return task is not None and not task.done()

    def start(self, key: object, coroutine: Coroutine) -> bool:
        if self.is_running(key):
            coroutine.close()
            return False
        task = asyncio.create_task(coroutine, name=f"task-{key}")
        self._tasks[key] = task
        task.add_done_callback(lambda done, key=key: self._finished(key, done))
        return True

    def _finished(self, key: object, task: asyncio.Task) -> None:
        if self._tasks.get(key) is task:
            del self._tasks[key]
        if not task.cancelled() and task.exception() is not None:
            logger.error("Background task %s failed", key, exc_info=task.exception())

    async def shutdown(self) -> None:
        tasks = list(self._tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()
