"""Shared turn lifetime, independent of chat credentials and HTTP clients."""

from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic


@dataclass
class Deadline:
    expires: float
    write_started: bool = False
    closed: bool = False


# asyncio.to_thread and LangChain propagate the same mutable limit to workers.
deadline: ContextVar[Deadline | None] = ContextVar("deadline", default=None)


def remaining() -> float:
    limit = deadline.get()
    if limit is None:
        return float("inf")
    seconds = limit.expires - monotonic()
    if limit.closed or seconds <= 0:
        raise TimeoutError("Turn deadline reached")
    return seconds
