"""Domain models for Carbon / Sustainability Intelligence.

Energy (kWh) and emissions (kgCO2e) quantities use Decimal for exact arithmetic
(never float drift). Resource quantities are CPU millicores and memory MiB.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
class Region(_Base):
    """A cloud region's grid carbon intensity and renewable share."""

    name: str
    grid_intensity: float = Field(default=0.0, alias="gridIntensity")  # gCO2e/kWh
    renewable_fraction: float = Field(default=0.0, alias="renewableFraction")  # 0..1
    pue: Optional[float] = None


class Workload(_Base):
    """A workload's average utilisation and placement for the reporting window."""

    name: str
    namespace: str = "default"
    region: str = ""
    cpu_millicores: int = Field(default=0, alias="cpuMillicores")  # avg used
    memory_mib: int = Field(default=0, alias="memoryMib")
    replicas: int = 1
    runtime_hours: float = Field(default=730.0, alias="runtimeHours")
    watts_per_vcpu: Optional[float] = Field(default=None, alias="wattsPerVcpu")


class CarbonSnapshot(_Base):
    workloads: List[Workload] = Field(default_factory=list)
    regions: List[Region] = Field(default_factory=list)
    captured_at: datetime = Field(default_factory=datetime.utcnow, alias="capturedAt")


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class WorkloadFootprint(_Base):
    name: str
    namespace: str
    region: str
    energy_kwh: Decimal = Field(alias="energyKwh")
    grid_intensity: Decimal = Field(alias="gridIntensity")
    kg_co2e: Decimal = Field(alias="kgCo2e")
    renewable_fraction: Decimal = Field(alias="renewableFraction")
    severity: Severity
    rationale: str


class RegionRecommendation(_Base):
    name: str
    namespace: str
    current_region: str = Field(alias="currentRegion")
    target_region: str = Field(alias="targetRegion")
    current_kg_co2e: Decimal = Field(alias="currentKgCo2e")
    target_kg_co2e: Decimal = Field(alias="targetKgCo2e")
    saving_kg_co2e: Decimal = Field(alias="savingKgCo2e")
    rationale: str


class RunbookProposal(_Base):
    runbook_id: str = Field(alias="runbookId")
    target: str
    rationale: str
    expected_outcome: str = Field(alias="expectedOutcome")
    confirmation_phrase: str = Field(alias="confirmationPhrase")
    execution_tool: str = Field(default="runbooks_execute", alias="executionTool")
    correlation_id: str = Field(alias="correlationId")


class CarbonReport(_Base):
    correlation_id: str = Field(alias="correlationId")
    generated_at: datetime = Field(default_factory=datetime.utcnow, alias="generatedAt")
    workload_count: int = Field(alias="workloadCount")
    total_kg_co2e: Decimal = Field(alias="totalKgCo2e")
    total_energy_kwh: Decimal = Field(alias="totalEnergyKwh")
    potential_saving_kg_co2e: Decimal = Field(alias="potentialSavingKgCo2e")
    footprints: List[WorkloadFootprint] = Field(default_factory=list)
    recommendations: List[RegionRecommendation] = Field(default_factory=list)
    proposals: List[RunbookProposal] = Field(default_factory=list)
    lick_signature: Optional[Dict[str, str]] = Field(
        default=None, alias="lickSignature"
    )
