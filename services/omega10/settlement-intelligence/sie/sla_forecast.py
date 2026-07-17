"""Predictive SLA breach forecasting.

Combines the current SLA snapshot with the certainty-scored pending queue to
forecast the compliance rate at the end of the forecast horizon. Settlements
whose predicted completion time exceeds the SLA target are counted as forecast
breaches; the breach probability is the mean shortfall risk across at-risk
items. Trend is derived from p50 vs p95 spread and the at-risk share.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import (
    ObservabilitySnapshot,
    Outcome,
    OutcomePrediction,
    SlaForecast,
)


class SlaForecaster:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def forecast(
        self, snap: ObservabilitySnapshot, prediction: OutcomePrediction
    ) -> SlaForecast:
        horizon = self._settings.sla_forecast_horizon_minutes
        sla = snap.sla
        target = float(sla.target_minutes) if sla and sla.target_minutes else 60.0
        current_rate = float(sla.compliance_rate) if sla else 1.0
        total = prediction.scored

        by_id_age = {}
        if snap.pending:
            by_id_age = {i.settlement_id: i.age_minutes for i in snap.pending.items}

        forecast_breaches = 0
        at_risk_ids: List[str] = []
        shortfall_risks: List[float] = []

        for score in prediction.scores:
            age = by_id_age.get(score.settlement_id, 0)
            eta = score.predicted_completion_minutes or 0.0
            projected_total_age = age + eta
            # Only count within the forecast horizon.
            if eta <= horizon and projected_total_age > target:
                forecast_breaches += 1
                at_risk_ids.append(score.settlement_id)
                # Risk contribution = (1 - certainty) scaled by overshoot.
                overshoot = (projected_total_age - target) / target
                shortfall_risks.append(
                    max(0.0, min(1.0, (1.0 - score.certainty) * (1.0 + overshoot)))
                )

        completed_ok = total - forecast_breaches
        forecast_rate = (completed_ok / total) if total > 0 else current_rate
        breach_probability = (
            round(sum(shortfall_risks) / len(shortfall_risks), 4)
            if shortfall_risks
            else 0.0
        )

        # Trend: degrading if forecast worse than current by >2pp, improving if
        # better by >2pp, else stable.
        delta = forecast_rate - current_rate
        if delta < -0.02:
            trend = "DEGRADING"
        elif delta > 0.02:
            trend = "IMPROVING"
        else:
            trend = "STABLE"

        return SlaForecast(
            window=snap.window,
            horizonMinutes=horizon,
            currentComplianceRate=round(current_rate, 4),
            forecastComplianceRate=round(forecast_rate, 4),
            forecastBreaches=forecast_breaches,
            breachProbability=breach_probability,
            trend=trend,
            atRiskSettlementIds=at_risk_ids,
        )
