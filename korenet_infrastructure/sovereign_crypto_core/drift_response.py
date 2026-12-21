"""Enhancement #48 — deterministic AI/model drift-response policy engine.

When a model-drift monitor emits an anomaly score, *something* has to decide what
to do about it. This module is that decision: a pure-stdlib, deterministic,
fail-closed state machine that maps a drift score to a graded automated response
(monitor -> throttle -> degrade -> quarantine -> halt) and, crucially, applies
**asymmetric hysteresis** so a noisy score cannot flap the system between a calm
and a locked-down posture.

The safety contract is deliberately asymmetric:

  * **Escalation is immediate.** The instant a score lands in a more severe band
    the engine adopts that (more severe) posture on the very next observation.
  * **De-escalation is slow and earned.** The engine only relaxes to a calmer
    posture after ``deescalation_dwell`` *consecutive* observations that all map
    to a strictly calmer band. A single spike resets the dwell counter.

Scores are integer "drift basis points" in ``[0, 10000]`` (0 = no drift, 10000 =
maximal drift) — never floats — so two engines fed the same score stream produce
byte-identical decisions, which the audit/reconciliation paths depend on.

Fail-closed:
  * a score outside ``[0, 10000]`` raises (we never clamp a bad measurement);
  * a policy whose bands do not *exactly tile* ``[0, 10000]`` with no gaps and no
    overlaps raises at construction (an uncovered score has no defined response,
    which we refuse to leave to chance);
  * an empty band set, a non-positive dwell, or a non-monotonic band raises.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Tuple

from .errors import SovereignCoreError

MIN_SCORE = 0
MAX_SCORE = 10_000


class DriftResponseError(SovereignCoreError):
    code = "DRIFT_RESPONSE_ERROR"
    category = "infrastructure"


class ResponseAction(Enum):
    """Graded automated responses, ordered from least to most severe.

    The integer value is the severity ``rank`` — higher is more severe — and is
    the total order the hysteresis ratchet compares against.
    """

    MONITOR = 0
    THROTTLE = 1
    DEGRADE = 2
    QUARANTINE = 3
    HALT = 4

    @property
    def rank(self) -> int:
        return int(self.value)


@dataclass(frozen=True)
class DriftBand:
    """A contiguous drift-score band ``[lower, upper]`` (both inclusive) mapped to
    a single :class:`ResponseAction`.

    Bands within a policy tile ``[0, 10000]`` exactly: each band's ``lower`` is
    one past the previous band's ``upper``.
    """

    name: str
    lower: int
    upper: int
    action: ResponseAction

    def __post_init__(self) -> None:
        if not self.name:
            raise DriftResponseError("drift band name is required")
        if not isinstance(self.lower, int) or isinstance(self.lower, bool):
            raise DriftResponseError("band lower must be an int")
        if not isinstance(self.upper, int) or isinstance(self.upper, bool):
            raise DriftResponseError("band upper must be an int")
        if not isinstance(self.action, ResponseAction):
            raise DriftResponseError("band action must be a ResponseAction")
        if self.lower > self.upper:
            raise DriftResponseError(
                f"band {self.name!r} has lower {self.lower} > upper {self.upper}"
            )

    def contains(self, score: int) -> bool:
        return self.lower <= score <= self.upper

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "lower": self.lower,
            "upper": self.upper,
            "action": self.action.name,
        }


@dataclass(frozen=True)
class DriftDecision:
    """The outcome of feeding one drift score to the engine."""

    score: int
    observation_index: int
    band: str
    raw_action: ResponseAction
    effective_action: ResponseAction
    escalated: bool
    held: bool
    consecutive_calmer: int

    def to_dict(self) -> dict:
        return {
            "score": self.score,
            "observation_index": self.observation_index,
            "band": self.band,
            "raw_action": self.raw_action.name,
            "effective_action": self.effective_action.name,
            "escalated": self.escalated,
            "held": self.held,
            "consecutive_calmer": self.consecutive_calmer,
        }


class DriftPolicy:
    """An immutable, validated set of drift bands that exactly tiles the score
    range ``[0, 10000]``."""

    __slots__ = ("_bands",)

    def __init__(self, bands: List[DriftBand]) -> None:
        if not bands:
            raise DriftResponseError("a drift policy requires at least one band")
        ordered = sorted(bands, key=lambda b: (b.lower, b.upper))
        first = ordered[0]
        if first.lower != MIN_SCORE:
            raise DriftResponseError(
                f"policy must start at {MIN_SCORE}; first band starts at {first.lower}"
            )
        last = ordered[-1]
        if last.upper != MAX_SCORE:
            raise DriftResponseError(
                f"policy must end at {MAX_SCORE}; last band ends at {last.upper}"
            )
        for prev, nxt in zip(ordered, ordered[1:]):
            if nxt.lower != prev.upper + 1:
                raise DriftResponseError(
                    "policy bands must tile [0, 10000] contiguously: gap/overlap "
                    f"between band {prev.name!r} (ends {prev.upper}) and "
                    f"band {nxt.name!r} (starts {nxt.lower})"
                )
        self._bands: Tuple[DriftBand, ...] = tuple(ordered)

    @property
    def bands(self) -> Tuple[DriftBand, ...]:
        return self._bands

    def classify(self, score: int) -> DriftBand:
        _validate_score(score)
        for band in self._bands:
            if band.contains(score):
                return band
        # Unreachable: construction guarantees full coverage. Fail closed anyway.
        raise DriftResponseError(f"no drift band covers score {score}")

    def to_dict(self) -> dict:
        return {"bands": [b.to_dict() for b in self._bands]}


def _validate_score(score: int) -> None:
    if isinstance(score, bool) or not isinstance(score, int):
        raise DriftResponseError("drift score must be an int")
    if score < MIN_SCORE or score > MAX_SCORE:
        raise DriftResponseError(
            f"drift score {score} out of range [{MIN_SCORE}, {MAX_SCORE}]"
        )


def default_drift_policy() -> DriftPolicy:
    """A conservative five-band default policy over ``[0, 10000]``."""
    return DriftPolicy(
        [
            DriftBand("nominal", 0, 1999, ResponseAction.MONITOR),
            DriftBand("elevated", 2000, 3999, ResponseAction.THROTTLE),
            DriftBand("degraded", 4000, 5999, ResponseAction.DEGRADE),
            DriftBand("severe", 6000, 7999, ResponseAction.QUARANTINE),
            DriftBand("critical", 8000, 10000, ResponseAction.HALT),
        ]
    )


class DriftResponseEngine:
    """Stateful, thread-safe drift-response engine with asymmetric hysteresis.

    Escalation is immediate; de-escalation requires ``deescalation_dwell``
    consecutive strictly-calmer observations. The engine's effective posture is
    the ratcheted action, never the raw band action alone.
    """

    __slots__ = (
        "_policy",
        "_dwell",
        "_lock",
        "_effective",
        "_observation_index",
        "_consecutive_calmer",
    )

    def __init__(self, policy: DriftPolicy, *, deescalation_dwell: int = 3) -> None:
        if not isinstance(policy, DriftPolicy):
            raise DriftResponseError("policy must be a DriftPolicy")
        if isinstance(deescalation_dwell, bool) or not isinstance(
            deescalation_dwell, int
        ):
            raise DriftResponseError("deescalation_dwell must be an int")
        if deescalation_dwell < 1:
            raise DriftResponseError("deescalation_dwell must be >= 1")
        self._policy = policy
        self._dwell = deescalation_dwell
        self._lock = threading.RLock()
        self._effective: ResponseAction = ResponseAction.MONITOR
        self._observation_index = 0
        self._consecutive_calmer = 0

    @property
    def effective_action(self) -> ResponseAction:
        with self._lock:
            return self._effective

    def observe(self, score: int) -> DriftDecision:
        """Feed one drift score and return the resulting decision, updating the
        ratcheted posture in place."""
        with self._lock:
            band = self._policy.classify(score)
            raw = band.action
            current = self._effective
            index = self._observation_index
            self._observation_index += 1

            if raw.rank > current.rank:
                # Immediate escalation; reset the de-escalation dwell.
                self._effective = raw
                self._consecutive_calmer = 0
                return DriftDecision(
                    score=score,
                    observation_index=index,
                    band=band.name,
                    raw_action=raw,
                    effective_action=raw,
                    escalated=True,
                    held=False,
                    consecutive_calmer=0,
                )

            if raw.rank == current.rank:
                # Steady at the current posture; a non-calmer reading resets dwell.
                self._consecutive_calmer = 0
                return DriftDecision(
                    score=score,
                    observation_index=index,
                    band=band.name,
                    raw_action=raw,
                    effective_action=current,
                    escalated=False,
                    held=False,
                    consecutive_calmer=0,
                )

            # raw is strictly calmer than the current posture -> earn de-escalation.
            self._consecutive_calmer += 1
            if self._consecutive_calmer >= self._dwell:
                self._effective = raw
                self._consecutive_calmer = 0
                return DriftDecision(
                    score=score,
                    observation_index=index,
                    band=band.name,
                    raw_action=raw,
                    effective_action=raw,
                    escalated=False,
                    held=False,
                    consecutive_calmer=0,
                )

            # Not yet earned; hold the more severe posture (fail-closed).
            return DriftDecision(
                score=score,
                observation_index=index,
                band=band.name,
                raw_action=raw,
                effective_action=current,
                escalated=False,
                held=True,
                consecutive_calmer=self._consecutive_calmer,
            )

    def reset(self) -> None:
        with self._lock:
            self._effective = ResponseAction.MONITOR
            self._observation_index = 0
            self._consecutive_calmer = 0

    def snapshot(self) -> Dict[str, object]:
        with self._lock:
            return {
                "effective_action": self._effective.name,
                "observation_index": self._observation_index,
                "consecutive_calmer": self._consecutive_calmer,
                "deescalation_dwell": self._dwell,
            }
