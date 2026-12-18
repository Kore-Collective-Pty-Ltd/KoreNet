"""KoreID risk, fraud & screening engine — real deterministic algorithms.

Implements the server-side decisioning that turns signals into auth outcomes:

  * DeviceTrustScorer      — weighted device posture -> trust score [0,1].
  * BehavioralBiometrics   — cosine similarity of a behavioural feature vector
                             against the enrolled profile.
  * geo_velocity           — impossible-travel detection from two geo-timestamps.
  * RiskEngine             — fuses all signals into a session risk score and a
                             Risk-Based-Auth decision (allow / step_up / deny)
                             with a Dynamic-MFA factor recommendation.
  * FraudIdentityGraph     — links identities by shared attributes (device, email,
                             phone, IP) and surfaces fraud rings / shared-device
                             clusters.
  * WatchlistScreener      — Jaro-Winkler fuzzy name matching against loaded
                             sanctions / PEP / watchlists.

All math is exact and deterministic; no floats are used for money (this is the
identity domain — no monetary values exist here).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

__all__ = [
    "DeviceTrustScorer",
    "behavioral_similarity",
    "geo_velocity_kmh",
    "RiskEngine",
    "RiskDecision",
    "FraudIdentityGraph",
    "WatchlistScreener",
    "jaro_winkler",
]

_EARTH_RADIUS_KM = 6371.0088


# --------------------------------------------------------------------------- device trust

class DeviceTrustScorer:
    """Compute a device trust score in [0,1] from device posture signals."""

    _WEIGHTS = {
        "attestation_passed": 0.28,   # hardware attestation (Play Integrity / DeviceCheck)
        "known_device": 0.20,         # seen before + bound to this identity
        "os_up_to_date": 0.14,
        "screen_lock": 0.10,
        "not_rooted": 0.18,           # rooted/jailbroken heavily penalised
        "not_emulator": 0.10,
    }

    def score(self, posture: Dict[str, bool]) -> float:
        total = 0.0
        for name, weight in self._WEIGHTS.items():
            if posture.get(name, False):
                total += weight
        return round(total, 4)


# --------------------------------------------------------------------------- behavioral

def behavioral_similarity(enrolled: List[float], observed: List[float]) -> float:
    """Cosine similarity of two behavioural feature vectors, mapped to [0,1]."""
    if not enrolled or len(enrolled) != len(observed):
        return 0.0
    dot = sum(a * b for a, b in zip(enrolled, observed))
    na = math.sqrt(sum(a * a for a in enrolled))
    nb = math.sqrt(sum(b * b for b in observed))
    if na == 0 or nb == 0:
        return 0.0
    cos = dot / (na * nb)
    return round((cos + 1.0) / 2.0, 4)  # map [-1,1] -> [0,1]


# --------------------------------------------------------------------------- geo velocity

def geo_velocity_kmh(
    lat1: float, lon1: float, t1: datetime,
    lat2: float, lon2: float, t2: datetime,
) -> float:
    """Great-circle speed (km/h) between two geo-timestamps (impossible travel)."""
    dt_hours = abs((t2 - t1).total_seconds()) / 3600.0
    if dt_hours == 0:
        return float("inf")
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    dist_km = 2 * _EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))
    return round(dist_km / dt_hours, 2)


# --------------------------------------------------------------------------- risk engine

@dataclass(frozen=True)
class RiskDecision:
    risk_score: float            # 0 (safe) .. 1 (max risk)
    outcome: str                 # allow | step_up | deny
    required_factors: List[str]  # Dynamic MFA recommendation
    reasons: List[str]


class RiskEngine:
    """Risk-Based Authentication + Session Risk + Dynamic MFA decisioning."""

    # thresholds on the fused risk score
    ALLOW_BELOW = 0.35
    DENY_AT_OR_ABOVE = 0.80
    IMPOSSIBLE_TRAVEL_KMH = 900.0  # faster than a commercial jet => impossible

    def evaluate(
        self,
        *,
        device_trust: float,
        behavioral: float,
        ip_reputation: float = 0.5,   # 0 bad .. 1 good
        velocity_kmh: Optional[float] = None,
        new_device: bool = False,
        watchlist_hit: bool = False,
        assurance_level: str = "IAL1",
    ) -> RiskDecision:
        reasons: List[str] = []
        # each term contributes RISK (higher = riskier)
        risk = 0.0
        risk += (1.0 - device_trust) * 0.30
        if device_trust < 0.4:
            reasons.append("low_device_trust")
        risk += (1.0 - behavioral) * 0.25
        if behavioral < 0.5:
            reasons.append("behavioral_mismatch")
        risk += (1.0 - ip_reputation) * 0.15
        if ip_reputation < 0.4:
            reasons.append("poor_ip_reputation")
        if new_device:
            risk += 0.12
            reasons.append("new_device")
        if assurance_level in {"IAL0", "IAL1"}:
            risk += 0.08
            reasons.append("low_assurance")

        impossible = velocity_kmh is not None and velocity_kmh > self.IMPOSSIBLE_TRAVEL_KMH
        if impossible:
            risk += 0.40
            reasons.append("impossible_travel")
        if watchlist_hit:
            risk = 1.0
            reasons.append("watchlist_hit")

        risk = round(min(1.0, risk), 4)

        if watchlist_hit or risk >= self.DENY_AT_OR_ABOVE:
            outcome = "deny"
            factors: List[str] = []
        elif risk < self.ALLOW_BELOW:
            outcome = "allow"
            factors = ["passkey"]
        else:
            outcome = "step_up"
            # dynamic MFA: escalate factor strength with risk
            factors = ["passkey", "otp"]
            if risk >= 0.6:
                factors.append("face_biometric")
        return RiskDecision(risk_score=risk, outcome=outcome,
                            required_factors=factors, reasons=reasons)


# --------------------------------------------------------------------------- fraud graph

class FraudIdentityGraph:
    """Links identities by shared attributes to surface fraud rings.

    Attributes are hashed identifiers (device id, email hash, phone hash, IP).
    An edge exists between two identities that share any attribute; connected
    components are potential fraud rings / shared-device clusters.
    """

    def __init__(self) -> None:
        self._attr_to_ids: Dict[str, Set[str]] = defaultdict(set)
        self._id_to_attrs: Dict[str, Set[str]] = defaultdict(set)

    def link(self, identity_id: str, attributes: Iterable[str]) -> None:
        for attr in attributes:
            if not attr:
                continue
            self._attr_to_ids[attr].add(identity_id)
            self._id_to_attrs[identity_id].add(attr)

    def neighbors(self, identity_id: str) -> Set[str]:
        out: Set[str] = set()
        for attr in self._id_to_attrs.get(identity_id, ()):
            out |= self._attr_to_ids.get(attr, set())
        out.discard(identity_id)
        return out

    def ring(self, identity_id: str) -> Set[str]:
        """Connected component (BFS) containing ``identity_id``."""
        seen: Set[str] = {identity_id}
        frontier = [identity_id]
        while frontier:
            nxt: List[str] = []
            for node in frontier:
                for nb in self.neighbors(node):
                    if nb not in seen:
                        seen.add(nb)
                        nxt.append(nb)
            frontier = nxt
        return seen

    def ring_risk(self, identity_id: str) -> Dict[str, Any]:
        """Fraud-ring risk: larger shared-attribute clusters are riskier."""
        ring = self.ring(identity_id)
        size = len(ring)
        shared = [a for a, ids in self._attr_to_ids.items()
                  if ids & ring and len(ids) > 1]
        # bounded logistic-ish risk on cluster size
        risk = round(1.0 - math.exp(-max(0, size - 1) / 4.0), 4)
        return {"ringSize": size, "members": sorted(ring),
                "sharedAttributes": len(shared), "ringRisk": risk}


# --------------------------------------------------------------------------- watchlist

def jaro_winkler(s1: str, s2: str, *, prefix_scale: float = 0.1) -> float:
    """Jaro-Winkler similarity in [0,1] (real implementation)."""
    s1, s2 = s1.upper(), s2.upper()
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if len1 == 0 or len2 == 0:
        return 0.0
    match_dist = max(len1, len2) // 2 - 1
    s1_matches = [False] * len1
    s2_matches = [False] * len2
    matches = 0
    for i in range(len1):
        start = max(0, i - match_dist)
        end = min(i + match_dist + 1, len2)
        for j in range(start, end):
            if s2_matches[j] or s1[i] != s2[j]:
                continue
            s1_matches[i] = s2_matches[j] = True
            matches += 1
            break
    if matches == 0:
        return 0.0
    # transpositions
    k = 0
    transpositions = 0
    for i in range(len1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1
    transpositions //= 2
    jaro = (matches / len1 + matches / len2
            + (matches - transpositions) / matches) / 3.0
    # common prefix up to 4
    prefix = 0
    for a, b in zip(s1, s2):
        if a == b and prefix < 4:
            prefix += 1
        else:
            break
    return round(jaro + prefix * prefix_scale * (1 - jaro), 4)


class WatchlistScreener:
    """Sanctions / PEP / watchlist screening via Jaro-Winkler fuzzy matching."""

    def __init__(self, threshold: float = 0.90) -> None:
        self.threshold = threshold
        self._entries: List[Dict[str, str]] = []

    def load(self, entries: Iterable[Dict[str, str]]) -> None:
        """Load list entries: each ``{"name","list","program"?}``."""
        for e in entries:
            if e.get("name"):
                self._entries.append(dict(e))

    def screen(self, name: str) -> Dict[str, Any]:
        best: Optional[Tuple[float, Dict[str, str]]] = None
        matches: List[Dict[str, Any]] = []
        for entry in self._entries:
            score = jaro_winkler(name, entry["name"])
            if score >= self.threshold:
                matches.append({"matchedName": entry["name"], "list": entry.get("list", ""),
                                "program": entry.get("program", ""), "score": score})
            if best is None or score > best[0]:
                best = (score, entry)
        matches.sort(key=lambda m: m["score"], reverse=True)
        hit = bool(matches)
        disposition = "suspend" if hit and matches[0]["score"] >= 0.97 else \
                      ("review" if hit else "clear")
        return {
            "hit": hit,
            "disposition": disposition,
            "matches": matches,
            "bestScore": round(best[0], 4) if best else 0.0,
        }
