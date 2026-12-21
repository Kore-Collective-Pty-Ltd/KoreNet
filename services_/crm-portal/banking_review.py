"""Signed adapter for human maker-checker reviews, never payment execution."""

import base64
import binascii
import hashlib
import hmac
import json
import os
import time
from datetime import datetime
from uuid import UUID
from urllib.parse import urlsplit

import requests


class ReviewUnavailable(RuntimeError):
    pass


class BankingReviewClient:
    def __init__(self, transport=requests, environment=None):
        self.transport = transport
        self.environment = os.environ if environment is None else environment

    def request(self, method, path, correlation_id, payload=None):
        root = self.environment.get("KORENET_API_URL", "").rstrip("/")
        key = self.environment.get("LICK_HMAC_KEY", "")
        token = self.environment.get("BANKING_INTERNAL_TOKEN", "")
        parsed = urlsplit(root)
        internal = parsed.hostname and parsed.hostname.endswith(".svc.cluster.local")
        if not root or not key or not token or parsed.username or parsed.password:
            raise ReviewUnavailable("Banking review authentication is not configured")
        if parsed.scheme != "https" and not (parsed.scheme == "http" and internal):
            raise ReviewUnavailable("Banking review URL requires HTTPS or internal service DNS")
        if parsed.query or parsed.fragment:
            raise ReviewUnavailable("Invalid banking API base URL")
        body = json.dumps(payload, separators=(",", ":"), sort_keys=True) if payload is not None else ""
        try:
            secret = base64.b64decode(key, validate=True)
        except (ValueError, binascii.Error):
            secret = key.encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(secret, f"{body}\n{timestamp}".encode(), hashlib.sha256).hexdigest()
        headers = {"Authorization": f"Bearer {token}",
                   "X-KoreNet-Service-Key": self.environment.get("KORENET_SERVICE_SECRET", token),
                   "x-lick-sig": signature, "x-lick-ts": timestamp,
                   "X-LICK-Signature": signature, "X-LICK-Timestamp": timestamp,
                   "X-Correlation-ID": correlation_id, "X-Source": "crm-portal",
                   "Accept": "application/json", "Content-Type": "application/json"}
        try:
            response = self.transport.request(method, root + path, headers=headers,
                                              data=body or None, timeout=(5, 30), allow_redirects=False)
        except requests.RequestException as exc:
            raise ReviewUnavailable("Banking review request outcome unavailable") from exc
        if not 200 <= response.status_code < 300:
            raise ReviewUnavailable(f"Banking API returned HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise ReviewUnavailable("Banking API returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise ReviewUnavailable("Banking API response must be an object")
        return data

    def check_contract(self, correlation_id):
        result = self.request("GET", "/api/banking/transfer-review/contract", correlation_id)
        if result.get("version") != 2 or result.get("sourceAccountValidation") is not True or result.get("financialExecution") is not False:
            raise ReviewUnavailable("Banking API source-account review contract is not available")

    def create(self, payload, correlation_id):
        result = self.request("POST", "/api/banking/transfers", correlation_id, payload)
        if (result.get("financialExecution") is not False or result.get("status") != "pending_checker"
                or result.get("sourceAccountId") != payload["source_account_id"]
                or not isinstance(result.get("requestId"), str) or not result["requestId"].strip()
                or not isinstance(result.get("requiredApprovalCount"), int)
                or isinstance(result["requiredApprovalCount"], bool) or result["requiredApprovalCount"] < 1
                or not isinstance(result.get("requiredApproverRoles"), list)
                or len(result["requiredApproverRoles"]) != result["requiredApprovalCount"]):
            raise ReviewUnavailable("Banking review response cannot be attested")
        return {key: result.get(key) for key in (
            "requestId", "paymentId", "sourceAccountId", "approvalBand", "requiredApprovalCount",
            "requiredApproverRoles", "expiresAt", "status", "financialExecution", "correlationId")}

    def assess_insurance(self, payload, correlation_id):
        result = self.request("POST", "/api/banking/insurance/record-assessment", correlation_id, payload)
        expected_checks = {
            "claim_coverage_match", "amount_matches_claim", "currency_matches_records",
            "coverage_active", "fund_active", "event_within_coverage", "within_entity_limit",
            "within_event_limit", "within_aggregate_ceiling", "within_recorded_available_fund",
            "evidence_document_linked", "source_hashes_present", "claim_open_for_review",
        }
        try:
            if (result.get("financialExecution") is not False or result.get("coverageVerified") is not False
                    or UUID(result["claimId"]) != UUID(payload["claimId"])
                    or UUID(result["coverageId"]) != UUID(payload["coverageId"])
                    or UUID(result["fundId"]).int == 0
                    or result["amount"] != payload["amount"] or result["currency"] != payload["currency"]):
                raise ValueError("Unbound insurance assessment")
            if datetime.fromisoformat(result["asOfUtc"].replace("Z", "+00:00")).tzinfo is None:
                raise ValueError("Missing assessment timezone")
            checks = result["checks"]
            if (not isinstance(checks, list) or len(checks) != len(expected_checks)
                    or {check["code"] for check in checks} != expected_checks
                    or any(type(check["passed"]) is not bool for check in checks)):
                raise ValueError("Incomplete insurance record checks")
            expected = "RECORD_CHECKS_PASSED" if all(check["passed"] for check in checks) else "RECORD_DISCREPANCIES"
            if result["status"] != expected or not isinstance(result.get("unverifiedRequirements"), list) or not result["unverifiedRequirements"]:
                raise ValueError("Invalid insurance assessment status")
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ReviewUnavailable("Insurance evidence response cannot be verified") from exc
        return result