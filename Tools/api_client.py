import hashlib
import hmac
import json
import os
import time
import uuid
from typing import Any, Dict, Optional

import requests


class ApiClient:
    def __init__(self):
        self.base = os.environ["KORENET_API_URL"].rstrip("/")
        self.verify = str(os.environ.get("KORENET_VERIFY_TLS", "1")).lower() not in (
            "0",
            "false",
            "no",
        )
        self.jwt = (
            os.environ.get("KORE_API_KEY")
            or os.environ.get("KORENET_VAULT_TRANSFER_TOKEN")
            or os.environ.get("KORENET_PROD_TOKEN")
            or os.environ.get("JWT_BEARER")
        )
        self.use_lick = False
        self.lick_key = None
        if not self.jwt and os.environ.get("KORE_LICK_HMAC_KEY"):
            self._init_lick()

    def _headers(self, body: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
        h: Dict[str, str] = {
            "X-Idempotency-Key": str(uuid.uuid4()),
        }
        if not self.use_lick and self.jwt:
            h["Authorization"] = f"Bearer {self.jwt}"
            h["Content-Type"] = "application/json"
            return h
        b = json.dumps(body or {}, separators=(",", ":"))
        ts = str(int(time.time()))
        sig = hmac.new(self.lick_key, (b + "\n" + ts).encode(), hashlib.sha256).hexdigest()
        h["content-type"] = "application/json"
        h["x-lick-ts"] = ts
        h["x-lick-sig"] = sig
        h["x-sentinel-trace"] = str(uuid.uuid4())
        return h

    def post_json(self, path: str, payload: Dict[str, Any]):
        url = path if path.startswith("http") else f"{self.base}{path}"
        r = requests.post(
            url,
            headers=self._headers(payload),
            json=payload,
            verify=self.verify,
            timeout=15,
        )
        if (
            r.status_code in (401, 403)
            and not self.use_lick
            and os.environ.get("KORE_LICK_HMAC_KEY")
        ):
            self._init_lick()
            r = requests.post(
                url,
                headers=self._headers(payload),
                json=payload,
                verify=self.verify,
                timeout=15,
            )
        if r.status_code not in (200, 201, 202):
            raise RuntimeError(f"POST {path} failed: {r.status_code} {r.text[:500]}")
        ct = str(r.headers.get("content-type", "")).lower()
        if ct.startswith("application/json"):
            return r.json()
        return r.text

    def get_json(self, path: str):
        url = path if path.startswith("http") else f"{self.base}{path}"
        r = requests.get(
            url,
            headers=self._headers({}),
            verify=self.verify,
            timeout=15,
        )
        if r.status_code not in (200, 201, 202):
            raise RuntimeError(f"GET {path} failed: {r.status_code} {r.text[:500]}")
        return r.json()

    def _init_lick(self):
        k = os.environ.get("KORE_LICK_HMAC_KEY")
        if not k:
            raise RuntimeError("Missing KORE_LICK_HMAC_KEY for LICK auth")
        self.lick_key = k.encode()
        self.use_lick = True
