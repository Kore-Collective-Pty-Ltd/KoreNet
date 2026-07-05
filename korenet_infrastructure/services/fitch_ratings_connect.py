"""Fitch Ratings Connect API Integration - Production Implementation
Fitch Connect API: https://www.fitchconnect.com/api
Requires: API Key, Secret Key from Fitch Solutions
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import os
import uuid
import hashlib
import hmac
import json
import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import requests
from requests.auth import HTTPBasicAuth


@dataclass
class FitchRating:
    """Fitch credit rating data model"""
    entity_id: str
    entity_name: str
    entity_type: str  # 'sovereign', 'corporate', 'financial_institution', 'structured_finance'
    rating_type: str  # 'long_term_issuer_default', 'short_term_issuer_default', 'viability'
    rating: str  # AAA, AA+, AA, AA-, A+, A, A-, BBB+, BBB, BBB-, BB+, BB, BB-, B+, B, B-, CCC, CC, C, RD, D
    outlook: str  # 'Positive', 'Stable', 'Negative', 'Evolving'
    watch_status: Optional[str] = None  # 'Positive', 'Negative', 'Evolving'
    rating_date: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    country: Optional[str] = None
    sector: Optional[str] = None
    rating_id: str = field(default_factory=lambda: f"FITCH-{uuid.uuid4().hex[:12].upper()}")
    retrieved_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    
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
            "retrieved_at": self.retrieved_at,
            "source": "Fitch Ratings"
        }


class FitchRatingsConnect:
    """Fitch Connect API Client - Production Implementation"""
    
    BASE_URL = "https://api.fitchconnect.com/v1"
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        use_sandbox: bool = False
    ):
        """Initialize Fitch Connect client
        
        Args:
            api_key: Fitch Connect API Key (from Azure KeyVault or env)
            api_secret: Fitch Connect API Secret (from Azure KeyVault or env)
            use_sandbox: Use Fitch sandbox environment for testing
        """
        self.api_key = api_key or os.getenv("FITCH_API_KEY")
        self.api_secret = api_secret or os.getenv("FITCH_API_SECRET")
        self.use_sandbox = use_sandbox
        
        if use_sandbox:
            self.BASE_URL = "https://api-sandbox.fitchconnect.com/v1"
            
        self._session = requests.Session()
        self._session.auth = HTTPBasicAuth(self.api_key or "", self.api_secret or "")
        self._ratings_cache: Dict[str, FitchRating] = {}
        
    def _sign_request(self, method: str, endpoint: str, payload: Optional[Dict] = None) -> Dict[str, str]:
        """Generate HMAC signature for Fitch API request"""
        timestamp = datetime.now(timezone.utc).isoformat()
        
        # Create signature string
        signature_string = f"{method}:{endpoint}:{timestamp}"
        if payload:
            signature_string += f":{json.dumps(payload, sort_keys=True)}"
            
        # Generate HMAC-SHA256 signature
        signature = hmac.new(
            (self.api_secret or "").encode('utf-8'),
            signature_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return {
            "X-Fitch-API-Key": self.api_key or "",
            "X-Fitch-Timestamp": timestamp,
            "X-Fitch-Signature": signature,
            "Content-Type": "application/json"
        }
    
    def get_entity_rating(
        self,
        entity_id: str,
        rating_type: str = "long_term_issuer_default"
    ) -> Optional[FitchRating]:
        """Get current credit rating for an entity
        
        Args:
            entity_id: Fitch entity identifier or legal entity name
            rating_type: Type of rating to retrieve
            
        Returns:
            FitchRating object or None if not found
        """
        try:
            endpoint = f"/ratings/entity/{entity_id}"
            headers = self._sign_request("GET", endpoint)
            
            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                params={"rating_type": rating_type},
                timeout=30
            )
            response.raise_for_status()
            
            data = response.json()
            
            # Parse Fitch API response
            if data.get("ratings"):
                rating_data = data["ratings"][0]
                rating = FitchRating(
                    entity_id=entity_id,
                    entity_name=data.get("entity_name", ""),
                    entity_type=data.get("entity_type", ""),
                    rating_type=rating_type,
                    rating=rating_data.get("rating", ""),
                    outlook=rating_data.get("outlook", "Stable"),
                    watch_status=rating_data.get("watch_status"),
                    rating_date=rating_data.get("rating_date", ""),
                    country=data.get("country"),
                    sector=data.get("sector")
                )
                
                # Cache the rating
                self._ratings_cache[entity_id] = rating
                return rating
                
            return None
            
        except requests.RequestException as e:
            print(f"Fitch API Error: {str(e)}")
            return None
    
    def get_korenet_rating(self) -> Optional[FitchRating]:
        """Get KoreNet's Fitch credit rating
        
        Returns:
            FitchRating for KoreNet or None if not rated
        """
        # Try multiple identifiers
        identifiers = [
            "KORENET_PRIMARY_SERVER",
            "KoreNet",
            "Kore Collective Pty Ltd",
            "KOREZAMIXXX"  # SWIFT BIC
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
        min_rating: Optional[str] = None
    ) -> List[FitchRating]:
        """Search for ratings matching criteria
        
        Args:
            entity_name: Entity name to search for
            country: ISO country code
            sector: Industry sector
            min_rating: Minimum rating threshold
            
        Returns:
            List of matching FitchRating objects
        """
        try:
            endpoint = "/ratings/search"
            params = {}
            
            if entity_name:
                params["entity_name"] = entity_name
            if country:
                params["country"] = country
            if sector:
                params["sector"] = sector
            if min_rating:
                params["min_rating"] = min_rating
                
            headers = self._sign_request("GET", endpoint)
            
            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                params=params,
                timeout=30
            )
            response.raise_for_status()
            
            data = response.json()
            ratings = []
            
            for item in data.get("results", []):
                rating = FitchRating(
                    entity_id=item.get("entity_id", ""),
                    entity_name=item.get("entity_name", ""),
                    entity_type=item.get("entity_type", ""),
                    rating_type=item.get("rating_type", "long_term_issuer_default"),
                    rating=item.get("rating", ""),
                    outlook=item.get("outlook", "Stable"),
                    watch_status=item.get("watch_status"),
                    rating_date=item.get("rating_date", ""),
                    country=item.get("country"),
                    sector=item.get("sector")
                )
                ratings.append(rating)
                
            return ratings
            
        except requests.RequestException as e:
            print(f"Fitch API Search Error: {str(e)}")
            return []
    
    def get_sovereign_ratings(self, country_code: str = "ZA") -> List[FitchRating]:
        """Get sovereign credit ratings for a country
        
        Args:
            country_code: ISO 3166-1 alpha-2 country code (default: ZA for South Africa)
            
        Returns:
            List of sovereign ratings
        """
        return self.search_ratings(
            country=country_code,
            entity_name=None,
            sector="Sovereign"
        )
    
    def get_counterparty_rating(self, counterparty_name: str) -> Optional[FitchRating]:
        """Get credit rating for a counterparty/trading partner
        
        Args:
            counterparty_name: Legal name of counterparty
            
        Returns:
            FitchRating or None
        """
        return self.get_entity_rating(counterparty_name)
    
    def get_cached_ratings(self) -> List[FitchRating]:
        """Get all cached ratings"""
        return list(self._ratings_cache.values())
    
    def health_check(self) -> Dict[str, Any]:
        """Check API connectivity and credentials"""
        try:
            endpoint = "/health"
            headers = self._sign_request("GET", endpoint)
            
            response = self._session.get(
                f"{self.BASE_URL}{endpoint}",
                headers=headers,
                timeout=10
            )
            
            return {
                "status": "healthy" if response.status_code == 200 else "unhealthy",
                "status_code": response.status_code,
                "api_version": response.json().get("version", "unknown"),
                "authenticated": True if self.api_key else False,
                "environment": "sandbox" if self.use_sandbox else "production"
            }
            
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "authenticated": True if self.api_key else False,
                "environment": "sandbox" if self.use_sandbox else "production"
            }
