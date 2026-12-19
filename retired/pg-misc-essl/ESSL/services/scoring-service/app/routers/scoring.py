<<<<<<< origin/main
"""Scoring router - criticality, fragility, scorecards, recommendations."""

from __future__ import annotations

from typing import Any

from app.workers.algorithms import (
    compute_criticality_scores,
    compute_fragility_scores,
    generate_recommendations,
    generate_scorecard,
)
from essl_common.auth import get_current_user
from essl_common.logging import get_logger
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

logger = get_logger("scoring-router")
router = APIRouter()


class ScorecardRequest(BaseModel):
    project_id: str
    scenario_params: dict[str, Any] = Field(default_factory=dict)


class CriticalityResult(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    degree_centrality: float
    betweenness_proxy: float
    substitutability_mean: float
    impact_weight: float
    criticality_score: float


class FragilityResult(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    exposure: float
    sensitivity: float
    buffers: float
    fragility_score: float


class Recommendation(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    recommendation_type: str
    description: str
    rationale: str
    priority: str
    estimated_cost: str
    estimated_impact: str


class Scorecard(BaseModel):
    project_id: str
    overall_resilience: float
    overall_fragility: float
    total_entities: int
    critical_entities: int
    high_fragility_entities: int
    criticality_rankings: list[CriticalityResult]
    fragility_rankings: list[FragilityResult]
    recommendations: list[Recommendation]


@router.get("/criticality", response_model=list[CriticalityResult])
async def get_criticality(
    project_id: str | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[CriticalityResult]:
    results = await compute_criticality_scores()
    return [CriticalityResult(**r) for r in results]


@router.get("/fragility", response_model=list[FragilityResult])
async def get_fragility(
    project_id: str | None = None,
    stress_multiplier: float = 1.0,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[FragilityResult]:
    results = await compute_fragility_scores(stress_multiplier=stress_multiplier)
    return [FragilityResult(**r) for r in results]


@router.post("/scorecard", response_model=Scorecard)
async def get_scorecard(
    body: ScorecardRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Scorecard:
    result = await generate_scorecard(
        project_id=body.project_id,
        scenario_params=body.scenario_params,
    )
    return Scorecard(**result)


@router.get("/recommendations", response_model=list[Recommendation])
async def get_recommendations(
    project_id: str | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[Recommendation]:
    results = await generate_recommendations()
    return [Recommendation(**r) for r in results]
=======
"""Scoring router - criticality, fragility, scorecards, recommendations."""

from __future__ import annotations

from typing import Any

from app.workers.algorithms import (
    compute_criticality_scores,
    compute_fragility_scores,
    generate_recommendations,
    generate_scorecard,
)
from essl_common.auth import get_current_user
from essl_common.logging import get_logger
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

logger = get_logger("scoring-router")
router = APIRouter()


class ScorecardRequest(BaseModel):
    project_id: str
    scenario_params: dict[str, Any] = Field(default_factory=dict)


class CriticalityResult(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    degree_centrality: float
    betweenness_proxy: float
    substitutability_mean: float
    impact_weight: float
    criticality_score: float


class FragilityResult(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    exposure: float
    sensitivity: float
    buffers: float
    fragility_score: float


class Recommendation(BaseModel):
    entity_id: str
    entity_name: str
    entity_type: str
    recommendation_type: str
    description: str
    rationale: str
    priority: str
    estimated_cost: str
    estimated_impact: str


class Scorecard(BaseModel):
    project_id: str
    overall_resilience: float
    overall_fragility: float
    total_entities: int
    critical_entities: int
    high_fragility_entities: int
    criticality_rankings: list[CriticalityResult]
    fragility_rankings: list[FragilityResult]
    recommendations: list[Recommendation]


@router.get("/criticality", response_model=list[CriticalityResult])
async def get_criticality(
    project_id: str | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[CriticalityResult]:
    results = await compute_criticality_scores()
    return [CriticalityResult(**r) for r in results]


@router.get("/fragility", response_model=list[FragilityResult])
async def get_fragility(
    project_id: str | None = None,
    stress_multiplier: float = 1.0,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[FragilityResult]:
    results = await compute_fragility_scores(stress_multiplier=stress_multiplier)
    return [FragilityResult(**r) for r in results]


@router.post("/scorecard", response_model=Scorecard)
async def get_scorecard(
    body: ScorecardRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> Scorecard:
    result = await generate_scorecard(
        project_id=body.project_id,
        scenario_params=body.scenario_params,
    )
    return Scorecard(**result)


@router.get("/recommendations", response_model=list[Recommendation])
async def get_recommendations(
    project_id: str | None = None,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> list[Recommendation]:
    results = await generate_recommendations()
    return [Recommendation(**r) for r in results]
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
