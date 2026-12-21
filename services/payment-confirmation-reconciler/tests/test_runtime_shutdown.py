from __future__ import annotations

import asyncio

import pytest
from pcr.config import Settings
from pcr.consumer import ConfirmationRequestConsumer
from pcr.loop import ReconcileLoop

from .conftest import FakeSources


async def _completed_failure(message: str) -> asyncio.Future[None]:
    future = asyncio.get_running_loop().create_future()
    future.set_exception(RuntimeError(message))
    return future


@pytest.mark.asyncio
async def test_consumer_shutdown_failure_is_emitted(monkeypatch) -> None:
    emitted: list[dict[str, object]] = []
    monkeypatch.setattr(
        "pcr.consumer.emit_error",
        lambda *_args, **kwargs: emitted.append(kwargs),
        raising=True,
    )
    consumer = ConfirmationRequestConsumer(FakeSources(), Settings())
    consumer._task = await _completed_failure("consumer failed before shutdown")

    await consumer.stop()

    assert consumer._task is None
    assert emitted == [
        {
            "code": "CONSUMER_SHUTDOWN_FAILED",
            "message": "confirmation-request consumer shutdown failed: consumer failed before shutdown",
            "correlation_id": emitted[0]["correlation_id"],
            "category": "infrastructure",
            "topic": "korenet-infrastructure-errors",
        }
    ]


@pytest.mark.asyncio
async def test_reconcile_loop_shutdown_failure_is_emitted(monkeypatch) -> None:
    emitted: list[dict[str, object]] = []
    monkeypatch.setattr(
        "pcr.loop.emit_error",
        lambda *_args, **kwargs: emitted.append(kwargs),
        raising=True,
    )
    loop = ReconcileLoop(FakeSources(), Settings())
    loop._task = await _completed_failure("loop failed before shutdown")

    await loop.stop()

    assert loop._task is None
    assert emitted == [
        {
            "code": "RECONCILE_LOOP_SHUTDOWN_FAILED",
            "message": "reconcile loop shutdown failed: loop failed before shutdown",
            "correlation_id": emitted[0]["correlation_id"],
            "category": "infrastructure",
            "topic": "korenet-infrastructure-errors",
        }
    ]
