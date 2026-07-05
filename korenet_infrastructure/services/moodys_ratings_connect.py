"""Moody's Ratings API Integration - Production Implementation
Moody's Analytics API: https://www.moodys.com/web/en/us/capabilities/company-reference-data.html
Requires: API Key, Secret Key from Moody's Analytics
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import hashlib
import hmac
import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from requests.auth import HTTPBasicAuth

# ─── Moody's Rating Scale ────────────────────────────────────────────────────
# Investment Grade: Aaa, Aa1, Aa2, Aa3, A1, A2, A3, Baa1, Baa2, Baa3
# Speculative Grade: Ba1, Ba2, Ba3, B1, B2, B3, Caa1, Caa2, Caa3, Ca, C
MOODYS_RATING_SCALE = [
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
    "Ba1",
    "Ba2",
    "Ba3",
    "B1",
    "B2",
    "B3",
    "Caa1",
    "Caa2",
    "Caa3",
    "Ca",
    "C",
]

MOODYS_OUTLOOK_VALUES = ["Positive", "Stable", "Negative", "Developing", "RUR"]
MOODYS_REVIEW_VALUES = [
    "Review for Upgrade",
    "Review for Downgrade",
    "Review Direction Uncertain",
]

# ─── Moody's ↔ S&P Equivalence Map ──────────────────────────────────────────
MOODYS_TO_SP_MAP = {
    "Aaa": "AAA",
    "Aa1": "AA+",
    "Aa2": "AA",
    "Aa3": "AA-",
    "A1": "A+",
    "A2": "A",
    "A3": "A-",
    "Baa1": "BBB+",
    "Baa2": "BBB",
    "Baa3": "BBB-",
    "Ba1": "BB+",
    "Ba2": "BB",
    "Ba3": "BB-",
    "B1": "B+",
    "B2": "B",
    "B3": "B-",
    "Caa1": "CCC+",
    "Caa2": "CCC",
    "Caa3": "CCC-",
    "Ca": "CC",
    "C": "C",
}


@dataclass
class MoodysRating:
    """Moody's credit rating data model"""

    entity_id: str
    entity_name: str
    entity_type: str  # 'sovereign', 'corporate', 'financial_institution', 'sub_sovereign', 'structured_finance'
    rating_type: str  # 'long_term_issuer', 'short_term_issuer', 'senior_unsecured', 'baseline_credit_assessment'
    rating: str  # Aaa through C
    outlook: str  # 'Positive', 'Stable', 'Negative', 'Developing', 'RUR'
    review_status: Optional[str] = (
        None  # 'Review for Upgrade', 'Review for Downgrade', etc.
    )
    rating_date: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    country: Optional[str] = None
    sector: Optional[str] = None
    analyst_name: Optional[str] = None
    rating_action: Optional[str] = (
        None  # 'New', 'Upgrade', 'Downgrade', 'Affirmed', 'Withdrawn', 'Placed on Review'
    )
    loss_given_default: Optional[str] = None  # LGD assessment
    rating_id: str = field(
        default_factory=lambda: f"MOODYS-{uuid.uuid4().hex[:12].upper()}"
    )
    retrieved_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rating_id": self.rating_id,
            "entity_id": self.entity_id,
            "entity_name": self.entity_name,
            "entity_type": self.entity_type,
            "rating_type": self.rating_type,
            "rating": self.rating,
            "outlook": self.outlook,
            "review_status": self.review_status,
            "rating_date": self.rating_date,
            "country": self.country,
            "sector": self.sector,
            "analyst_name": self.analyst_name,
            "rating_action": self.rating_action,
            "loss_given_default": self.loss_given_default,
            "retrieved_at": self.retrieved_at,
            "source": "Moody's Ratings",
            "sp_equivalent": MOODYS_TO_SP_MAP.get(self.rating, "NR"),
            "is_investment_grade": self.rating in MOODYS_RATING_SCALE[:10],
        }


class MoodysRatingsConnect:
    """Moody's Analytics API Client - Production Implementation"""

    BASE_URL = "https://api.moodys.com/research/v2"

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        use_sandbox: bool = False,
    ):
        """Initialize Moody's client

        Args:
            api_key: Moody's API Key (from Azure KeyVault or env)
            api_secret: Moody's API Secret (from Azure KeyVault or env)
            use_sandbox: Use Moody's sandbox environment for testing
        """
        self.api_key = api_key or os.getenv("MOODYS_API_KEY")
        self.api_secret = api_secret or os.getenv("MOODYS_API_SECRET")
        self.use_sandbox = use_sandbox

        if use_sandbox:
            self.BASE_URL = "https://api-sandbox.moodys.com/research/v2"

        self._session = requests.Session()
        self._session.auth = HTTPBasicAuth(self.api_key or "", self.api_secret or "")
        self._session.headers.update(
            {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Moodys-API-Version": "2.0",
            }
        )
        self._ratings_cache: Dict[str, MoodysRating] = {}

    def _sign_request(
        self, method: str, endpoint: str, payload: Optional[Dict] = None
    ) -> Dict[str, str]:
        """Generate HMAC signature for Moody's API request"""
        timestamp = datetime.now(timezone.utc).isoformat()

        signature_string = f"{method}:{endpoint}:{timestamp}"
        if payload:
            signature_string += f":{json.dumps(payload, sort_keys=True)}"

        signature = hmac.new(
            (self.api_secret or "").encode("utf-8"),
            signature_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return {
            "X-Moodys-API-Key": self.api_key or "",
            "X-Moodys-Timestamp": timestamp,
            "X-Moodys-Signature": signature,
            "Content-Type": "application/json",
        }

    def get_entity_rating(
        self,
        entity_id: str,
        rating_type: str = "long_term_issuer",
    ) -> Optional[MoodysRating]:
        """Get current Moody's credit rating for an entity

        Args:
            entity_id: Moody's entity identifier (Org ID) or legal entity name
            rating_type: Type of rating to retrieve

        Returns:
            MoodysRating object or None if not found
        """
        try:
            endpoint = f"/ratings/entity/{entity_id}"
            headers = self._sign_request("GET", endpoint)

            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                params={"ratingType": rating_type, "format": "json"},
                timeout=30,
            )
            response.raise_for_status()

            data = response.json()

            if data.get("ratings"):
                rating_data = data["ratings"][0]
                rating = MoodysRating(
                    entity_id=entity_id,
                    entity_name=data.get("entityName", ""),
                    entity_type=data.get("entityType", ""),
                    rating_type=rating_type,
                    rating=rating_data.get("rating", ""),
                    outlook=rating_data.get("outlook", "Stable"),
                    review_status=rating_data.get("reviewStatus"),
                    rating_date=rating_data.get("ratingDate", ""),
                    country=data.get("country"),
                    sector=data.get("sector"),
                    analyst_name=rating_data.get("leadAnalyst"),
                    rating_action=rating_data.get("ratingAction"),
                    loss_given_default=rating_data.get("lgdAssessment"),
                )
                self._ratings_cache[entity_id] = rating
                return rating

            return None

        except requests.RequestException as e:
            print(f"Moody's API Error: {e}")
            return None

    def get_korenet_rating(self) -> Optional[MoodysRating]:
        """Get KoreNet / Kore Collective Moody's credit rating

        Returns:
            MoodysRating for KoreNet or None if not rated
        """
        identifiers = [
            "KORENET_PRIMARY_SERVER",
            "KoreNet",
            "Kore Collective Pty Ltd",
            "KOREZAMIXXX",
        ]

        for entity_id in identifiers:
            rating = self.get_entity_rating(entity_id)
            if rating:
                return rating

        return None

    def search_ratings(
        self,
        entity_name: Optional[str] = None,
        country: Optional[str] = None,
        sector: Optional[str] = None,
        min_rating: Optional[str] = None,
        rating_action: Optional[str] = None,
    ) -> List[MoodysRating]:
        """Search for Moody's ratings matching criteria

        Args:
            entity_name: Entity name to search for
            country: ISO country code
            sector: Industry sector
            min_rating: Minimum rating threshold
            rating_action: Filter by rating action type

        Returns:
            List of matching MoodysRating objects
        """
        try:
            endpoint = "/ratings/search"
            params: Dict[str, str] = {}

            if entity_name:
                params["entityName"] = entity_name
            if country:
                params["country"] = country
            if sector:
                params["sector"] = sector
            if min_rating:
                params["minRating"] = min_rating
            if rating_action:
                params["ratingAction"] = rating_action

            headers = self._sign_request("GET", endpoint)

            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()

            data = response.json()
            ratings: List[MoodysRating] = []

            for item in data.get("results", []):
                rating = MoodysRating(
                    entity_id=item.get("entityId", ""),
                    entity_name=item.get("entityName", ""),
                    entity_type=item.get("entityType", ""),
                    rating_type=item.get("ratingType", "long_term_issuer"),
                    rating=item.get("rating", ""),
                    outlook=item.get("outlook", "Stable"),
                    review_status=item.get("reviewStatus"),
                    rating_date=item.get("ratingDate", ""),
                    country=item.get("country"),
                    sector=item.get("sector"),
                    analyst_name=item.get("leadAnalyst"),
                    rating_action=item.get("ratingAction"),
                    loss_given_default=item.get("lgdAssessment"),
                )
                ratings.append(rating)

            return ratings

        except requests.RequestException as e:
            print(f"Moody's Search Error: {e}")
            return []

    def get_sovereign_ratings(self, country_code: str = "ZA") -> List[MoodysRating]:
        """Get Moody's sovereign credit ratings for a country

        Args:
            country_code: ISO 3166-1 alpha-2 country code (default: ZA for South Africa)

        Returns:
            List of sovereign ratings
        """
        return self.search_ratings(country=country_code, sector="Sovereign")

    def get_counterparty_rating(self, counterparty_name: str) -> Optional[MoodysRating]:
        """Get Moody's credit rating for a counterparty/trading partner

        Args:
            counterparty_name: Legal name of counterparty

        Returns:
            MoodysRating or None
        """
        return self.get_entity_rating(counterparty_name)

    def get_rating_history(
        self,
        entity_id: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> List[MoodysRating]:
        """Get historical Moody's rating changes for an entity

        Args:
            entity_id: Moody's entity identifier
            from_date: Start date ISO format
            to_date: End date ISO format

        Returns:
            List of historical rating records
        """
        try:
            endpoint = f"/ratings/entity/{entity_id}/history"
            params: Dict[str, str] = {}
            if from_date:
                params["fromDate"] = from_date
            if to_date:
                params["toDate"] = to_date

            headers = self._sign_request("GET", endpoint)
            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()

            data = response.json()
            history: List[MoodysRating] = []

            for item in data.get("ratingHistory", []):
                rating = MoodysRating(
                    entity_id=entity_id,
                    entity_name=data.get("entityName", ""),
                    entity_type=data.get("entityType", ""),
                    rating_type=item.get("ratingType", "long_term_issuer"),
                    rating=item.get("rating", ""),
                    outlook=item.get("outlook", "Stable"),
                    review_status=item.get("reviewStatus"),
                    rating_date=item.get("ratingDate", ""),
                    country=data.get("country"),
                    sector=data.get("sector"),
                    analyst_name=item.get("leadAnalyst"),
                    rating_action=item.get("ratingAction"),
                    loss_given_default=item.get("lgdAssessment"),
                )
                history.append(rating)

            return history

        except requests.RequestException as e:
            print(f"Moody's History Error: {e}")
            return []

    def get_cached_ratings(self) -> List[MoodysRating]:
        """Get all cached Moody's ratings"""
        return list(self._ratings_cache.values())

    def health_check(self) -> Dict[str, Any]:
        """Check Moody's API connectivity and credentials"""
        try:
            endpoint = "/health"
            headers = self._sign_request("GET", endpoint)

            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                timeout=10,
            )

            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "status_code": response.status_code,
                "api_version": response.json().get("version", "unknown"),
                "authenticated": bool(self.api_key),
                "environment": "sandbox" if self.use_sandbox else "production",
                "provider": "Moody's Ratings",
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "authenticated": bool(self.api_key),
                "environment": "sandbox" if self.use_sandbox else "production",
                "provider": "Moody's Ratings",
            }
