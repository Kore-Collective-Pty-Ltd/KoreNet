"""Celery worker for async scoring execution."""

from __future__ import annotations

import asyncio
import os
from typing import Any

from celery import Celery

redis_url = os.environ.get("REDIS_URL", "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False/0")

celery_app = Celery(
    "scoring-worker",
    broker=redis_url,
    backend=redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "app.workers.celery_app.compute_scores_task": {"queue": "scoring"},
    },
)


@celery_app.task(bind=True, name="app.workers.celery_app.compute_scores_task", max_retries=3)
def compute_scores_task(self: Any, project_id: str, run_id: str) -> dict[str, Any]:
    from app.workers.algorithms import generate_scorecard

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        scorecard = loop.run_until_complete(
            generate_scorecard(project_id=project_id)
        )

        from essl_common.storage import get_storage

        storage = get_storage()
        key = f"scores/{run_id}/scorecard.json"
        location = storage.upload_json(key, scorecard)

        return {
            "run_id": run_id,
            "status": "completed",
            "outputs_location": location,
            "overall_resilience": scorecard.get("overall_resilience", 0),
            "overall_fragility": scorecard.get("overall_fragility", 0),
        }
    except Exception as e:
        return {
            "run_id": run_id,
            "status": "failed",
            "error": str(e),
        }
    finally:
        loop.close()
