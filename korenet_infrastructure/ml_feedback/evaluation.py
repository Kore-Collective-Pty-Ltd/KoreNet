"""Foundry batch evaluation over a curated feedback dataset.

Submits a dataset-based evaluation to the Azure AI Foundry project and parses
the resulting metrics into an :class:`EvaluationResult`. Uses the Foundry REST
surface via ``httpx`` with a bearer token from Workload Identity. The Azure SDKs
and ``httpx`` are imported lazily.
"""

from __future__ import annotations

import logging
import uuid
from typing import Callable, Mapping, Sequence

from .config import FeedbackLoopSettings
from .models import EvaluationMetric, EvaluationResult, FeedbackRecord

logger = logging.getLogger("korenet.ml_feedback.evaluation")

# Foundry data-plane scope for AAD bearer tokens.
_FOUNDRY_SCOPE = "https://ai.azure.com/.default"

# Default evaluator set: groundedness, relevance, coherence (higher better) and
# a derived hallucination_rate (lower better).
_DEFAULT_EVALUATORS = ("groundedness", "relevance", "coherence")
_LOWER_IS_BETTER = frozenset({"hallucination_rate", "latency_ms"})


class FoundryEvaluator:
    """Runs a dataset-based evaluation against the Foundry project."""

    def __init__(
        self,
        settings: FeedbackLoopSettings,
        *,
        token_provider: Callable[[], str] | None = None,
        evaluators: Sequence[str] = _DEFAULT_EVALUATORS,
    ) -> None:
        self._settings = settings
        self._token_provider = token_provider
        self._evaluators = tuple(evaluators)

    def _bearer(self) -> str:
        if self._token_provider is not None:
            return self._token_provider()
        from azure.identity import DefaultAzureCredential  # lazy

        cred = DefaultAzureCredential()
        return cred.get_token(_FOUNDRY_SCOPE).token

    def submit(
        self,
        dataset_path: str,
        records: Sequence[FeedbackRecord],
        *,
        correlation_id: str | None = None,
    ) -> EvaluationResult:
        """Submit an evaluation and return parsed metrics.

        ``dataset_path`` is the OneLake path produced by the stager.
        """
        import httpx  # lazy

        s = self._settings
        correlation_id = correlation_id or str(uuid.uuid4())
        if not s.foundry_project_endpoint:
            raise RuntimeError("FOUNDRY_PROJECT_ENDPOINT is not configured")

        body = {
            "displayName": f"korenet-feedback-{correlation_id[:8]}",
            "evaluators": list(self._evaluators),
            "data": {"type": "onelake", "path": dataset_path},
            "target": {
                "type": "model_deployment",
                "deployment": s.evaluation_deployment,
                "model": s.evaluation_model,
            },
        }
        url = f"{s.foundry_project_endpoint.rstrip('/')}/evaluations:run?api-version=2025-05-01"
        headers = {
            "Authorization": f"Bearer {self._bearer()}",
            "Content-Type": "application/json",
            "x-ms-client-request-id": correlation_id,
        }

        with httpx.Client(timeout=120.0) as client:
            resp = client.post(url, json=body, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        return self.parse_result(
            data,
            dataset_path=dataset_path,
            record_count=len(records),
            correlation_id=correlation_id,
        )

    def parse_result(
        self,
        data: Mapping[str, object],
        *,
        dataset_path: str,
        record_count: int,
        correlation_id: str,
    ) -> EvaluationResult:
        """Parse a Foundry evaluation response body into an EvaluationResult.

        Pure and testable: accepts the decoded JSON and shapes metrics. Looks
        for ``metrics`` as a mapping of name->value (the aggregated scores).
        """
        s = self._settings
        raw_metrics = data.get("metrics") or {}
        if not isinstance(raw_metrics, Mapping):
            raw_metrics = {}
        metrics: list[EvaluationMetric] = []
        for name, value in raw_metrics.items():
            try:
                fvalue = float(value)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue
            metrics.append(
                EvaluationMetric(
                    name=str(name),
                    value=fvalue,
                    higher_is_better=str(name) not in _LOWER_IS_BETTER,
                )
            )

        evaluation_id = str(
            data.get("id") or data.get("evaluationId") or data.get("name") or correlation_id
        )
        return EvaluationResult(
            evaluation_id=evaluation_id,
            dataset_id=dataset_path,
            model=s.evaluation_model,
            deployment=s.evaluation_deployment,
            record_count=record_count,
            metrics=metrics,
            correlation_id=correlation_id,
        )
