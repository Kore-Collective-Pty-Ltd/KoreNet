"""Global bank handoff matrix for the QSM relay.

The matrix is routing metadata only: it selects candidate edge ingresses and
records corridor/handoff policy. It never authorizes, signs, mutates, or
executes a financial instruction. Unknown or disabled routes fail closed when
policy requires it; otherwise the legacy peer-pattern fallback is preserved.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

SCHEMA = "korenet.qsm-handoff-matrix.v1"
DEFAULT_MATRIX_PATH = Path(__file__).with_name("global_bank_handoff_matrix.json")


class HandoffMatrixError(RuntimeError):
    """Raised when the matrix itself is invalid or unavailable."""


class HandoffRejected(RuntimeError):
    """Raised when policy forbids a requested handoff route."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class RouteResolution:
    target_bic: str
    target_slug: str
    bank_key: str
    region: str
    handoff_state: str
    matrix_hit: bool
    urls: Tuple[str, ...]
    route_source: str
    corridors: Tuple[Dict[str, Any], ...]

    def public_dict(self) -> Dict[str, Any]:
        return {
            "targetBic": self.target_bic,
            "targetSlug": self.target_slug,
            "bankKey": self.bank_key,
            "region": self.region,
            "handoffState": self.handoff_state,
            "matrixHit": self.matrix_hit,
            "routeSource": self.route_source,
            "peerCandidates": len(self.urls),
            "corridors": list(self.corridors),
        }


class HandoffMatrix:
    def __init__(self, document: Dict[str, Any], path: Path) -> None:
        self.document = document
        self.path = path
        self.version = str(document.get("version", "0"))
        self.defaults = dict(document.get("defaults") or {})
        self.regions = {
            str(r.get("region") or "").upper(): dict(r)
            for r in document.get("regions", [])
            if r.get("region")
        }
        self.banks: Dict[str, Dict[str, Any]] = {}
        self.slugs: Dict[str, str] = {}
        for bank in document.get("banks", []):
            bic = str(bank.get("bic") or "").upper()
            slug = str(bank.get("slug") or "").lower()
            if not bic or not slug:
                raise HandoffMatrixError(f"bank entry in {path} requires bic and slug")
            if not re.fullmatch(r"[A-Z0-9]{8}([A-Z0-9]{3})?", bic):
                raise HandoffMatrixError(f"invalid BIC in handoff matrix: {bic}")
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", slug):
                raise HandoffMatrixError(f"invalid edge slug in handoff matrix: {slug}")
            if bic in self.banks or slug in self.slugs:
                raise HandoffMatrixError(f"duplicate bank route for {bic}/{slug}")
            self.banks[bic] = dict(bank)
            self.slugs[slug] = bic
            for alias in bank.get("slugAliases") or []:
                alias = str(alias).lower()
                if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", alias):
                    raise HandoffMatrixError(
                        f"invalid edge slug alias in handoff matrix: {alias}"
                    )
                if alias in self.slugs:
                    raise HandoffMatrixError(f"duplicate bank route alias for {alias}")
                self.slugs[alias] = bic

    @classmethod
    def load(cls, path: Optional[Path] = None) -> "HandoffMatrix":
        matrix_path = path or Path(
            os.environ.get("QSM_HANDOFF_MATRIX_PATH", str(DEFAULT_MATRIX_PATH))
        )
        try:
            document = json.loads(matrix_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise HandoffMatrixError(
                f"handoff matrix not found: {matrix_path}"
            ) from exc
        except json.JSONDecodeError as exc:
            raise HandoffMatrixError(
                f"handoff matrix is not valid JSON: {exc}"
            ) from exc
        if document.get("schema") != SCHEMA:
            raise HandoffMatrixError(f"handoff matrix schema must be {SCHEMA}")
        return cls(document, matrix_path)

    def _patterns(self, value: Any) -> List[str]:
        if isinstance(value, str):
            return [p.strip() for p in value.split(";") if p.strip()]
        if isinstance(value, list):
            return [str(p).strip() for p in value if str(p).strip()]
        return []

    @staticmethod
    def _dedupe(patterns: Iterable[str]) -> Tuple[str, ...]:
        seen = set()
        out = []
        for pattern in patterns:
            if pattern not in seen:
                seen.add(pattern)
                out.append(pattern)
        return tuple(out)

    def lookup(self, bic: str, slug: str = "") -> Optional[Dict[str, Any]]:
        normalized_bic = bic.upper()
        normalized_slug = slug.lower()
        if normalized_bic in self.banks:
            return self.banks[normalized_bic]
        mapped = self.slugs.get(normalized_slug)
        return self.banks.get(mapped) if mapped else None

    def resolve(
        self,
        bic: str,
        slug: str,
        envelope_path: str,
        legacy_patterns: Iterable[str],
    ) -> RouteResolution:
        target_bic = bic.upper()
        bank = self.lookup(target_bic, slug)
        matrix_hit = bank is not None
        if bank:
            target_slug = str(bank.get("slug") or slug or target_bic).lower()
            state = str(bank.get("handoffState") or "active").lower()
            if state != "active":
                raise HandoffRejected(
                    "HANDOFF_DISABLED",
                    f"{target_bic} handoff state is {state}",
                )
            bank_key = str(bank.get("bankKey") or target_slug)
            region = str(bank.get("region") or "").upper()
            corridors = tuple(
                dict(c) for c in bank.get("corridors", []) if isinstance(c, dict)
            )
            bank_patterns = self._patterns(bank.get("peerPatterns"))
        else:
            target_slug = (slug or target_bic).lower()
            state = "unregistered"
            bank_key = target_slug
            region = ""
            corridors = tuple()
            bank_patterns = []
            if str(
                self.defaults.get("unknownBankPolicy", "legacy-peer-patterns")
            ).lower() in (
                "deny",
                "fail-closed",
                "fail_closed",
            ):
                raise HandoffRejected(
                    "BANK_NOT_IN_HANDOFF_MATRIX",
                    f"{target_bic} is not registered in the QSM handoff matrix",
                )
        region_doc = self.regions.get(region, {})
        patterns = self._dedupe(
            bank_patterns
            + self._patterns(region_doc.get("peerPatterns"))
            + list(legacy_patterns)
            + self._patterns(self.defaults.get("peerPatterns"))
        )
        if not patterns:
            raise HandoffMatrixError("no peer patterns available for QSM handoff")
        urls = self._dedupe(
            pattern.replace("{bic}", target_bic.lower()).replace("{slug}", target_slug)
            + envelope_path
            for pattern in patterns
        )
        source = (
            "bank"
            if bank_patterns
            else "region" if region_doc.get("peerPatterns") else "legacy/default"
        )
        return RouteResolution(
            target_bic=target_bic,
            target_slug=target_slug,
            bank_key=bank_key,
            region=region,
            handoff_state=state,
            matrix_hit=matrix_hit,
            urls=urls,
            route_source=source,
            corridors=corridors,
        )

    def summary(self) -> Dict[str, Any]:
        states: Dict[str, int] = {}
        for bank in self.banks.values():
            state = str(bank.get("handoffState") or "active").lower()
            states[state] = states.get(state, 0) + 1
        return {
            "schema": SCHEMA,
            "version": self.version,
            "path": str(self.path),
            "regions": len(self.regions),
            "banks": len(self.banks),
            "states": states,
            "unknownBankPolicy": self.defaults.get(
                "unknownBankPolicy", "legacy-peer-patterns"
            ),
        }


_MATRIX_CACHE: Dict[Tuple[str, int], HandoffMatrix] = {}


def matrix_path() -> Path:
    return Path(os.environ.get("QSM_HANDOFF_MATRIX_PATH", str(DEFAULT_MATRIX_PATH)))


def get_matrix() -> HandoffMatrix:
    path = matrix_path()
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        stamp = -1
    key = (str(path), stamp)
    if key not in _MATRIX_CACHE:
        _MATRIX_CACHE.clear()
        _MATRIX_CACHE[key] = HandoffMatrix.load(path)
    return _MATRIX_CACHE[key]


def clear_matrix_cache() -> None:
    _MATRIX_CACHE.clear()
