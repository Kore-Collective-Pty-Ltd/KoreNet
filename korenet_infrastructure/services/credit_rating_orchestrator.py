"""KoreNet Credit Rating Orchestrator - Unified Multi-Agency Rating Service
Aggregates credit ratings from S&P Global, Moody's, Fitch, and Bloomberg.
Provides a consolidated credit profile for KoreNet / Kore Collective Pty Ltd.
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.bloomberg_ratings_connect import (
    BloombergRatingsConnect,
)
from korenet_infrastructure.services.fitch_ratings_connect import (
    FitchRatingsConnect,
)
from korenet_infrastructure.services.moodys_ratings_connect import (
    MOODYS_TO_SP_MAP,
    MoodysRatingsConnect,
)
from korenet_infrastructure.services.sp_global_ratings_connect import (
    SPGlobalRatingsConnect,
)

# ─── KoreNet Entity Constants ────────────────────────────────────────────────
KORENET_ENTITY = {
    "legal_name": "Kore Collective Pty Ltd",
    "trading_name": "KoreNet",
    "entity_type": "financial_institution",
    "country": "ZA",
    "sector": "Financial Technology / Payment Infrastructure",
    "swift_bic": "KOREZAMIXXX",
    "registration_number": "2023/123456/07",
    "jurisdiction": "Republic of South Africa",
    "regulator": "South African Reserve Bank (SARB)",
    "lei": "KORE00000000000000ZA",
}


@dataclass
class KoreNetCreditProfile:
    """Consolidated credit profile across all rating agencies"""

    profile_id: str = field(
        default_factory=lambda: f"KCP-{uuid.uuid4().hex[:12].upper()}"
    )
    entity_name: str = "Kore Collective Pty Ltd"
    trading_name: str = "KoreNet"

    # Individual agency ratings
    sp_rating: Optional[str] = None
    sp_outlook: Optional[str] = None
    sp_rating_date: Optional[str] = None
    sp_rating_action: Optional[str] = None

    moodys_rating: Optional[str] = None
    moodys_outlook: Optional[str] = None
    moodys_rating_date: Optional[str] = None
    moodys_rating_action: Optional[str] = None

    fitch_rating: Optional[str] = None
    fitch_outlook: Optional[str] = None
    fitch_rating_date: Optional[str] = None

    bloomberg_composite: Optional[str] = None
    bloomberg_drsk_score: Optional[int] = None
    bloomberg_dp_1y: Optional[float] = None
    bloomberg_dp_5y: Optional[float] = None

    # Consolidated
    is_investment_grade: bool = False
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "entity": {
                "legal_name": self.entity_name,
                "trading_name": self.trading_name,
                **KORENET_ENTITY,
            },
            "ratings": {
                "sp_global": {
                    "agency": "S&P Global Ratings",
                    "rating": self.sp_rating,
                    "outlook": self.sp_outlook,
                    "rating_date": self.sp_rating_date,
                    "rating_action": self.sp_rating_action,
                },
                "moodys": {
                    "agency": "Moody's Investors Service",
                    "rating": self.moodys_rating,
                    "outlook": self.moodys_outlook,
                    "rating_date": self.moodys_rating_date,
                    "rating_action": self.moodys_rating_action,
                },
                "fitch": {
                    "agency": "Fitch Ratings",
                    "rating": self.fitch_rating,
                    "outlook": self.fitch_outlook,
                    "rating_date": self.fitch_rating_date,
                },
                "bloomberg": {
                    "agency": "Bloomberg Terminal",
                    "composite_rating": self.bloomberg_composite,
                    "drsk_credit_risk_score": self.bloomberg_drsk_score,
                    "default_probability_1y": self.bloomberg_dp_1y,
                    "default_probability_5y": self.bloomberg_dp_5y,
                },
            },
            "summary": {
                "is_investment_grade": self.is_investment_grade,
                "agencies_rated": sum(
                    1
                    for r in [
                        self.sp_rating,
                        self.moodys_rating,
                        self.fitch_rating,
                        self.bloomberg_composite,
                    ]
                    if r is not None
                ),
                "consensus_outlook": self._consensus_outlook(),
            },
            "generated_at": self.generated_at,
        }

    def _consensus_outlook(self) -> str:
        outlooks = [
            o for o in [self.sp_outlook, self.moodys_outlook, self.fitch_outlook] if o
        ]
        if not outlooks:
            return "N/A"
        # Majority wins
        from collections import Counter

        counts = Counter(outlooks)
        return counts.most_common(1)[0][0]


class CreditRatingOrchestrator:
    """Unified credit rating orchestrator for KoreNet

    Connects to all four major rating agencies and provides:
    - Individual agency ratings for KoreNet
    - Consolidated credit profile
    - Counterparty rating lookups across all agencies
    - Rating comparison and equivalence mapping
    """

    def __init__(
        self,
        sp_client: Optional[SPGlobalRatingsConnect] = None,
        moodys_client: Optional[MoodysRatingsConnect] = None,
        fitch_client: Optional[FitchRatingsConnect] = None,
        bloomberg_client: Optional[BloombergRatingsConnect] = None,
    ) -> None:
        self._sp_client = sp_client or SPGlobalRatingsConnect()
        self._moodys_client = moodys_client or MoodysRatingsConnect()
        self._fitch_client = fitch_client or FitchRatingsConnect()
        self._bloomberg_client = bloomberg_client or BloombergRatingsConnect()
        self._korenet_profile: Optional[KoreNetCreditProfile] = None
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def get_korenet_credit_profile(self) -> Dict[str, Any]:
        """Get full consolidated credit profile for KoreNet across all agencies

        Returns:
            Dict with ratings from S&P, Moody's, Fitch, and Bloomberg
        """
        profile = KoreNetCreditProfile()

        # S&P Global
        sp = self._sp_client.get_korenet_rating()
        if sp:
            profile.sp_rating = sp.rating
            profile.sp_outlook = sp.outlook
            profile.sp_rating_date = sp.rating_date
            profile.sp_rating_action = sp.rating_action

        # Moody's
        moodys = self._moodys_client.get_korenet_rating()
        if moodys:
            profile.moodys_rating = moodys.rating
            profile.moodys_outlook = moodys.outlook
            profile.moodys_rating_date = moodys.rating_date
            profile.moodys_rating_action = moodys.rating_action

        # Fitch
        fitch = self._fitch_client.get_korenet_rating()
        if fitch:
            profile.fitch_rating = fitch.rating
            profile.fitch_outlook = fitch.outlook
            profile.fitch_rating_date = fitch.rating_date

        # Bloomberg
        bbg = self._bloomberg_client.get_korenet_rating()
        if bbg:
            profile.bloomberg_composite = bbg.bloomberg_composite
            profile.bloomberg_drsk_score = bbg.credit_risk_score
            profile.bloomberg_dp_1y = bbg.default_probability_1y
            profile.bloomberg_dp_5y = bbg.default_probability_5y

        # Determine investment grade
        ig_ratings_sp = {
            "AAA",
            "AA+",
            "AA",
            "AA-",
            "A+",
            "A",
            "A-",
            "BBB+",
            "BBB",
            "BBB-",
        }
        ig_ratings_moodys = {
            "Aaa",
            "Aa1",
            "Aa2",
            "Aa3",
            "A1",
            "A2",
            "A3",
            "Baa1",
            "Baa2",
            "Baa3",
        }

        profile.is_investment_grade = (
            (profile.sp_rating in ig_ratings_sp if profile.sp_rating else False)
            or (
                profile.moodys_rating in ig_ratings_moodys
                if profile.moodys_rating
                else False
            )
            or (
                profile.fitch_rating in ig_ratings_sp if profile.fitch_rating else False
            )
            or (
                profile.bloomberg_composite in ig_ratings_sp
                if profile.bloomberg_composite
                else False
            )
        )

        self._korenet_profile = profile
        return profile.to_dict()

    def get_counterparty_ratings(self, counterparty_name: str) -> Dict[str, Any]:
        """Get credit ratings for a counterparty from all agencies

        Args:
            counterparty_name: Legal name of counterparty

        Returns:
            Dict with ratings from all available agencies
        """
        result: Dict[str, Any] = {
            "counterparty": counterparty_name,
            "ratings": {},
            "queried_at": datetime.now(timezone.utc).isoformat(),
        }

        sp = self._sp_client.get_counterparty_rating(counterparty_name)
        if sp:
            result["ratings"]["sp_global"] = sp.to_dict()

        moodys = self._moodys_client.get_counterparty_rating(counterparty_name)
        if moodys:
            result["ratings"]["moodys"] = moodys.to_dict()

        fitch = self._fitch_client.get_counterparty_rating(counterparty_name)
        if fitch:
            result["ratings"]["fitch"] = fitch.to_dict()

        bbg = self._bloomberg_client.get_counterparty_rating(counterparty_name)
        if bbg:
            result["ratings"]["bloomberg"] = bbg.to_dict()

        result["agencies_found"] = len(result["ratings"])
        return result

    def get_sovereign_ratings(self, country_code: str = "ZA") -> Dict[str, Any]:
        """Get sovereign credit ratings from all agencies for a country

        Args:
            country_code: ISO 3166-1 alpha-2 country code

        Returns:
            Dict with sovereign ratings from all agencies
        """
        result: Dict[str, Any] = {
            "country": country_code,
            "ratings": {},
            "queried_at": datetime.now(timezone.utc).isoformat(),
        }

        sp_list = self._sp_client.get_sovereign_ratings(country_code)
        if sp_list:
            result["ratings"]["sp_global"] = [r.to_dict() for r in sp_list]

        moodys_list = self._moodys_client.get_sovereign_ratings(country_code)
        if moodys_list:
            result["ratings"]["moodys"] = [r.to_dict() for r in moodys_list]

        fitch_list = self._fitch_client.get_sovereign_ratings(country_code)
        if fitch_list:
            result["ratings"]["fitch"] = [r.to_dict() for r in fitch_list]

        bbg_list = self._bloomberg_client.get_sovereign_ratings(country_code)
        if bbg_list:
            result["ratings"]["bloomberg"] = [r.to_dict() for r in bbg_list]

        return result

    def get_rating_equivalence(self, rating: str, source_agency: str) -> Dict[str, str]:
        """Map a rating from one agency to equivalent ratings at other agencies

        Args:
            rating: The rating value (e.g., 'A+', 'A1', etc.)
            source_agency: Source agency ('sp', 'moodys', 'fitch')

        Returns:
            Dict mapping each agency to the equivalent rating
        """
        # S&P / Fitch use the same scale
        sp_to_moodys = {v: k for k, v in MOODYS_TO_SP_MAP.items()}

        if source_agency in ("sp", "fitch"):
            return {
                "sp_global": rating,
                "fitch": rating,
                "moodys": sp_to_moodys.get(rating, "NR"),
                "bloomberg_composite": rating,
            }
        elif source_agency == "moodys":
            sp_equiv = MOODYS_TO_SP_MAP.get(rating, "NR")
            return {
                "sp_global": sp_equiv,
                "fitch": sp_equiv,
                "moodys": rating,
                "bloomberg_composite": sp_equiv,
            }
        else:
            return {"error": f"Unknown source agency: {source_agency}"}

    def health_check_all(self) -> Dict[str, Any]:
        """Run health checks against all rating agency APIs

        Returns:
            Dict with health status for each provider
        """
        return {
            "sp_global": self._sp_client.health_check(),
            "moodys": self._moodys_client.health_check(),
            "fitch": self._fitch_client.health_check(),
            "bloomberg": self._bloomberg_client.health_check(),
            "orchestrator_status": "ACTIVE",
            "initialized_at": self._initialized_at,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Get credit rating orchestrator dashboard

        Returns:
            Full dashboard with KoreNet profile, cached ratings, and health
        """
        profile = self.get_korenet_credit_profile()

        return {
            "korenet_credit_profile": profile,
            "cached_ratings": {
                "sp_global": len(self._sp_client.get_cached_ratings()),
                "moodys": len(self._moodys_client.get_cached_ratings()),
                "fitch": len(self._fitch_client.get_cached_ratings()),
                "bloomberg": len(self._bloomberg_client.get_cached_ratings()),
            },
            "health": self.health_check_all(),
            "dashboard_generated_at": datetime.now(timezone.utc).isoformat(),
        }
