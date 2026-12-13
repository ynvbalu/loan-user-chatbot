"""Spring request policy shared by direct confirmations and agent tools."""
from contextvars import ContextVar
from dataclasses import dataclass
from time import monotonic, sleep

import requests
from requests.exceptions import Timeout

from src.core.memory import current_turn
from src.config.settings import (
    BACKEND_CONNECT_SECONDS, BACKEND_READ_ATTEMPTS, BACKEND_READ_SECONDS,
)


@dataclass
class Deadline:
    expires: float
    write_started: bool = False
    closed: bool = False


# asyncio.to_thread and LangChain propagate the context into synchronous tools.
deadline: ContextVar[Deadline | None] = ContextVar("deadline", default=None)


def remaining() -> float:
    limit = deadline.get()
    if limit is None:
        return float("inf")
    seconds = limit.expires - monotonic()
    if limit.closed or seconds <= 0:
        raise TimeoutError("Turn deadline reached")
    return seconds


def _timeout() -> tuple[float, float]:
    seconds = remaining()
    return min(BACKEND_CONNECT_SECONDS, seconds), min(BACKEND_READ_SECONDS, seconds)


def read(url: str) -> requests.Response:
    for attempt in range(BACKEND_READ_ATTEMPTS):
        try:
            response = requests.get(url, timeout=_timeout(), allow_redirects=False)
            remaining()
            if response.status_code in (200, 404):
                return response
            if response.status_code not in (429, 500, 502, 503, 504):
                raise ValueError("Unexpected backend status")
        except Timeout:
            pass
        if attempt + 1 == BACKEND_READ_ATTEMPTS:
            break
        delay = min(0.1 * 2 ** min(attempt, 4), 1.0)
        if delay >= remaining():
            raise TimeoutError("No time for another read")
        sleep(delay)
    raise RuntimeError("Backend read attempts exhausted")


def write(method: str, url: str, payload: dict) -> requests.Response:
    # Spring can commit before a response is lost. Never follow a redirect or retry.
    send = {"PUT": requests.put, "POST": requests.post}[method]
    turn = current_turn.get()
    options = {}
    if turn and turn.operation_id:
        options["headers"] = {"Idempotency-Key": str(turn.operation_id)}
    timeout = _timeout()
    limit = deadline.get()
    if limit:
        limit.write_started = True
    response = send(url, json=payload, timeout=timeout, allow_redirects=False, **options)
    remaining()
    return response
