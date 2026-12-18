"""Engine orchestration — the single entrypoint that produces a signed,
persisted IntelligenceReport for a settlement window.

Flow:
  upstream snapshot -> outcome prediction -> reconciliation intelligence
  -> exception clustering -> SLA forecast -> liquidity-at-risk
  -> runbook proposals -> LICK signature -> persist -> emit event.
"""

from __future__ import annotations

from typing import Optional

from .config import Settings
from .events import EventPublisher
from .exceptions_intel import ExceptionClusterer
from .liquidity_risk import LiquidityRiskEngine
from .models import IntelligenceReport, ObservabilitySnapshot
from .persistence import Repository
from .prediction import OutcomePredictor
from .reconciliation import ReconciliationAnalyzer
from .runbooks import RunbookProposer
from .scoring import Scorer
from .security import LickSigner, SecurityError
from .sla_forecast import SlaForecaster
from .upstream import UpstreamClient, UpstreamError


class IntelligenceEngine:
    def __init__(
        self,
        settings: Settings,
        events: EventPublisher,
        upstream: UpstreamClient,
        repository: Repository,
        signer: LickSigner,
    ) -> None:
        self._settings = settings
        self._events = events
        self._upstream = upstream
        self._repo = repository
        self._signer = signer
        self._scorer = Scorer(settings)
        self._predictor = OutcomePredictor(settings, self._scorer)
        self._recon = ReconciliationAnalyzer()
        self._exceptions = ExceptionClusterer()
        self._sla = SlaForecaster(settings)
        self._liquidity = LiquidityRiskEngine()
        self._proposer = RunbookProposer()

    @property
    def model_loaded(self) -> bool:
        return self._scorer.model_loaded

    async def analyze_window(
        self, window: str, correlation_id: str, persist: bool = True
    ) -> IntelligenceReport:
        snap = await self._upstream.snapshot(window, correlation_id)
        return await self.analyze_snapshot(snap, correlation_id, persist=persist)

    async def analyze_snapshot(
        self,
        snap: ObservabilitySnapshot,
        correlation_id: str,
        persist: bool = True,
    ) -> IntelligenceReport:
        report = IntelligenceReport(window=snap.window, correlationId=correlation_id)

        # Outcome prediction (requires pending queue).
        prediction = self._predictor.predict(snap)
        report.outcome = prediction

        # Reconciliation intelligence.
        if snap.reconciliation is not None:
            report.reconciliation = self._recon.analyze(snap.reconciliation)

        # Exception clustering.
        if snap.exceptions is not None:
            report.exceptions = self._exceptions.cluster(snap.exceptions)

        # SLA forecast (uses prediction).
        report.sla_forecast = self._sla.forecast(snap, prediction)

        # Liquidity-at-risk (uses prediction).
        report.liquidity_at_risk = self._liquidity.estimate(snap, prediction)

        # Runbook proposals derived from the assembled intelligence.
        proposals = self._proposer.propose(report)
        report.recommended_runbooks = [p.model_dump(by_alias=True) for p in proposals]

        # LICK signature over the authoritative payload (NO_SIGNATURE_NO_TRUST).
        signable = report.model_dump(
            by_alias=True, exclude={"lick_signature", "generated_at"}
        )
        try:
            signature = self._signer.sign(signable)
            report.lick_signature = signature.to_dict()
        except SecurityError:
            if self._settings.lick_key or self._settings.lick_allow_dev_key:
                raise
            # No LICK key provisioned and dev key not allowed: emit unsigned but
            # explicitly mark the absence (never silently claim it is signed).
            report.lick_signature = {
                "algorithm": "HMAC-SHA256",
                "signature": "",
                "keyId": "unprovisioned",
                "warning": "LICK key not provisioned; output is UNSIGNED",
            }

        # Emit authoritative event.
        severity = "MEDIUM"
        if report.sla_forecast and report.sla_forecast.trend == "DEGRADING":
            severity = "HIGH"
        self._events.emit(
            "sie.intelligence.report.generated",
            correlation_id,
            {
                "window": snap.window,
                "scored": prediction.scored,
                "meanCertainty": prediction.mean_certainty,
                "atRiskValue": str(prediction.at_risk_value),
                "forecastTrend": (
                    report.sla_forecast.trend if report.sla_forecast else None
                ),
                "recommendedRunbooks": [
                    p["runbookId"] for p in report.recommended_runbooks
                ],
                "modelLoaded": self._scorer.model_loaded,
                "signed": bool(self._signer.enabled),
            },
            severity=severity,
        )

        if persist:
            await self._repo.save_report(report)

        return report
