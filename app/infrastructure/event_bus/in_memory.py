import logging
from collections import defaultdict
from collections.abc import Callable
from threading import RLock

logger = logging.getLogger(__name__)


class InMemoryEventBus:
    """Synchronous process-local event dispatcher.

    The application persists events in the PostgreSQL outbox before dispatching them.
    The bus itself is deliberately in-process to match the selected architecture.
    """

    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable]] = defaultdict(list)
        self._lock = RLock()

    def subscribe(self, event_type: type, handler: Callable) -> None:
        with self._lock:
            if handler not in self._handlers[event_type]:
                self._handlers[event_type].append(handler)

    def publish(self, event: object) -> bool:
        with self._lock:
            handlers = list(self._handlers[type(event)])
        succeeded = True
        for handler in handlers:
            try:
                handler(event)
            except Exception:
                succeeded = False
                logger.exception("Event handler failed for %s", type(event).__name__)
        return succeeded
