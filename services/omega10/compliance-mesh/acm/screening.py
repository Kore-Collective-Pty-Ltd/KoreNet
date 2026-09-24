"""Sanctions/PEP screening + KYC completeness.

Screening is deterministic name matching against a watchlist (name + aliases)
using normalised-token Jaccard plus a substring bonus; a party at/above the
configured threshold produces an explainable hit. PEP status is honoured both
from the party flag and from PEP-list matches. KYC completeness is the fraction
of required fields present; parties below the floor are flagged with the exact
missing fields. Fully deterministic (auditable AI).
"""

from __future__ import annotations

from typing import List, Set

from .config import Settings
from .models import (
    REQUIRED_KYC_FIELDS,
    KycGap,
    ListType,
    Party,
    ScreeningHit,
    WatchlistEntry,
)


def _tokens(text: str) -> Set[str]:
    return {
        t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if t
    }


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def name_similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    jac = _jaccard(ta, tb)
    # Substring bonus for exact containment (handles "BNY Mellon" vs "Bank of
    # New York Mellon" style partials).
    al, bl = a.strip().lower(), b.strip().lower()
    bonus = 0.15 if al and bl and (al in bl or bl in al) else 0.0
    return min(1.0, jac + bonus)


class Screener:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def screen(
        self, parties: List[Party], watchlist: List[WatchlistEntry]
    ) -> List[ScreeningHit]:
        threshold = self._settings.screening_match_threshold
        hits: List[ScreeningHit] = []
        for party in parties:
            for entry in watchlist:
                candidates = [(entry.name, entry.name)] + [
                    (alias, entry.name) for alias in entry.aliases
                ]
                best_score = 0.0
                best_match = entry.name
                for candidate, _ in candidates:
                    score = name_similarity(party.name, candidate)
                    if score > best_score:
                        best_score = score
                        best_match = candidate
                if best_score >= threshold:
                    hits.append(
                        ScreeningHit(
                            partyId=party.id,
                            partyName=party.name,
                            watchlistId=entry.id,
                            watchlistName=entry.name,
                            listType=entry.list_type,
                            score=round(best_score, 4),
                            matchedOn=best_match,
                        )
                    )
            # Declared PEP without a list match is still reportable posture.
            if party.pep and not any(
                h.party_id == party.id and h.list_type == ListType.PEP for h in hits
            ):
                hits.append(
                    ScreeningHit(
                        partyId=party.id,
                        partyName=party.name,
                        watchlistId=f"declared-pep:{party.id}",
                        watchlistName="Declared PEP",
                        listType=ListType.PEP,
                        score=1.0,
                        matchedOn="party.pep flag",
                    )
                )
        # Most confident hits first.
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits

    def kyc_gaps(self, parties: List[Party]) -> List[KycGap]:
        floor = self._settings.kyc_completeness_floor
        gaps: List[KycGap] = []
        for party in parties:
            present = [f for f in REQUIRED_KYC_FIELDS if party.kyc_fields.get(f, False)]
            missing = [
                f for f in REQUIRED_KYC_FIELDS if not party.kyc_fields.get(f, False)
            ]
            completeness = len(present) / len(REQUIRED_KYC_FIELDS)
            gaps.append(
                KycGap(
                    partyId=party.id,
                    partyName=party.name,
                    completeness=round(completeness, 4),
                    missingFields=missing,
                    flagged=(completeness < floor),
                )
            )
        return gaps
