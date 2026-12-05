"""Celery worker for async simulation execution."""

from __future__ import annotations

import asyncio
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any

from celery import Celery

redis_url = os.environ.get(
    "REDIS_URL",
    "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False/0",
)

celery_app = Celery(
    "simulation-worker",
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
        "app.workers.celery_app.run_simulation_task": {"queue": "simulation"},
    },
)


@celery_app.task(
    bind=True, name="app.workers.celery_app.run_simulation_task", max_retries=3
)
def run_simulation_task(
    self: Any,
    run_id: str,
    scenario_id: str,
    project_id: str,
    params: dict[str, Any],
    monte_carlo_iterations: int = 200,
) -> dict[str, Any]:
    from app.workers.cascade import run_cascade_simulation, run_monte_carlo_simulation

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    try:
        initial_shocks = params.get("initial_shocks", {})
        shock_ranges = params.get("shock_ranges", {})
        max_steps = params.get("max_steps", 50)

        cascade_result = loop.run_until_complete(
            run_cascade_simulation(
                project_id=project_id,
                initial_shocks=initial_shocks,
                max_steps=max_steps,
                params=params,
            )
        )

        mc_result = {}
        if monte_carlo_iterations > 0:
            mc_result = loop.run_until_complete(
                run_monte_carlo_simulation(
                    project_id=project_id,
                    initial_shocks=initial_shocks,
                    shock_ranges=shock_ranges,
                    iterations=monte_carlo_iterations,
                    max_steps=max_steps,
                    params=params,
                )
            )

        from essl_common.storage import get_storage

        storage = get_storage()
        output_key = f"runs/{run_id}/output.json"
        output_data = {
            "run_id": run_id,
            "scenario_id": scenario_id,
            "project_id": project_id,
            "cascade": cascade_result,
            "monte_carlo": mc_result,
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        location = storage.upload_json(output_key, output_data)

        return {
            "run_id": run_id,
            "status": "completed",
            "outputs_location": location,
            "total_failures": cascade_result.get("total_failures", 0),
            "failure_rate": cascade_result.get("failure_rate", 0),
            "mc_mean_failures": mc_result.get("mean_failures", 0),
        }

    except Exception as e:
        return {
            "run_id": run_id,
            "status": "failed",
            "error": str(e),
        }
    finally:
        loop.close()
