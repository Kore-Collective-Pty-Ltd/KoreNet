"""Carbon footprint computation + carbon-aware region recommendations.

Per workload:
  vcpus         = cpuMillicores / 1000
  memGiB        = memoryMib / 1024
  powerW        = (vcpus * wattsPerVcpu + memGiB * wattsPerGiB) * replicas * PUE
  energyKwh     = powerW * runtimeHours / 1000
  kgCO2e        = energyKwh * gridIntensity(gCO2e/kWh) / 1000

Region recommendation: for a workload in a low-renewable region, if relocating
to the greenest available region saves at least the configured floor of kgCO2e,
propose a carbon-aware reschedule. All arithmetic is exact Decimal.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional, Tuple

from .config import Settings
from .models import (
    CarbonSnapshot,
    Region,
    RegionRecommendation,
    Severity,
    Workload,
    WorkloadFootprint,
)

_R6 = Decimal("0.000001")
_R3 = Decimal("0.001")


def _q(value: Decimal, q: Decimal = _R6) -> Decimal:
    return value.quantize(q, rounding=ROUND_HALF_UP)


def _region_map(snapshot: CarbonSnapshot) -> Dict[str, Region]:
    return {r.name: r for r in snapshot.regions}


def _grid_intensity(region: Optional[Region], settings: Settings) -> Decimal:
    if region is not None and region.grid_intensity > 0:
        return Decimal(str(region.grid_intensity))
    return Decimal(str(settings.default_grid_intensity))


def _pue(region: Optional[Region], settings: Settings) -> Decimal:
    if region is not None and region.pue and region.pue > 0:
        return Decimal(str(region.pue))
    return Decimal(str(settings.default_pue))


def _renewable(region: Optional[Region]) -> Decimal:
    if region is None:
        return Decimal("0")
    return Decimal(str(region.renewable_fraction))


def _energy_kwh(
    workload: Workload, region: Optional[Region], settings: Settings
) -> Decimal:
    vcpus = Decimal(workload.cpu_millicores) / Decimal("1000")
    mem_gib = Decimal(workload.memory_mib) / Decimal("1024")
    watts_per_vcpu = Decimal(str(workload.watts_per_vcpu or settings.watts_per_vcpu))
    watts_per_gib = Decimal(str(settings.watts_per_gib_mem))
    power_w = (
        (vcpus * watts_per_vcpu + mem_gib * watts_per_gib)
        * Decimal(max(1, workload.replicas))
        * _pue(region, settings)
    )
    runtime = Decimal(str(workload.runtime_hours))
    return power_w * runtime / Decimal("1000")


def _kg_co2e(energy_kwh: Decimal, grid_intensity: Decimal) -> Decimal:
    # energy(kWh) * intensity(gCO2e/kWh) = gCO2e; /1000 -> kgCO2e.
    return energy_kwh * grid_intensity / Decimal("1000")


def _severity(kg: Decimal, settings: Settings) -> Severity:
    high = Decimal(str(settings.high_carbon_kg_threshold))
    if high <= 0:
        return Severity.LOW
    if kg >= high * 2:
        return Severity.CRITICAL
    if kg >= high:
        return Severity.HIGH
    if kg >= high / 2:
        return Severity.MEDIUM
    return Severity.LOW


def compute_footprints(
    snapshot: CarbonSnapshot, settings: Settings
) -> List[WorkloadFootprint]:
    regions = _region_map(snapshot)
    out: List[WorkloadFootprint] = []
    for w in snapshot.workloads:
        region = regions.get(w.region)
        energy = _energy_kwh(w, region, settings)
        intensity = _grid_intensity(region, settings)
        kg = _kg_co2e(energy, intensity)
        sev = _severity(kg, settings)
        renewable = _renewable(region)
        rationale = (
            f"{_q(energy, _R3)} kWh over {w.runtime_hours}h at "
            f"{_q(intensity, _R3)} gCO2e/kWh ({renewable:.0%} renewable) "
            f"= {_q(kg, _R3)} kgCO2e."
        )
        out.append(
            WorkloadFootprint(
                name=w.name,
                namespace=w.namespace,
                region=w.region,
                energyKwh=_q(energy),
                gridIntensity=_q(intensity, _R3),
                kgCo2e=_q(kg),
                renewableFraction=_q(renewable, _R3),
                severity=sev,
                rationale=rationale,
            )
        )
    out.sort(key=lambda f: f.kg_co2e, reverse=True)
    return out


def _greenest_region(regions: List[Region], settings: Settings) -> Optional[Region]:
    if not regions:
        return None
    return min(
        regions,
        key=lambda r: (
            r.grid_intensity
            if r.grid_intensity > 0
            else settings.default_grid_intensity
        ),
    )


def recommend_regions(
    snapshot: CarbonSnapshot, settings: Settings
) -> List[RegionRecommendation]:
    regions = _region_map(snapshot)
    greenest = _greenest_region(snapshot.regions, settings)
    if greenest is None:
        return []
    floor = Decimal(str(settings.renewable_floor))
    saving_floor = Decimal(str(settings.reschedule_saving_floor_kg))
    green_intensity = _grid_intensity(greenest, settings)

    out: List[RegionRecommendation] = []
    for w in snapshot.workloads:
        region = regions.get(w.region)
        if region is None or region.name == greenest.name:
            continue
        if _renewable(region) > floor:
            continue  # already clean enough
        energy = _energy_kwh(w, region, settings)
        current_kg = _kg_co2e(energy, _grid_intensity(region, settings))
        target_kg = _kg_co2e(energy, green_intensity)
        saving = current_kg - target_kg
        if saving < saving_floor:
            continue
        out.append(
            RegionRecommendation(
                name=w.name,
                namespace=w.namespace,
                currentRegion=w.region,
                targetRegion=greenest.name,
                currentKgCo2e=_q(current_kg),
                targetKgCo2e=_q(target_kg),
                savingKgCo2e=_q(saving),
                rationale=(
                    f"Region '{w.region}' ({_renewable(region):.0%} renewable) is "
                    f"carbon-heavy; relocating '{w.name}' to '{greenest.name}' "
                    f"saves ~{_q(saving, _R3)} kgCO2e/window."
                ),
            )
        )
    out.sort(key=lambda r: r.saving_kg_co2e, reverse=True)
    return out


def totals(footprints: List[WorkloadFootprint]) -> Tuple[Decimal, Decimal]:
    total_kg = sum((f.kg_co2e for f in footprints), Decimal("0"))
    total_kwh = sum((f.energy_kwh for f in footprints), Decimal("0"))
    return _q(total_kg), _q(total_kwh)
