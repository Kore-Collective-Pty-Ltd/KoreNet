"""Deterministic sanctions & watchlist screening (SHADOW-MODE).

Pure functions: given screening subjects and watchlist entries, fuzzy-match
names and aliases, classify EXACT / ALIAS / FUZZY matches with exact Decimal
scores, apply DOB / country / entity-type disambiguation (false-positive
reduction), compute per-subject status and per-list freshness drift.

No network, no I/O, no money movement, no enforcement or blocking. This module
produces intelligence only — the decision to act always sits with a human via a
propose-only runbook.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from typing import Dict, List, Tuple

from .config import Settings
from .models import (
    ListFreshness,
    Match,
    ScreeningSubject,
    SubjectScreen,
    SubjectStatus,
    WatchlistBatch,
    WatchlistEntry,
)

_SCORE_Q = Decimal("0.0001")
_WS = re.compile(r"\s+")
_PUNCT = re.compile(r"[^a-z0-9\s]")
_EXACT_CUTOFF = 0.9999

_STATUS_ORDER: Dict[SubjectStatus, int] = {
    SubjectStatus.HIT: 0,
    SubjectStatus.REVIEW: 1,
    SubjectStatus.CLEAR: 2,
}


def _normalize(value: str) -> str:
    """Lowercase, strip punctuation and collapse whitespace for comparison."""

    lowered = (value or "").strip().lower()
    stripped = _PUNCT.sub(" ", lowered)
    return _WS.sub(" ", stripped).strip()


def _jaro(s1: str, s2: str) -> float:
    """Jaro similarity between two strings in [0, 1]."""

    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if len1 == 0 or len2 == 0:
        return 0.0
    match_distance = max(len1, len2) // 2 - 1
    if match_distance < 0:
        match_distance = 0
    s1_matches = [False] * len1
    s2_matches = [False] * len2
    matches = 0
    for i in range(len1):
        start = max(0, i - match_distance)
        end = min(i + match_distance + 1, len2)
        for j in range(start, end):
            if s2_matches[j] or s1[i] != s2[j]:
                continue
            s1_matches[i] = True
            s2_matches[j] = True
            matches += 1
            break
    if matches == 0:
        return 0.0
    transpositions = 0
    k = 0
    for i in range(len1):
        if not s1_matches[i]:
            continue
        while not s2_matches[k]:
            k += 1
        if s1[i] != s2[k]:
            transpositions += 1
        k += 1
    transpositions //= 2
    return (
        matches / len1
        + matches / len2
        + (matches - transpositions) / matches
    ) / 3.0


def _jaro_winkler(
    s1: str, s2: str, prefix_weight: float = 0.1, max_prefix: int = 4
) -> float:
    """Jaro-Winkler similarity favouring common prefixes."""

    base = _jaro(s1, s2)
    prefix = 0
    for a, b in zip(s1, s2):
        if a != b:
            break
        prefix += 1
        if prefix == max_prefix:
            break
    return base + prefix * prefix_weight * (1.0 - base)


def _token_sort_ratio(s1: str, s2: str) -> float:
    """SequenceMatcher ratio over token-sorted strings (word-order invariant)."""

    a = " ".join(sorted(s1.split()))
    b = " ".join(sorted(s2.split()))
    return SequenceMatcher(None, a, b).ratio()


def _similarity(a: str, b: str) -> float:
    """Composite name similarity: best of Jaro-Winkler, ratio and token-sort."""

    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    return max(
        _jaro_winkler(a, b),
        SequenceMatcher(None, a, b).ratio(),
        _token_sort_ratio(a, b),
    )


def _as_score(value: float) -> Decimal:
    """Quantise a raw float similarity to a 4-dp Decimal score."""

    return Decimal(str(value)).quantize(_SCORE_Q, rounding=ROUND_HALF_UP)


def _best_pair(
    subject: ScreeningSubject, entry: WatchlistEntry
) -> Tuple[float, str, str]:
    """Best similarity, matched name and tier over all name/alias combinations."""

    subj_names = [(_normalize(subject.name), False)] + [
        (_normalize(a), True) for a in subject.aliases if a
    ]
    entry_names = [(_normalize(entry.name), False)] + [
        (_normalize(a), True) for a in entry.aliases if a
    ]

    best_score = 0.0
    matched_name = entry.name
    exact_primary = False
    exact_alias = False

    for sn, subj_is_alias in subj_names:
        if not sn:
            continue
        for en, entry_is_alias in entry_names:
            if not en:
                continue
            score = _similarity(sn, en)
            if score > best_score:
                best_score = score
                matched_name = en
            if score >= _EXACT_CUTOFF:
                if not subj_is_alias and not entry_is_alias:
                    exact_primary = True
                else:
                    exact_alias = True

    if exact_primary:
        tier = "EXACT"
    elif exact_alias:
        tier = "ALIAS"
    else:
        tier = "FUZZY"
    return best_score, matched_name, tier


def _disambiguate(
    subject: ScreeningSubject, entry: WatchlistEntry, enabled: bool
) -> Tuple[bool, str]:
    """Return (disambiguated, reason) using DOB / country / entity-type signals."""

    if not enabled:
        return False, ""
    if subject.dob and entry.dob and _normalize(subject.dob) != _normalize(entry.dob):
        return True, "dob-mismatch"
    if (
        subject.country
        and entry.country
        and _normalize(subject.country) != _normalize(entry.country)
    ):
        return True, "country-mismatch"
    if (
        subject.entity_type
        and entry.entity_type
        and _normalize(subject.entity_type) != _normalize(entry.entity_type)
    ):
        return True, "entity-type-mismatch"
    return False, ""


def screen_subject(
    subject: ScreeningSubject,
    entries: List[WatchlistEntry],
    settings: Settings,
) -> SubjectScreen:
    """Screen one subject against all entries and classify the outcome."""

    review = settings.review_threshold
    match_t = settings.match_threshold
    matches: List[Match] = []

    for entry in entries:
        raw, matched_name, tier = _best_pair(subject, entry)
        score = _as_score(raw)
        if score < review:
            continue
        disambiguated, reason = _disambiguate(
            subject, entry, settings.dob_disambiguation
        )
        matches.append(
            Match(
                entry_id=entry.entry_id,
                list_source=entry.list_source,
                program=entry.program,
                match_tier=tier,
                score=score,
                matched_name=matched_name,
                on_active_list=entry.active,
                disambiguated=disambiguated,
                disambiguation_reason=reason,
            )
        )

    effective = [m for m in matches if not m.disambiguated]
    if any(m.on_active_list and m.score >= match_t for m in effective):
        status = SubjectStatus.HIT
    elif effective:
        status = SubjectStatus.REVIEW
    else:
        status = SubjectStatus.CLEAR

    matches.sort(key=lambda m: (-m.score, m.list_source, m.entry_id))
    top_score = matches[0].score if matches else Decimal("0.0000")

    return SubjectScreen(
        subject_id=subject.subject_id,
        name=subject.name,
        status=status,
        top_score=top_score,
        match_count=len(matches),
        disambiguated_count=sum(1 for m in matches if m.disambiguated),
        matches=matches,
    )


def screen_subjects(
    batch: WatchlistBatch, settings: Settings
) -> List[SubjectScreen]:
    """Screen every subject in the batch, worst status first."""

    screens = [screen_subject(s, batch.entries, settings) for s in batch.subjects]
    screens.sort(
        key=lambda s: (_STATUS_ORDER[s.status], -s.top_score, s.subject_id)
    )
    return screens


def list_freshness(
    entries: List[WatchlistEntry], settings: Settings
) -> List[ListFreshness]:
    """Compute per-source refresh recency and flag lists stale beyond the SLA."""

    sla = settings.list_freshness_sla_hours
    by_source: Dict[str, List[WatchlistEntry]] = {}
    for entry in entries:
        by_source.setdefault(entry.list_source, []).append(entry)

    out: List[ListFreshness] = []
    for source, items in by_source.items():
        hours = [max(0, e.published_hours_ago) for e in items]
        oldest = max(hours) if hours else 0
        newest = min(hours) if hours else 0
        out.append(
            ListFreshness(
                list_source=source,
                entry_count=len(items),
                oldest_hours=oldest,
                newest_hours=newest,
                stale=newest >= sla,
            )
        )
    out.sort(key=lambda f: (0 if f.stale else 1, -f.newest_hours, f.list_source))
    return out
