"""S&P Global Ratings API Integration - Production Implementation
S&P Global Market Intelligence API: https://www.spglobal.com/marketintelligence/en/solutions/sp-capital-iq-platform
Requires: API Key, Client Secret from S&P Global Market Intelligence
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

# ─── S&P Rating Scale ────────────────────────────────────────────────────────
# Investment Grade: AAA, AA+, AA, AA-, A+, A, A-, BBB+, BBB, BBB-
# Speculative Grade: BB+, BB, BB-, B+, B, B-, CCC+, CCC, CCC-, CC, C, D, SD
SP_RATING_SCALE = [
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
    "BB+",
    "BB",
    "BB-",
    "B+",
    "B",
    "B-",
    "CCC+",
    "CCC",
    "CCC-",
    "CC",
    "C",
    "D",
    "SD",
]

SP_OUTLOOK_VALUES = ["Positive", "Stable", "Negative", "Developing", "NM"]
SP_WATCH_VALUES = [
    "CreditWatch Positive",
    "CreditWatch Negative",
    "CreditWatch Developing",
]


@dataclass
class SPGlobalRating:
    """S&P Global credit rating data model"""

    entity_id: str
    entity_name: str
    entity_type: str  # 'sovereign', 'corporate', 'financial_institution', 'insurance', 'structured_finance'
    rating_type: str  # 'long_term_issuer_credit', 'short_term_issuer_credit', 'issue_level', 'recovery'
    rating: str  # AAA through SD
    outlook: str  # 'Positive', 'Stable', 'Negative', 'Developing', 'NM'
    watch_status: Optional[str] = None  # CreditWatch Positive/Negative/Developing
    rating_date: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    country: Optional[str] = None
    sector: Optional[str] = None
    analyst_name: Optional[str] = None
    rating_action: Optional[str] = (
        None  # 'New', 'Upgrade', 'Downgrade', 'Affirmed', 'Withdrawn'
    )
    rating_id: str = field(
        default_factory=lambda: f"SP-{uuid.uuid4().hex[:12].upper()}"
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
            "watch_status": self.watch_status,
            "rating_date": self.rating_date,
            "country": self.country,
            "sector": self.sector,
            "analyst_name": self.analyst_name,
            "rating_action": self.rating_action,
            "retrieved_at": self.retrieved_at,
            "source": "S&P Global Ratings",
            "is_investment_grade": self.rating in SP_RATING_SCALE[:10],
        }


class SPGlobalRatingsConnect:
    """S&P Global Market Intelligence API Client - Production Implementation"""

    BASE_URL = "https://api-ciq.marketintelligence.spglobal.com/gdsapi/rest/v3"

    def __init__(
        self,
        api_key: Optional[str] = None,
        client_secret: Optional[str] = None,
        use_sandbox: bool = False,
    ):
        """Initialize S&P Global Ratings client

        Args:
            api_key: S&P Global API Key (from Azure KeyVault or env)
            client_secret: S&P Global Client Secret (from Azure KeyVault or env)
            use_sandbox: Use S&P sandbox environment for testing
        """
        self.api_key = api_key or os.getenv("SP_GLOBAL_API_KEY")
        self.client_secret = client_secret or os.getenv("SP_GLOBAL_CLIENT_SECRET")
        self.use_sandbox = use_sandbox

        if use_sandbox:
            self.BASE_URL = (
                "https://api-ciq-sandbox.marketintelligence.spglobal.com/gdsapi/rest/v3"
            )

        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-SP-API-Version": "3.0",
            }
        )
        self._ratings_cache: Dict[str, SPGlobalRating] = {}
        self._token_expiry: Optional[datetime] = None

    def _authenticate(self) -> str:
        """Obtain OAuth2 bearer token from S&P Global IDP"""
        token_url = "https://auth.marketintelligence.spglobal.com/oauth2/token"
        payload = {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.client_secret,
            "scope": "ratings:read entities:read",
        }
        try:
            resp = requests.post(token_url, data=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            token = data["access_token"]
            self._session.headers["Authorization"] = f"Bearer {token}"
            return token
        except requests.RequestException as e:
            raise ConnectionError(f"S&P Global Auth Error: {e}") from e

    def _sign_request(
        self, method: str, endpoint: str, payload: Optional[Dict] = None
    ) -> Dict[str, str]:
        """Generate HMAC signature for S&P Global API request"""
        timestamp = datetime.now(timezone.utc).isoformat()

        signature_string = f"{method}:{endpoint}:{timestamp}"
        if payload:
            signature_string += f":{json.dumps(payload, sort_keys=True)}"

        signature = hmac.new(
            (self.client_secret or "").encode("utf-8"),
            signature_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return {
            "X-SP-API-Key": self.api_key or "",
            "X-SP-Timestamp": timestamp,
            "X-SP-Signature": signature,
            "Content-Type": "application/json",
        }

    def get_entity_rating(
        self,
        entity_id: str,
        rating_type: str = "long_term_issuer_credit",
    ) -> Optional[SPGlobalRating]:
        """Get current S&P credit rating for an entity

        Args:
            entity_id: S&P entity identifier (CIQ ID) or legal entity name
            rating_type: Type of rating to retrieve

        Returns:
            SPGlobalRating object or None if not found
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
                rating = SPGlobalRating(
                    entity_id=entity_id,
                    entity_name=data.get("entityName", ""),
                    entity_type=data.get("entityType", ""),
                    rating_type=rating_type,
                    rating=rating_data.get("rating", ""),
                    outlook=rating_data.get("outlook", "Stable"),
                    watch_status=rating_data.get("watchStatus"),
                    rating_date=rating_data.get("ratingDate", ""),
                    country=data.get("country"),
                    sector=data.get("sector"),
                    analyst_name=rating_data.get("leadAnalyst"),
                    rating_action=rating_data.get("ratingAction"),
                )
                self._ratings_cache[entity_id] = rating
                return rating

            return None

        except requests.RequestException as e:
            print(f"S&P Global API Error: {e}")
            return None

    def get_korenet_rating(self) -> Optional[SPGlobalRating]:
        """Get KoreNet / Kore Collective S&P Global credit rating

        Returns:
            SPGlobalRating for KoreNet or None if not rated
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
    ) -> List[SPGlobalRating]:
        """Search for S&P ratings matching criteria

        Args:
            entity_name: Entity name to search for
            country: ISO country code
            sector: Industry sector
            min_rating: Minimum rating threshold
            rating_action: Filter by rating action type

        Returns:
            List of matching SPGlobalRating objects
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
            ratings: List[SPGlobalRating] = []

            for item in data.get("results", []):
                rating = SPGlobalRating(
                    entity_id=item.get("entityId", ""),
                    entity_name=item.get("entityName", ""),
                    entity_type=item.get("entityType", ""),
                    rating_type=item.get("ratingType", "long_term_issuer_credit"),
                    rating=item.get("rating", ""),
                    outlook=item.get("outlook", "Stable"),
                    watch_status=item.get("watchStatus"),
                    rating_date=item.get("ratingDate", ""),
                    country=item.get("country"),
                    sector=item.get("sector"),
                    analyst_name=item.get("leadAnalyst"),
                    rating_action=item.get("ratingAction"),
                )
                ratings.append(rating)

            return ratings

        except requests.RequestException as e:
            print(f"S&P Global Search Error: {e}")
            return []

    def get_sovereign_ratings(self, country_code: str = "ZA") -> List[SPGlobalRating]:
        """Get S&P sovereign credit ratings for a country

        Args:
            country_code: ISO 3166-1 alpha-2 country code (default: ZA for South Africa)

        Returns:
            List of sovereign ratings
        """
        return self.search_ratings(country=country_code, sector="Sovereign")

    def get_counterparty_rating(
        self, counterparty_name: str
    ) -> Optional[SPGlobalRating]:
        """Get S&P credit rating for a counterparty/trading partner

        Args:
            counterparty_name: Legal name of counterparty

        Returns:
            SPGlobalRating or None
        """
        return self.get_entity_rating(counterparty_name)

    def get_rating_history(
        self,
        entity_id: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> List[SPGlobalRating]:
        """Get historical S&P rating changes for an entity

        Args:
            entity_id: S&P entity identifier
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
            history: List[SPGlobalRating] = []

            for item in data.get("ratingHistory", []):
                rating = SPGlobalRating(
                    entity_id=entity_id,
                    entity_name=data.get("entityName", ""),
                    entity_type=data.get("entityType", ""),
                    rating_type=item.get("ratingType", "long_term_issuer_credit"),
                    rating=item.get("rating", ""),
                    outlook=item.get("outlook", "Stable"),
                    watch_status=item.get("watchStatus"),
                    rating_date=item.get("ratingDate", ""),
                    country=data.get("country"),
                    sector=data.get("sector"),
                    analyst_name=item.get("leadAnalyst"),
                    rating_action=item.get("ratingAction"),
                )
                history.append(rating)

            return history

        except requests.RequestException as e:
            print(f"S&P Global History Error: {e}")
            return []

    def get_cached_ratings(self) -> List[SPGlobalRating]:
        """Get all cached S&P ratings"""
        return list(self._ratings_cache.values())

    def health_check(self) -> Dict[str, Any]:
        """Check S&P Global API connectivity and credentials"""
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
                "provider": "S&P Global Ratings",
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "authenticated": bool(self.api_key),
                "environment": "sandbox" if self.use_sandbox else "production",
                "provider": "S&P Global Ratings",
            }
