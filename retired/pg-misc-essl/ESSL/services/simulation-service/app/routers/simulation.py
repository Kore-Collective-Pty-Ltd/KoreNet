<<<<<<< origin/main
"""Simulation execution router - cascade and Monte Carlo endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from app.workers.cascade import run_cascade_simulation, run_monte_carlo_simulation
from essl_common.auth import get_current_user
from essl_common.logging import get_logger
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

logger = get_logger("simulation-router")
router = APIRouter()


class CascadeRequest(BaseModel):
    project_id: str
    scenario_id: str
    run_id: str
    initial_shocks: dict[str, float] = Field(
        default_factory=dict,
        description="Map of entity_id -> initial shock magnitude (0-1)",
    )
    max_steps: int = Field(default=50, ge=1, le=200)
    params: dict[str, Any] = Field(default_factory=dict)


class MonteCarloRequest(BaseModel):
    project_id: str
    scenario_id: str
    run_id: str
    initial_shocks: dict[str, float] = Field(default_factory=dict)
    shock_ranges: dict[str, list[float]] = Field(
        default_factory=dict,
        description="Map of entity_id -> [min_shock, max_shock] for randomization",
    )
    iterations: int = Field(default=200, ge=10, le=10000)
    max_steps: int = Field(default=50, ge=1, le=200)
    params: dict[str, Any] = Field(default_factory=dict)


class CascadeResult(BaseModel):
    run_id: str
    total_steps: int
    failed_entities: list[dict[str, Any]]
    failure_timeline: list[dict[str, Any]]
    cascade_speed: float
    top_paths: list[list[str]]
    total_failures: int
    total_entities: int
    failure_rate: float


class MonteCarloResult(BaseModel):
    run_id: str
    iterations: int
    p50_failures: float
    p95_failures: float
    p99_failures: float
    mean_failures: float
    std_failures: float
    min_failures: int
    max_failures: int
    p50_cascade_speed: float
    p95_cascade_speed: float
    failure_distribution: dict[str, int]
    most_vulnerable: list[dict[str, Any]]
    confidence_interval_95: list[float]


@router.post("/cascade", response_model=CascadeResult)
async def execute_cascade(
    body: CascadeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> CascadeResult:
    logger.info(
        "Starting cascade simulation", run_id=body.run_id, project_id=body.project_id
    )
    result = await run_cascade_simulation(
        project_id=body.project_id,
        initial_shocks=body.initial_shocks,
        max_steps=body.max_steps,
        params=body.params,
    )
    result["run_id"] = body.run_id
    return CascadeResult(**result)


@router.post("/monte-carlo", response_model=MonteCarloResult)
async def execute_monte_carlo(
    body: MonteCarloRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> MonteCarloResult:
    logger.info(
        "Starting Monte Carlo simulation",
        run_id=body.run_id,
        iterations=body.iterations,
    )
    result = await run_monte_carlo_simulation(
        project_id=body.project_id,
        initial_shocks=body.initial_shocks,
        shock_ranges=body.shock_ranges,
        iterations=body.iterations,
        max_steps=body.max_steps,
        params=body.params,
    )
    result["run_id"] = body.run_id
    return MonteCarloResult(**result)
=======
"""Simulation execution router - cascade and Monte Carlo endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from app.workers.cascade import run_cascade_simulation, run_monte_carlo_simulation
from essl_common.auth import get_current_user
from essl_common.logging import get_logger
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

logger = get_logger("simulation-router")
router = APIRouter()


class CascadeRequest(BaseModel):
    project_id: str
    scenario_id: str
    run_id: str
    initial_shocks: dict[str, float] = Field(
        default_factory=dict,
        description="Map of entity_id -> initial shock magnitude (0-1)",
    )
    max_steps: int = Field(default=50, ge=1, le=200)
    params: dict[str, Any] = Field(default_factory=dict)


class MonteCarloRequest(BaseModel):
    project_id: str
    scenario_id: str
    run_id: str
    initial_shocks: dict[str, float] = Field(default_factory=dict)
    shock_ranges: dict[str, list[float]] = Field(
        default_factory=dict,
        description="Map of entity_id -> [min_shock, max_shock] for randomization",
    )
    iterations: int = Field(default=200, ge=10, le=10000)
    max_steps: int = Field(default=50, ge=1, le=200)
    params: dict[str, Any] = Field(default_factory=dict)


class CascadeResult(BaseModel):
    run_id: str
    total_steps: int
    failed_entities: list[dict[str, Any]]
    failure_timeline: list[dict[str, Any]]
    cascade_speed: float
    top_paths: list[list[str]]
    total_failures: int
    total_entities: int
    failure_rate: float


class MonteCarloResult(BaseModel):
    run_id: str
    iterations: int
    p50_failures: float
    p95_failures: float
    p99_failures: float
    mean_failures: float
    std_failures: float
    min_failures: int
    max_failures: int
    p50_cascade_speed: float
    p95_cascade_speed: float
    failure_distribution: dict[str, int]
    most_vulnerable: list[dict[str, Any]]
    confidence_interval_95: list[float]


@router.post("/cascade", response_model=CascadeResult)
async def execute_cascade(
    body: CascadeRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> CascadeResult:
    logger.info(
        "Starting cascade simulation", run_id=body.run_id, project_id=body.project_id
    )
    result = await run_cascade_simulation(
        project_id=body.project_id,
        initial_shocks=body.initial_shocks,
        max_steps=body.max_steps,
        params=body.params,
    )
    result["run_id"] = body.run_id
    return CascadeResult(**result)


@router.post("/monte-carlo", response_model=MonteCarloResult)
async def execute_monte_carlo(
    body: MonteCarloRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> MonteCarloResult:
    logger.info(
        "Starting Monte Carlo simulation",
        run_id=body.run_id,
        iterations=body.iterations,
    )
    result = await run_monte_carlo_simulation(
        project_id=body.project_id,
        initial_shocks=body.initial_shocks,
        shock_ranges=body.shock_ranges,
        iterations=body.iterations,
        max_steps=body.max_steps,
        params=body.params,
    )
    result["run_id"] = body.run_id
    return MonteCarloResult(**result)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
