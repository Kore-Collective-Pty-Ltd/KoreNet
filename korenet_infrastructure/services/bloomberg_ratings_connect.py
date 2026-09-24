"""Bloomberg Terminal / Bloomberg Data License Ratings Integration - Production Implementation
Bloomberg B-PIPE & Data License API: https://www.bloomberg.com/professional/product/data-license/
Requires: Bloomberg B-PIPE credentials or Data License API Key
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

# ─── Bloomberg Composite Rating ──────────────────────────────────────────────
# Bloomberg produces a composite rating by combining S&P, Moody's, and Fitch
# It also distributes the individual agency ratings via BVAL/DRSK fields
BLOOMBERG_COMPOSITE_SCALE = [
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
    "DDD",
    "DD",
    "D",
]

BLOOMBERG_FIELD_MNEMONICS = {
    "composite": "RTG_BLOOMBERG_COMPOSITE",
    "sp_lt": "RTG_SP_LT_LC_ISSUER_CREDIT",
    "sp_st": "RTG_SP_ST_LC_ISSUER_CREDIT",
    "moodys_lt": "RTG_MOODY_LT_LC_DEBT_RATING",
    "moodys_st": "RTG_MOODY_ST_RATING",
    "fitch_lt": "RTG_FITCH_LT_LC_ISSUER_DEFAULT",
    "fitch_st": "RTG_FITCH_ST_LC_ISSUER_DEFAULT",
    "dbrs": "RTG_DBRS",
    "jcr": "RTG_JCR",
    "ri": "RTG_RAM",
}


@dataclass
class BloombergRating:
    """Bloomberg credit rating data model - aggregates all agency ratings"""

    entity_id: str
    entity_name: str
    entity_type: str  # 'sovereign', 'corporate', 'financial_institution', 'municipal', 'supranational'
    bloomberg_composite: str  # Bloomberg's own composite rating
    sp_rating: Optional[str] = None
    moodys_rating: Optional[str] = None
    fitch_rating: Optional[str] = None
    dbrs_rating: Optional[str] = None
    outlook: str = "Stable"
    country: Optional[str] = None
    sector: Optional[str] = None
    ticker: Optional[str] = None
    isin: Optional[str] = None
    lei: Optional[str] = None
    default_probability_1y: Optional[float] = None  # DRSK 1-year PD
    default_probability_5y: Optional[float] = None  # DRSK 5-year PD
    credit_risk_score: Optional[int] = None  # Bloomberg DRSK score 1-10
    rating_date: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    rating_id: str = field(
        default_factory=lambda: f"BBG-{uuid.uuid4().hex[:12].upper()}"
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
            "bloomberg_composite": self.bloomberg_composite,
            "sp_rating": self.sp_rating,
            "moodys_rating": self.moodys_rating,
            "fitch_rating": self.fitch_rating,
            "dbrs_rating": self.dbrs_rating,
            "outlook": self.outlook,
            "country": self.country,
            "sector": self.sector,
            "ticker": self.ticker,
            "isin": self.isin,
            "lei": self.lei,
            "default_probability_1y": self.default_probability_1y,
            "default_probability_5y": self.default_probability_5y,
            "credit_risk_score": self.credit_risk_score,
            "rating_date": self.rating_date,
            "retrieved_at": self.retrieved_at,
            "source": "Bloomberg Terminal",
            "is_investment_grade": self.bloomberg_composite
            in BLOOMBERG_COMPOSITE_SCALE[:10],
            "agency_consensus": self._compute_consensus(),
        }

    def _compute_consensus(self) -> Dict[str, Any]:
        """Compute consensus across all available agency ratings"""
        agencies = {}
        if self.sp_rating:
            agencies["S&P"] = self.sp_rating
        if self.moodys_rating:
            agencies["Moody's"] = self.moodys_rating
        if self.fitch_rating:
            agencies["Fitch"] = self.fitch_rating
        if self.dbrs_rating:
            agencies["DBRS"] = self.dbrs_rating

        return {
            "agencies_reporting": len(agencies),
            "ratings": agencies,
            "bloomberg_composite": self.bloomberg_composite,
        }


class BloombergRatingsConnect:
    """Bloomberg Data License / B-PIPE API Client - Production Implementation"""

    BASE_URL = "https://api.bloomberg.com/eap/catalogs/bbg/fields"
    BVAL_URL = "https://api.bloomberg.com/eap/catalogs/bbg/universes"

    def __init__(
        self,
        api_key: Optional[str] = None,
        client_secret: Optional[str] = None,
        use_sandbox: bool = False,
    ):
        """Initialize Bloomberg client

        Args:
            api_key: Bloomberg Data License API Key (from Azure KeyVault or env)
            client_secret: Bloomberg Client Secret (from Azure KeyVault or env)
            use_sandbox: Use Bloomberg BVAL sandbox
        """
        self.api_key = api_key or os.getenv("BLOOMBERG_API_KEY")
        self.client_secret = client_secret or os.getenv("BLOOMBERG_CLIENT_SECRET")
        self.use_sandbox = use_sandbox

        if use_sandbox:
            self.BASE_URL = "https://api-sandbox.bloomberg.com/eap/catalogs/bbg/fields"
            self.BVAL_URL = (
                "https://api-sandbox.bloomberg.com/eap/catalogs/bbg/universes"
            )

        self._session = requests.Session()
        self._session.headers.update(
            {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-Bloomberg-API-Version": "3.0",
            }
        )
        self._ratings_cache: Dict[str, BloombergRating] = {}

    def _sign_request(
        self, method: str, endpoint: str, payload: Optional[Dict] = None
    ) -> Dict[str, str]:
        """Generate HMAC signature for Bloomberg API request"""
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
            "X-Bloomberg-API-Key": self.api_key or "",
            "X-Bloomberg-Timestamp": timestamp,
            "X-Bloomberg-Signature": signature,
            "Content-Type": "application/json",
        }

    def get_entity_rating(
        self,
        entity_id: str,
        identifier_type: str = "TICKER",
    ) -> Optional[BloombergRating]:
        """Get Bloomberg composite and agency credit ratings for an entity

        Args:
            entity_id: Bloomberg identifier (ticker, ISIN, CUSIP, or BBG ID)
            identifier_type: Type of identifier: TICKER, ISIN, CUSIP, BBG_ID

        Returns:
            BloombergRating object or None if not found
        """
        try:
            endpoint = f"/data/ratings/{entity_id}"
            headers = self._sign_request("GET", endpoint)

            fields = [
                "RTG_BLOOMBERG_COMPOSITE",
                "RTG_SP_LT_LC_ISSUER_CREDIT",
                "RTG_MOODY_LT_LC_DEBT_RATING",
                "RTG_FITCH_LT_LC_ISSUER_DEFAULT",
                "RTG_DBRS",
                "CNTRY_OF_RISK",
                "INDUSTRY_SECTOR",
                "LONG_COMP_NAME",
                "ID_ISIN",
                "LEI",
                "BLOOMBERG_1Y_DEFAULT_PROB",
                "BLOOMBERG_5Y_DEFAULT_PROB",
                "DRSK_CREDIT_RISK_SCORE",
            ]

            response = self._session.get(
                f"{self.BASE_URL.replace('/fields', '')}/data/{entity_id}",
                headers=headers,
                params={
                    "identifierType": identifier_type,
                    "fields": ",".join(fields),
                },
                timeout=30,
            )
            response.raise_for_status()

            data = response.json()

            if data.get("data"):
                d = data["data"]
                rating = BloombergRating(
                    entity_id=entity_id,
                    entity_name=d.get("LONG_COMP_NAME", entity_id),
                    entity_type=d.get("INDUSTRY_SECTOR", "corporate"),
                    bloomberg_composite=d.get("RTG_BLOOMBERG_COMPOSITE", "NR"),
                    sp_rating=d.get("RTG_SP_LT_LC_ISSUER_CREDIT"),
                    moodys_rating=d.get("RTG_MOODY_LT_LC_DEBT_RATING"),
                    fitch_rating=d.get("RTG_FITCH_LT_LC_ISSUER_DEFAULT"),
                    dbrs_rating=d.get("RTG_DBRS"),
                    country=d.get("CNTRY_OF_RISK"),
                    sector=d.get("INDUSTRY_SECTOR"),
                    isin=d.get("ID_ISIN"),
                    lei=d.get("LEI"),
                    default_probability_1y=d.get("BLOOMBERG_1Y_DEFAULT_PROB"),
                    default_probability_5y=d.get("BLOOMBERG_5Y_DEFAULT_PROB"),
                    credit_risk_score=d.get("DRSK_CREDIT_RISK_SCORE"),
                )
                self._ratings_cache[entity_id] = rating
                return rating

            return None

        except requests.RequestException as e:
            print(f"Bloomberg API Error: {e}")
            return None

    def get_korenet_rating(self) -> Optional[BloombergRating]:
        """Get KoreNet / Kore Collective Bloomberg composite credit rating

        Returns:
            BloombergRating for KoreNet or None if not found
        """
        identifiers = [
            ("KORENET_PRIMARY_SERVER", "TICKER"),
            ("KoreNet", "TICKER"),
            ("Kore Collective Pty Ltd", "TICKER"),
            ("KOREZAMIXXX", "TICKER"),
        ]

        for entity_id, id_type in identifiers:
            rating = self.get_entity_rating(entity_id, identifier_type=id_type)
            if rating:
                return rating

        return None

    def search_ratings(
        self,
        entity_name: Optional[str] = None,
        country: Optional[str] = None,
        sector: Optional[str] = None,
        min_composite_rating: Optional[str] = None,
    ) -> List[BloombergRating]:
        """Search for Bloomberg ratings matching criteria

        Args:
            entity_name: Entity name to search for
            country: ISO country code
            sector: Bloomberg industry sector
            min_composite_rating: Minimum Bloomberg composite rating

        Returns:
            List of matching BloombergRating objects
        """
        try:
            endpoint = "/data/ratings/search"
            params: Dict[str, str] = {}

            if entity_name:
                params["entityName"] = entity_name
            if country:
                params["country"] = country
            if sector:
                params["sector"] = sector
            if min_composite_rating:
                params["minRating"] = min_composite_rating

            headers = self._sign_request("GET", endpoint)

            response = self._session.get(
                f"{self.BASE_URL.replace('/fields', '')}{endpoint}",
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()

            data = response.json()
            ratings: List[BloombergRating] = []

            for item in data.get("results", []):
                rating = BloombergRating(
                    entity_id=item.get("entityId", ""),
                    entity_name=item.get("entityName", ""),
                    entity_type=item.get("entityType", ""),
                    bloomberg_composite=item.get("compositeRating", "NR"),
                    sp_rating=item.get("spRating"),
                    moodys_rating=item.get("moodysRating"),
                    fitch_rating=item.get("fitchRating"),
                    dbrs_rating=item.get("dbrsRating"),
                    country=item.get("country"),
                    sector=item.get("sector"),
                    isin=item.get("isin"),
                    lei=item.get("lei"),
                    default_probability_1y=item.get("dp1y"),
                    default_probability_5y=item.get("dp5y"),
                    credit_risk_score=item.get("drskScore"),
                )
                ratings.append(rating)

            return ratings

        except requests.RequestException as e:
            print(f"Bloomberg Search Error: {e}")
            return []

    def get_sovereign_ratings(self, country_code: str = "ZA") -> List[BloombergRating]:
        """Get Bloomberg sovereign credit ratings for a country

        Args:
            country_code: ISO 3166-1 alpha-2 country code (default: ZA for South Africa)

        Returns:
            List of sovereign ratings
        """
        return self.search_ratings(country=country_code, sector="Sovereign")

    def get_counterparty_rating(
        self, counterparty_name: str
    ) -> Optional[BloombergRating]:
        """Get Bloomberg credit rating for a counterparty/trading partner

        Args:
            counterparty_name: Legal name or ticker of counterparty

        Returns:
            BloombergRating or None
        """
        return self.get_entity_rating(counterparty_name)

    def get_drsk_analysis(self, entity_id: str) -> Dict[str, Any]:
        """Get Bloomberg DRSK (Default Risk) analysis for an entity

        Args:
            entity_id: Bloomberg identifier

        Returns:
            DRSK analysis data
        """
        try:
            endpoint = f"/drsk/analysis/{entity_id}"
            headers = self._sign_request("GET", endpoint)

            response = self._session.get(
                f"{self.BASE_URL.replace('/fields', '')}{endpoint}",
                headers=headers,
                timeout=30,
            )
            response.raise_for_status()

            return response.json()

        except requests.RequestException as e:
            print(f"Bloomberg DRSK Error: {e}")
            return {"error": str(e)}

    def get_cached_ratings(self) -> List[BloombergRating]:
        """Get all cached Bloomberg ratings"""
        return list(self._ratings_cache.values())

    def health_check(self) -> Dict[str, Any]:
        """Check Bloomberg API connectivity and credentials"""
        try:
            endpoint = "/health"
            headers = self._sign_request("GET", endpoint)

            response = self._session.get(
                f"{self.BASE_URL.replace('/fields', '')}{endpoint}",
                headers=headers,
                timeout=10,
            )

            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "status_code": response.status_code,
                "api_version": response.json().get("version", "unknown"),
                "authenticated": bool(self.api_key),
                "environment": "sandbox" if self.use_sandbox else "production",
                "provider": "Bloomberg Terminal",
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "authenticated": bool(self.api_key),
                "environment": "sandbox" if self.use_sandbox else "production",
                "provider": "Bloomberg Terminal",
            }
