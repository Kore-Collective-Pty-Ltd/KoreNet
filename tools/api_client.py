import os
import time
import hmac
import hashlib
import json
import uuid
import requests
from typing import Dict, Any, Optional


class ApiClient:
    def __init__(self):
        # Prefer new KORE_* env names as fallbacks for base and auth
        self.base = (
            os.getenv("KORE_VAULT_ENDPOINT")
            or os.getenv("KORENET_API_BASE")
            or "https://api.korenet.cloud"
        ).rstrip("/")
        self.verify = str(os.getenv("KORENET_VERIFY_TLS", "1")).lower() not in (
            "0",
            "false",
            "no",
        )
        # Prefer KORE_API_KEY when present
        self.jwt = (
            os.getenv("KORE_API_KEY")
            or os.getenv("KORENET_VAULT_TRANSFER_TOKEN")
            or os.getenv("KORENET_PROD_TOKEN")
            or os.getenv("JWT_BEARER")
        )
        self.use_lick = False
        self.lick_key = None
        if not self.jwt and os.getenv("KORE_LICK_HMAC_KEY"):
            self._init_lick()

    def _headers(self, body: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        if not self.use_lick and self.jwt:
            return {
                "Authorization": f"Bearer {self.jwt}",
                "Content-Type": "application/json",
            }
        b = json.dumps(body or {}, separators=(",", ":"))
        ts = str(int(time.time()))
        sig = hmac.new(self.lick_key, (b + ts).encode(), hashlib.sha256).hexdigest()
        return {
            "content-type": "application/json",
            "x-lick-ts": ts,
            "x-lick-sig": sig,
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency_key": str(uuid.uuid4()),
        }

    def post_json(self, path: str, payload: Dict[str, Any]):
        url = path if path.startswith("http") else f"{self.base}{path}"
        r = requests.post(
            url,
            headers=self._headers(payload),
            json=payload,
            verify=self.verify,
            timeout=120,
        )
        if (
            r.status_code in (401, 403)
            and not self.use_lick
            and os.getenv("KORE_LICK_HMAC_KEY")
        ):
            self._init_lick()
            r = requests.post(
                url,
                headers=self._headers(payload),
                json=payload,
                verify=self.verify,
                timeout=120,
            )
        r.raise_for_status()
        if (
            str(r.headers.get("content-type", ""))
            .lower()
            .startswith("application/json")
        ):
            return r.json()
        return r.text

    def get_json(self, path: str):
        url = path if path.startswith("http") else f"{self.base}{path}"
        r = requests.get(url, headers=self._headers({}), verify=self.verify, timeout=60)
        r.raise_for_status()
        return r.json()

    def _init_lick(self):
        k = os.getenv("KORE_LICK_HMAC_KEY")
        if not k:
            raise RuntimeError("Missing KORE_LICK_HMAC_KEY for LICK auth")
        self.lick_key = k.encode()
        self.use_lick = True
