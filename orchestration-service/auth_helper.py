"""
Authentication helper for KoreNet Orchestration Service
Handles JWT Bearer tokens and LICK HMAC signatures
"""

import hmac
import hashlib
import time
import os
import json
from typing import Dict

class AuthHelper:
    """Helper class for KoreNet authentication"""
    
    def __init__(self):
        self.jwt_token = os.getenv("JWT_SECRET", "")
        self.lick_hmac_key = os.getenv("LICK_HMAC_KEY", "")
    
    def get_auth_headers(self, body: Dict = None) -> Dict[str, str]:
        """
        Generate authentication headers for KoreNet API calls
        Includes both JWT Bearer token and LICK HMAC signature
        """
        headers = {
            "Content-Type": "application/json",
            "x-krpt-route": "orchestration"
        }
        
        if self.jwt_token:
            headers["Authorization"] = f"Bearer {self.jwt_token}"
        
        if self.lick_hmac_key and body:
            timestamp = str(int(time.time() * 1000))
            signature = self._generate_lick_signature(body, timestamp)
            headers["x-lick-ts"] = timestamp
            headers["x-lick-sig"] = signature
        
        return headers
    
    def _generate_lick_signature(self, body: Dict, timestamp: str) -> str:
        """
        Generate LICK HMAC-SHA256 signature
        Format: HMAC-SHA256(body_json + timestamp, secret_key)
        """
        body_json = json.dumps(body, separators=(',', ':'), sort_keys=True)
        canonical_string = f"{body_json}\n{timestamp}"
        
        signature = hmac.new(
            self.lick_hmac_key.encode('utf-8'),
            canonical_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return signature
