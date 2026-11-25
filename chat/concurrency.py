"""Per-worker cap on chat turns that reach the model.

Without a cap, every request starts a model call: on a CPU model server they
queue up there until they time out, and each streaming answer also holds one of
the worker's threadpool threads. A turn takes one of
``RAG_MAX_CONCURRENT_TURNS`` slots for routing and generation, waits up to
``RAG_TURN_QUEUE_SECONDS`` when none is free, and then gives up with
``ModelBusy``. The cap is per worker process: the deployment-wide limit is the
number of workers times the cap.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator

from chat.env import env_float, env_int

DEFAULT_MAX_CONCURRENT_TURNS = 2
DEFAULT_TURN_QUEUE_SECONDS = 30.0
_POLL_SECONDS = 0.2

_in_flight = 0


class ModelBusy(Exception):
    """No model slot freed up within the queue wait."""


def max_concurrent_turns() -> int:
    return max(1, env_int("RAG_MAX_CONCURRENT_TURNS", DEFAULT_MAX_CONCURRENT_TURNS))


def turn_queue_seconds() -> float:
    return max(0.0, env_float("RAG_TURN_QUEUE_SECONDS", DEFAULT_TURN_QUEUE_SECONDS))


def in_flight() -> int:
    """Turns currently holding a slot in this worker."""
    return _in_flight


@asynccontextmanager
async def model_slot() -> AsyncIterator[None]:
    """Hold one of this worker's model slots for the body of the block.

    A plain counter, not a semaphore with ``asyncio.wait_for``: the event loop
    is single-threaded, nothing is taken until the increment, and the release
    sits in ``finally``, so a request cancelled while waiting or while
    generating can never leak a slot.
    """
    global _in_flight
    loop = asyncio.get_running_loop()
    deadline = loop.time() + turn_queue_seconds()
    while _in_flight >= max_concurrent_turns():
        if loop.time() >= deadline:
            raise ModelBusy()
        await asyncio.sleep(_POLL_SECONDS)
    _in_flight += 1
    try:
        yield
    finally:
        _in_flight -= 1
