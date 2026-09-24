"""KoreAcademy AI/ML model registry + learning-analytics adapter.

This module is the fail-open layer that powers two KoreAcademy capabilities:

  1. **Tutor model governance** - a read-only view of the tutor/model registry
     so the portal can show which sovereign tutor models are deployed and where
     they are sourced from (Foundry, MLflow, or a static sovereign default).
  2. **Learning analytics + next-best-course recommendations** - transparent,
     pure-python heuristics that turn learner progress into a focus signal and
     a ranked "what to study next" list.

Design contract (see ``integrations/__init__.py``):
  * Constructs cheaply with zero environment configured; never raises on import.
  * No optional/heavy dependencies - pure stdlib plus a *guarded* ``requests``
    import that degrades to ``None`` when unavailable. We never actually need a
    live network call to answer any public method; ``requests`` is only kept as
    an optional future transport and its absence must never break the adapter.
  * Every outbound-style operation carries a ``correlationId``.
  * Never stores, logs, or transmits secrets or PII - only aggregate counters
    and non-identifying course metadata.
"""

from __future__ import annotations

import os
import threading
import uuid
from typing import Any, Dict, List, Optional

try:  # guarded - optional transport only, never required to answer a method
    import requests as _requests  # noqa: F401
except Exception:  # pragma: no cover - requests is normally present
    _requests = None  # type: ignore[assignment]

try:  # structured logging is best-effort; never fail the adapter on its absence
    from korenet_observability import KoreSovereignLogger  # type: ignore
except Exception:  # pragma: no cover - import path differs outside the portal
    KoreSovereignLogger = None  # type: ignore[assignment, misc]

# --------------------------------------------------------------------------- #
# Static sovereign default registry                                           #
# --------------------------------------------------------------------------- #
# Used when no MLflow tracking server or Foundry/tutor endpoint is configured.
# Pure data - no secrets, no endpoints, no identifying information.

_STATIC_MODELS: List[Dict[str, str]] = [
    {
        "name": "kore-tutor-sovereign",
        "provider": "korenet",
        "deployment": "sovereign-static",
        "status": "ready",
    },
    {
        "name": "kore-tutor-reasoning",
        "provider": "korenet",
        "deployment": "sovereign-static",
        "status": "ready",
    },
    {
        "name": "kore-tutor-compliance-guard",
        "provider": "korenet",
        "deployment": "sovereign-static",
        "status": "ready",
    },
]

_FOUNDATION_LEVEL = "foundation"


def _new_correlation_id() -> str:
    return uuid.uuid4().hex


class AiMlClient:
    """Fail-open AI/ML registry + learning-analytics client.

    All state is in-memory and process-local; the client is safe to construct
    with no environment configured and never reaches out to a remote surface to
    answer a public method.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tutor_calls = 0
        self._mode_counts: Dict[str, int] = {}
        self._model_counts: Dict[str, int] = {}
        self._log = None
        if KoreSovereignLogger is not None:
            try:  # logger construction must never break the adapter
                self._log = KoreSovereignLogger("koreacademy-aiml")
            except Exception:
                self._log = None

    # ----------------------------- internals ------------------------------ #

    def _safe_log(self, message: str, operation: str, **ctx: Any) -> None:
        if self._log is None:
            return
        try:
            self._log.info(message, operation=operation, **ctx)
        except Exception:
            pass  # logging must never break the learning surface

    @staticmethod
    def _registry_source() -> str:
        """Resolve registry source from environment, fail-open to static."""
        if os.getenv("MLFLOW_TRACKING_URI"):
            return "mlflow"
        if os.getenv("AZURE_OPENAI_ENDPOINT") or os.getenv("KORE_TUTOR_ENDPOINT"):
            return "foundry"
        return "static"

    # ------------------------------- public ------------------------------- #

    def get_model_registry(self) -> Dict[str, Any]:
        """Return the tutor/model registry and where it was sourced from.

        Reflects MLflow / Foundry configuration when present, otherwise returns
        the static sovereign default. Never raises and never emits secrets.
        """
        source = self._registry_source()
        models: List[Dict[str, str]] = [dict(m) for m in _STATIC_MODELS]

        if source == "mlflow":
            # We do not call MLflow here (no heavy dep, no live call required);
            # we surface that the registry is MLflow-backed and tag deployment.
            for model in models:
                model["provider"] = "mlflow"
                model["deployment"] = "mlflow-registry"
        elif source == "foundry":
            for model in models:
                model["provider"] = "foundry"
                model["deployment"] = "azure-foundry"

        self._safe_log(
            "tutor model registry resolved",
            operation="get_model_registry",
            correlationId=_new_correlation_id(),
            registry_source=source,
            model_count=len(models),
        )
        return {"models": models, "source": source}

    def record_tutor_usage(
        self,
        mode: str,
        model: str,
        *,
        correlation_id: Optional[str] = None,
    ) -> None:
        """Increment in-memory tutor usage counters (no PII, no persistence)."""
        cid = correlation_id or _new_correlation_id()
        mode_key = (mode or "unknown").strip().lower() or "unknown"
        model_key = (model or "unknown").strip() or "unknown"
        with self._lock:
            self._tutor_calls += 1
            self._mode_counts[mode_key] = self._mode_counts.get(mode_key, 0) + 1
            self._model_counts[model_key] = self._model_counts.get(model_key, 0) + 1
        self._safe_log(
            "tutor usage recorded",
            operation="record_tutor_usage",
            correlationId=cid,
            mode=mode_key,
            model=model_key,
        )

    def learning_analytics(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Derive simple, transparent learning analytics from a stats dict.

        Recognised (all optional, defensively read) keys:
          * exam attempts:  ``exam_attempts`` | ``attempts``
          * exam passes:    ``exam_passes`` | ``passes`` | ``credentials``
          * engagement:     ``lessons_viewed`` | ``lessons``,
                            ``enrollments`` | ``enrolled``
          * per-track ratio: ``track_progress`` -> {track: {"earned", "available"}}

        Returns ``pass_rate`` (0..1), ``engagement_index`` (0..1) and up to three
        ``recommended_focus_tracks`` (the least-completed tracks).
        """
        stats = stats or {}

        attempts = _coerce_int(stats.get("exam_attempts", stats.get("attempts")))
        passes = _coerce_int(
            stats.get("exam_passes", stats.get("passes", stats.get("credentials")))
        )
        pass_rate = round(passes / attempts, 4) if attempts > 0 else 0.0
        pass_rate = max(0.0, min(1.0, pass_rate))

        lessons = _coerce_int(stats.get("lessons_viewed", stats.get("lessons")))
        enrollments = _coerce_int(stats.get("enrollments", stats.get("enrolled")))
        # Transparent engagement blend: lesson depth + breadth of enrolment,
        # saturating at a sensible activity ceiling so the index stays in 0..1.
        raw_engagement = (lessons / 12.0) + (enrollments / 6.0)
        engagement_index = round(max(0.0, min(1.0, raw_engagement)), 4)

        focus = self._focus_tracks(stats.get("track_progress"))

        self._safe_log(
            "learning analytics derived",
            operation="learning_analytics",
            correlationId=_new_correlation_id(),
            pass_rate=pass_rate,
            engagement_index=engagement_index,
            focus_track_count=len(focus),
        )
        return {
            "pass_rate": pass_rate,
            "engagement_index": engagement_index,
            "recommended_focus_tracks": focus,
        }

    @staticmethod
    def _focus_tracks(track_progress: Any) -> List[str]:
        if not isinstance(track_progress, dict) or not track_progress:
            return []
        ratios: List[tuple] = []
        for track, prog in track_progress.items():
            if not isinstance(prog, dict):
                continue
            available = _coerce_int(prog.get("available"))
            earned = _coerce_int(prog.get("earned"))
            if available <= 0:
                continue
            ratios.append((min(earned, available) / available, str(track)))
        ratios.sort(key=lambda pair: (pair[0], pair[1]))
        return [track for ratio, track in ratios if ratio < 1.0][:3]

    def recommend_next(
        self,
        earned_course_ids: List[str],
        all_courses: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Rank not-yet-earned courses by a transparent heuristic.

        Heuristic (higher score recommended first):
          * **Track diversity** - courses in a track the learner has not yet
            touched are boosted, to broaden coverage across the stack.
          * **Foundation before practitioner** - foundation-level courses are
            preferred, and a practitioner course whose track lacks a completed
            foundation is de-prioritised in favour of building the base first.
          * **Natural progression** - once a track's foundation is earned, the
            next course in that same track gets a small continuity boost.

        Returns up to five course summaries, each with a human-readable
        ``reason``. Never raises on malformed input.
        """
        earned = {str(cid) for cid in (earned_course_ids or [])}
        courses = all_courses or []

        earned_tracks: set = set()
        foundation_earned_tracks: set = set()
        for course in courses:
            if not isinstance(course, dict):
                continue
            if str(course.get("id")) in earned:
                track = course.get("track")
                if track:
                    earned_tracks.add(track)
                if _is_foundation(course):
                    foundation_earned_tracks.add(track)

        scored: List[tuple] = []
        for index, course in enumerate(courses):
            if not isinstance(course, dict):
                continue
            cid = str(course.get("id"))
            if not cid or cid in earned:
                continue

            track = course.get("track")
            is_foundation = _is_foundation(course)
            score = 0.0
            reasons: List[str] = []

            if track not in earned_tracks:
                score += 3.0
                reasons.append("new track to broaden your coverage")

            if is_foundation:
                score += 2.0
                reasons.append("foundation course to build the base first")
            elif track not in foundation_earned_tracks:
                # practitioner course without its foundation -> de-prioritise
                score -= 1.5
                reasons.append("complete the track foundation before this")
            else:
                score += 1.0
                reasons.append("natural next step after the track foundation")

            scored.append((score, -index, course, "; ".join(reasons)))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)

        results: List[Dict[str, Any]] = []
        for score, _neg_index, course, reason in scored[:5]:
            results.append(
                {
                    "id": course.get("id"),
                    "track": course.get("track"),
                    "track_name": course.get("track_name"),
                    "title": course.get("title"),
                    "level": course.get("level"),
                    "minutes": course.get("minutes"),
                    "score": round(score, 2),
                    "reason": reason,
                }
            )

        self._safe_log(
            "next-best-course recommendations computed",
            operation="recommend_next",
            correlationId=_new_correlation_id(),
            earned_count=len(earned),
            candidate_count=len(scored),
            returned=len(results),
        )
        return results


def _is_foundation(course: Dict[str, Any]) -> bool:
    return str(course.get("level", "")).strip().lower() == _FOUNDATION_LEVEL


def _coerce_int(value: Any) -> int:
    try:
        if value is None:
            return 0
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0


# --------------------------------------------------------------------------- #
# Module-level singleton                                                       #
# --------------------------------------------------------------------------- #

_client_lock = threading.Lock()
_client: Optional[AiMlClient] = None


def get_aiml_client() -> AiMlClient:
    """Return the process-wide :class:`AiMlClient` singleton."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = AiMlClient()
    return _client


def aiml_status() -> Dict[str, Any]:
    """Lightweight status probe: registry source + tutor call counter."""
    client = get_aiml_client()
    return {
        "registry_source": client.get_model_registry()["source"],
        "tutor_calls": client._tutor_calls,
    }


__all__ = [
    "AiMlClient",
    "get_aiml_client",
    "aiml_status",
]
