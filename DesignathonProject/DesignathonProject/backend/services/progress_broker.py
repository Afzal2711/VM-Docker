"""In-memory publish/subscribe for live progress events, keyed by a resource id."""

import asyncio
from collections import defaultdict


class ProgressBroker:
    def __init__(self) -> None:
        self._subscribers: dict[int, set[asyncio.Queue]] = defaultdict(set)

    def subscribe(self, key: int) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers[key].add(queue)
        return queue

    def unsubscribe(self, key: int, queue: asyncio.Queue) -> None:
        self._subscribers[key].discard(queue)
        if not self._subscribers[key]:
            del self._subscribers[key]

    def publish(self, key: int, event: dict) -> None:
        for queue in self._subscribers.get(key, ()):
            queue.put_nowait(event)
