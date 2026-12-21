"""Deterministic sanctions / watchlist name-match scoring (exact Decimal arithmetic).

For each party the engine compares its name against every watchlist entry (and
each entry's aliases) using a deterministic token-set Dice coefficient scaled to
0..100, plus a corroborating country bonus. Every input produces the same score
on every run — no randomness, no external calls, no ML inference.

Match classification (bands are configurable):

  * TRUE       — score >= true_match_threshold      (confirmed match)
  * POTENTIAL  — score >= potential_threshold        (needs human adjudication)
  * FALSE      — score >= match_floor (below potential; weak near-miss)
  * (below the floor is not recorded as a candidate at all)

Party status:

  * HIT    — at least one TRUE match.
  * REVIEW — at least one POTENTIAL match (and no TRUE match).
  * CLEAR  — no TRUE or POTENTIAL match.

SHADOW-MODE: nothing is blocked, held, or frozen — findings feed PROPOSE-ONLY
runbooks. PII is minimised: only the party identifier is echoed; the raw party
name is a scoring input only and never appears in outputs.
"""

from __future__ import annotations

import re
from decimal import Decimal
from typing import List, Set, Tuple

from .config import Settings
from .models import (
    MatchClass,
    Party,
    PartyAlert,
    PartyStatus,
    WatchlistEntry,
    WatchlistMatch,
)

_ZERO = Decimal("0")
_HUNDRED = Decimal("100")
_TWO = Decimal("2")
_CENT = Decimal("0.01")
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def _normalize(value: str) -> str:
    return _NON_ALNUM.sub(" ", value.lower()).strip()


def _tokens(value: str) -> Set[str]:
    return {t for t in _normalize(value).split(" ") if t}


def _dice(a: Set[str], b: Set[str]) -> Decimal:
    """Token-set Dice coefficient scaled to 0..100 (exact Decimal)."""
    if not a or not b:
        return _ZERO
    overlap = len(a & b)
    if overlap == 0:
        return _ZERO
    score = (_TWO * Decimal(overlap) * _HUNDRED) / Decimal(len(a) + len(b))
    return score.quantize(_CENT)


def _score_party_entry(
    party: Party, entry: WatchlistEntry, settings: Settings
) -> Tuple[Decimal, str]:
    party_norm = _normalize(party.name)
    party_tokens = _tokens(party.name)
    best = _ZERO
    matched = entry.name

    for candidate in [entry.name, *entry.aliases]:
        if party_norm and _normalize(candidate) == party_norm:
            return _HUNDRED.quantize(_CENT), candidate
        score = _dice(party_tokens, _tokens(candidate))
        if score > best:
            best = score
            matched = candidate

    if (
        best >= settings.match_floor
        and party.country
        and entry.country
        and _normalize(party.country) == _normalize(entry.country)
    ):
        best = min(_HUNDRED, best + settings.country_match_bonus)

    return best.quantize(_CENT), matched


def _classify(score: Decimal, settings: Settings) -> MatchClass:
    if score >= settings.true_match_threshold:
        return MatchClass.TRUE
    if score >= settings.potential_threshold:
        return MatchClass.POTENTIAL
    return MatchClass.FALSE


def screen_party(
    party: Party, watchlist: List[WatchlistEntry], settings: Settings
) -> PartyAlert:
    matches: List[WatchlistMatch] = []
    for entry in watchlist:
        score, matched = _score_party_entry(party, entry, settings)
        if score < settings.match_floor:
            continue
        cls = _classify(score, settings)
        matches.append(
            WatchlistMatch(
                entryId=entry.id,
                listName=entry.program or entry.source.value.upper(),
                source=entry.source,
                matchScore=score,
                matchClass=cls,
                matchedName=matched,
                detail=(
                    f"{cls.value} name match to '{matched}' on the "
                    f"{entry.source.value.upper()} list (score {score})."
                ),
            )
        )

    matches.sort(key=lambda m: (-m.match_score, m.entry_id))
    matches = matches[: settings.max_matches_per_party]

    classes = {m.match_class for m in matches}
    if MatchClass.TRUE in classes:
        status = PartyStatus.HIT
    elif MatchClass.POTENTIAL in classes:
        status = PartyStatus.REVIEW
    else:
        status = PartyStatus.CLEAR

    top = matches[0].match_score if matches else _ZERO

    if status == PartyStatus.HIT:
        rationale = f"Confirmed watchlist match (top score {top})."
    elif status == PartyStatus.REVIEW:
        rationale = (
            f"Potential watchlist match requiring adjudication (top score {top})."
        )
    else:
        rationale = "No watchlist match at or above the potential threshold."

    return PartyAlert(
        party=party.id,
        status=status,
        score=top,
        matches=matches,
        matchCount=len(matches),
        rationale=rationale,
    )


_STATUS_ORDER = {
    PartyStatus.HIT: 0,
    PartyStatus.REVIEW: 1,
    PartyStatus.CLEAR: 2,
}


def screen_parties(
    parties: List[Party], watchlist: List[WatchlistEntry], settings: Settings
) -> List[PartyAlert]:
    out = [screen_party(p, watchlist, settings) for p in parties]
    out.sort(key=lambda a: (_STATUS_ORDER[a.status], -a.score, a.party))
    return out
