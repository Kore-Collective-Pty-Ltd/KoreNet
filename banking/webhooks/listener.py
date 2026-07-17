from __future__ import annotations

from typing import Any, Callable, Dict, Optional
import hashlib
import hmac
import json


class WebhookListener:
    def __init__(
        self,
        *,
        shared_secret: str,
        handlers: Optional[Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]]] = None,
    ) -> None:
        self._secret = shared_secret.encode("utf-8")
        self._handlers = handlers or {}

    def register_handler(self, event_type: str, handler: Callable[[Dict[str, Any]], Dict[str, Any]]) -> None:
        self._handlers[event_type] = handler

    def handle_request(self, headers: Dict[str, str], body: str) -> Dict[str, Any]:
        signature = headers.get("X-Signature", "")
        if not self._verify_signature(body, signature):
            return {"statusCode": 401, "body": {"error": "invalid-signature"}}

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return {"statusCode": 400, "body": {"error": "invalid-json"}}

        event_type = str(payload.get("eventType", "")).strip()
        if not event_type:
            return {"statusCode": 400, "body": {"error": "missing-event-type"}}

        handler = self._handlers.get(event_type)
        if handler is None:
            return {
                "statusCode": 202,
                "body": {"accepted": True, "ignored": True, "eventType": event_type},
            }

        try:
            result = handler(payload)
            return {"statusCode": 200, "body": {"accepted": True, "result": result}}
        except Exception as exc:
            return {"statusCode": 500, "body": {"error": "handler-failure", "detail": str(exc)}}

    def _verify_signature(self, body: str, header_signature: str) -> bool:
        expected = hmac.new(self._secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
        return bool(header_signature) and hmac.compare_digest(expected, header_signature)
