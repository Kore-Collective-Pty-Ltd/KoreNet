#!/usr/bin/env python3
"""
Unit Tests for KoreNet Cryptocurrency Vault Transfer System

This test suite validates the crypto transfer endpoints, authentication,
and multi-signature requirements for withdrawing crypto from vaults.

DO NOT EXECUTE THESE TESTS IN PRODUCTION WITHOUT PROPER AUTHORIZATION
These are for documentation and testing purposes only.
"""

import unittest
import requests
import json
import os
from datetime import datetime, timedelta, timezone
import jwt
import hashlib
import base64
from unittest.mock import Mock, patch, MagicMock



# ---------------------------------------------------------------------------
# W13-B08 -- durable payment idempotency guard (canonical _w12_* block,
# identical semantics to W12-FINAL-AUDIT wiring; see W12-FINAL-AUDIT.md).
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# W12-FINAL-AUDIT — durable payment idempotency guard
# Canonical module: Scripts/payment_idempotency.py (PaymentGuard claim/finish,
# backed by services/shared/payment_truth.JsonlDedupeStore). Every money-moving
# dispatch below is claimed on (payment_id, instruction_hash) BEFORE dispatch
# and finished acknowledged|rejected|indeterminate AFTER. payment_id derives
# from (script, endpoint/RPC, call-site, stable-instruction digest); volatile
# fields (timestamps, uuids, nonces, signatures, idempotency/trace/correlation
# ids, per-run kore_id/uetr/payment_reference/escrow_id) are stripped so a
# retry of the SAME economic instruction dedupes while distinct payments get
# distinct ids. Auth/health endpoints pass through unguarded. Duplicate ->
# fail closed; indeterminate -> reconcile, never auto-resubmit.
# ---------------------------------------------------------------------------
try:
    import payment_idempotency as _w12_idem
except ImportError:  # root-level script — Scripts/ is a sibling directory
    import os as _w12_os
    import sys as _w12_sys

    _w12_here = _w12_os.path.dirname(_w12_os.path.abspath(__file__))
    for _w12_cand in (
        _w12_os.path.join(_w12_here, "Scripts"),
        _w12_os.path.join(_w12_here, "..", "Scripts"),
    ):
        _w12_cand = _w12_os.path.abspath(_w12_cand)
        if _w12_os.path.isdir(_w12_cand) and _w12_cand not in _w12_sys.path:
            _w12_sys.path.insert(0, _w12_cand)
    import payment_idempotency as _w12_idem

import hashlib as _w12_hashlib
import inspect as _w12_inspect
import json as _w12_json
import os as _w12_os
import re as _w12_re

_W12_SCRIPT = _w12_os.path.splitext(_w12_os.path.basename(__file__))[0]
_W12_GUARD = None
_W12_VOLATILE_KEY = _w12_re.compile(
    r"(?i)(timestamp|time$|uuid|nonce|signature|lick|idempot|request_?id|"
    r"trace|correlation|audit|x[-_]|sent|created|updated|date|expir|"
    r"uetr|kore_?id|koreid|transaction_?id|payment_?id|payment_?reference|"
    r"reference_?id|escrow_?id|batch_?id|transfer_?id|run_?id|workflow_?id|"
    r"end_?to_?end|e2e|release_?id)"
)
_W12_PASSTHROUGH_URL = _w12_re.compile(
    r"(?i)(/auth|/token|/login|/oauth|health|readyz|livez|/metrics|/status)"
)


def _w12_stable(obj):
    """Deep-copy stripping volatile per-run fields from an instruction."""
    if isinstance(obj, dict):
        return {
            k: _w12_stable(v)
            for k, v in obj.items()
            if not _W12_VOLATILE_KEY.search(str(k))
        }
    if isinstance(obj, (list, tuple)):
        return [_w12_stable(v) for v in obj]
    return obj


def _w12_parse_body(body):
    """Best-effort parse of str/bytes bodies so volatile fields can strip."""
    if isinstance(body, (bytes, bytearray)):
        try:
            body = body.decode("utf-8")
        except Exception:
            return body
    if isinstance(body, str):
        s = body.strip()
        if s[:1] in "{[":
            try:
                return _w12_json.loads(s)
            except Exception:
                return {"_raw": s[:2000]}
    return body


def _w12_guard():
    global _W12_GUARD
    if _W12_GUARD is None:
        _W12_GUARD = _w12_idem.PaymentGuard()
    return _W12_GUARD


def _w12_pid(endpoint, site, body):
    canon = _w12_json.dumps(
        {"u": str(endpoint).split("?")[0], "b": _w12_stable(_w12_parse_body(body))},
        sort_keys=True, default=str,
    )
    digest = _w12_hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]
    return f"{_W12_SCRIPT}:{str(endpoint).split('?')[0]}:{site}:{digest}"


def _w12_claim(payment_id, instruction, channel="w12-dispatch"):
    g = _w12_guard()
    c = g.claim(payment_id, instruction, channel=channel)
    if c.status == "duplicate":
        raise _w12_idem.DuplicateSubmission(
            f"{payment_id}: {c.detail or 'already dispatched — refusing duplicate'}"
        )
    if c.status == "indeterminate":
        raise _w12_idem.IndeterminateSubmission(f"{payment_id}: {c.detail}")
    return g


def _w12_finish(g, payment_id, instruction, outcome, detail=""):
    try:
        g.finish(payment_id, instruction, outcome, detail=detail)
    except Exception:
        pass  # audit must never break the dispatch path


def _w12_post(url, _session=None, _post_fn=None, **kwargs):
    """Guarded POST preserving ``requests.post`` semantics."""
    s = str(url)
    _send = _post_fn or (_session.post if _session is not None else _w12_requests_post())
    if _W12_PASSTHROUGH_URL.search(s):
        return _send(url, **kwargs)
    try:
        _site = _w12_inspect.currentframe().f_back.f_lineno or 0
    except Exception:
        _site = 0
    _body = kwargs.get("json", kwargs.get("data"))
    _pid = _w12_pid(s, _site, _body)
    _instruction = {
        "endpoint": s.split("?")[0],
        "site": _site,
        "body": _w12_stable(_w12_parse_body(_body)),
    }
    _g = _w12_claim(_pid, _instruction, channel="w12-http-post")
    try:
        _resp = _send(url, **kwargs)
    except Exception as _exc:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"{type(_exc).__name__}: {_exc}")
        raise
    _code = getattr(_resp, "status_code", 0) or 0
    if _code >= 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_INDETERMINATE,
                    detail=f"HTTP {_code}")
    elif 400 <= _code < 500:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_REJECTED,
                    detail=f"HTTP {_code}")
    else:
        _w12_finish(_g, _pid, _instruction, _w12_idem.STATUS_ACKNOWLEDGED,
                    detail=f"HTTP {_code}")
    return _resp


def _w12_requests_post():
    import requests as _w12_requests
    return _w12_requests.post

class TestCryptoVaultAuthentication(unittest.TestCase):
    """Test authentication and JWT token generation"""

    def setUp(self):
        """Set up test fixtures"""
        self.base_url = "https://api.korenet.cloud"
        self.vault_url = "https://koreconfigsa.vault.azure.net"

        # Mock Azure Service Principal
        self.mock_service_principal = {
            "clientId": "test-client-id",
            "clientSecret": "test-client-secret",
            "tenantId": "test-tenant-id",
        }

    @patch("requests.post")
    def test_get_azure_access_token(self, mock_post):
        """Test retrieving Azure access token using service principal"""
        # Mock successful Azure token response
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "access_token": "mock_azure_token_12345",
            "token_type": "Bearer",
            "expires_in": 3600,
        }

        # Execute token request
        token_url = f"https://login.microsoftonline.com/{self.mock_service_principal['tenantId']}/oauth2/v2.0/token"
        token_data = {
            "grant_type": "client_credentials",
            "client_id": self.mock_service_principal["clientId"],
            "client_secret": self.mock_service_principal["clientSecret"],
            "scope": "https://vault.azure.net/.default",
        }

        response = _w12_post(token_url, data=token_data, timeout=30)

        # Assertions
        self.assertEqual(response.status_code, 200)
        token = response.json().get("access_token")
        self.assertIsNotNone(token)
        self.assertTrue(token.startswith("mock_azure_token"))

    @patch("requests.get")
    def test_get_secret_from_keyvault(self, mock_get):
        """Test retrieving JWT secret from Azure Key Vault"""
        # Mock successful Key Vault response
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "value": "base64_encoded_jwt_secret",
            "id": "https://koreconfigsa.vault.azure.net/secrets/JWT-API-KEY/abc123",
            "attributes": {"enabled": True},
        }

        # Execute Key Vault request
        headers = {
            "Authorization": "Bearer mock_azure_token",
            "Content-Type": "application/json",
        }
        secret_url = f"{self.vault_url}/secrets/JWT-API-KEY?api-version=7.4"
        response = requests.get(secret_url, headers=headers, timeout=30)

        # Assertions
        self.assertEqual(response.status_code, 200)
        secret_value = response.json().get("value")
        self.assertIsNotNone(secret_value)

    def test_process_jwt_secret(self):
        """Test JWT secret processing logic"""
        # Test plain text secret
        plain_secret = "test-secret-key"
        key_bytes = plain_secret.encode("utf-8")

        # Should be hashed to 32 bytes if not 16, 24, or 32
        if len(key_bytes) not in [16, 24, 32]:
            key_bytes = hashlib.sha256(key_bytes).digest()

        self.assertEqual(len(key_bytes), 32)

        # Test base64 encoded secret
        encoded_secret = base64.b64encode(b"test-secret-key-16b!").decode("utf-8")
        decoded = base64.b64decode(encoded_secret)
        self.assertEqual(len(decoded), 20)  # Original length

    def test_generate_jwt_token(self):
        """Test JWT token generation with correct claims"""
        secret_key = b"test-secret-key-must-be-32-bytes!"

        # Ensure 32 bytes
        if len(secret_key) != 32:
            secret_key = hashlib.sha256(secret_key).digest()

        payload = {
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
            "iat": datetime.now(timezone.utc),
            "sub": "test@korenet.cloud",
            "email": "test@korenet.cloud",
            "username": "test@korenet.cloud",
            "role": "superadmin",
            "roles": ["superadmin", "transfers.read", "transfers.write"],
            "permissions": [
                "blockchain:mainnet",
                "transfer:execute",
                "liquidity:bridge",
            ],
        }

        token = jwt.encode(payload, secret_key, algorithm="HS256")

        # Assertions
        self.assertIsNotNone(token)
        self.assertIsInstance(token, str)

        # Decode and verify
        decoded = jwt.decode(
            token,
            secret_key,
            algorithms=["HS256"],
            audience="api.korenet.cloud",
            options={"verify_signature": True},
        )

        self.assertEqual(decoded["iss"], "korenet.cloud")
        self.assertEqual(decoded["aud"], "api.korenet.cloud")
        self.assertIn("transfers.write", decoded["roles"])


class TestCryptoTransferEndpoints(unittest.TestCase):
    """Test cryptocurrency transfer API endpoints"""

    def setUp(self):
        """Set up test fixtures"""
        self.base_url = "https://api.korenet.cloud"
        self.test_jwt = "mock_jwt_token_for_testing"
        self.headers = {
            "Authorization": f"Bearer {self.test_jwt}",
            "Content-Type": "application/json",
        }

    @patch("requests.post")
    def test_crypto_transfer_endpoint_valid_btc(self, mock_post):
        """Test valid Bitcoin transfer request"""
        # Mock successful response
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "success": True,
            "transferId": "TXN-TEST-001",
            "blockchainTxId": "bc1qtestbtctxid123456789",
            "message": "Transfer completed successfully",
        }

        payload = {
            "fromVaultId": "TEST-VAULT-001",
            "toAddress": "bc1qtest123abc456def789",
            "amount": 0.5,
            "currency": "BTC",
            "signers": ["Bryan Wayne Maiden", "General Benjii"],
            "description": "Test Bitcoin Transfer",
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer",
            json=payload,
            headers=self.headers,
            timeout=120,
        )

        # Assertions
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["success"])
        self.assertIn("transferId", result)
        self.assertIn("blockchainTxId", result)

    @patch("requests.post")
    def test_crypto_transfer_endpoint_valid_usdt(self, mock_post):
        """Test valid USDT transfer request"""
        # Mock successful response
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "success": True,
            "transferId": "TXN-TEST-002",
            "blockchainTxId": "0xtestethaddress123456789",
            "message": "Transfer completed successfully",
        }

        payload = {
            "fromVaultId": "TEST-VAULT-001",
            "toAddress": "0xTestEthAddress123456789abcdef",
            "amount": 1000.0,
            "currency": "USDT",
            "signers": ["Bryan Wayne Maiden", "General Benjii"],
            "description": "Test USDT Transfer",
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer",
            json=payload,
            headers=self.headers,
            timeout=120,
        )

        # Assertions
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["success"])

    @patch("requests.post")
    def test_crypto_transfer_invalid_auth(self, mock_post):
        """Test rejection with invalid authentication"""
        mock_post.return_value.status_code = 401
        mock_post.return_value.json.return_value = {"error": "Unauthorized"}

        headers = {"Authorization": "Bearer INVALID_TOKEN"}
        payload = {
            "fromVaultId": "TEST-VAULT-001",
            "toAddress": "bc1qtest123",
            "amount": 0.1,
            "currency": "BTC",
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=30,
        )

        # Assertions
        self.assertEqual(response.status_code, 401)

    @patch("requests.post")
    def test_crypto_transfer_insufficient_balance(self, mock_post):
        """Test rejection due to insufficient balance"""
        mock_post.return_value.status_code = 400
        mock_post.return_value.json.return_value = {
            "success": False,
            "error": "Insufficient balance in vault",
        }

        payload = {
            "fromVaultId": "EMPTY-VAULT",
            "toAddress": "bc1qtest123",
            "amount": 1000000.0,  # Very large amount
            "currency": "BTC",
            "signers": ["Bryan Wayne Maiden", "General Benjii"],
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer",
            json=payload,
            headers=self.headers,
            timeout=30,
        )

        # Assertions
        self.assertEqual(response.status_code, 400)
        result = response.json()
        self.assertFalse(result.get("success", True))
        self.assertIn("insufficient", result.get("error", "").lower())


class TestMultiSignatureRequirements(unittest.TestCase):
    """Test multi-signature validation for approved execution"""

    def setUp(self):
        """Set up test fixtures"""
        self.base_url = "https://api.korenet.cloud"
        self.test_jwt = "mock_jwt_token_for_testing"
        self.headers = {
            "Authorization": f"Bearer {self.test_jwt}",
            "Content-Type": "application/json",
        }

    @patch("requests.post")
    def test_approved_execution_with_both_signers(self, mock_post):
        """Test approved execution with both required signers"""
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "success": True,
            "transferId": "TXN-APPROVED-001",
            "blockchainTxId": "bc1qapprovedtxid",
            "approvedExecution": True,
            "authorizedBy": "bryan-maiden, general-benjii",
        }

        payload = {
            "fromVaultId": "TEST-VAULT-001",
            "toAddress": "bc1qtest123",
            "amount": 10.0,
            "currency": "BTC",
            "signers": ["bryan-maiden", "general-benjii"],
            "approvedExecution": True,
            "overrideApproval": True,
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer-legacy",
            json=payload,
            headers=self.headers,
            timeout=120,
        )

        # Assertions
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["success"])
        self.assertTrue(result.get("approvedExecution"))

    @patch("requests.post")
    def test_approved_execution_missing_signer(self, mock_post):
        """Test rejection when required signer is missing"""
        mock_post.return_value.status_code = 400
        mock_post.return_value.json.return_value = {
            "error": "Approved execution requires both Bryan Maiden and General Benjii signatures"
        }

        payload = {
            "fromVaultId": "TEST-VAULT-001",
            "toAddress": "bc1qtest123",
            "amount": 10.0,
            "currency": "BTC",
            "signers": ["bryan-maiden"],  # Missing general-benjii
            "approvedExecution": True,
            "overrideApproval": True,
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer-legacy",
            json=payload,
            headers=self.headers,
            timeout=30,
        )

        # Assertions
        self.assertEqual(response.status_code, 400)
        result = response.json()
        self.assertIn("Bryan Maiden", result.get("error", ""))
        self.assertIn("General Benjii", result.get("error", ""))

    def test_signature_validation_structure(self):
        """Test signature structure validation"""
        valid_signature = {
            "signer": "Bryan Wayne Maiden",
            "signature": "base64_encoded_signature_data",
            "publicKey": "public_key_string",
            "algorithm": "ECDSA",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Validate all required fields are present
        required_fields = ["signer", "signature", "publicKey", "algorithm", "timestamp"]
        for field in required_fields:
            self.assertIn(field, valid_signature)

        # Validate signer name
        self.assertIn("Bryan", valid_signature["signer"])

        # Validate timestamp format
        timestamp = datetime.fromisoformat(
            valid_signature["timestamp"].replace("Z", "+00:00")
        )
        self.assertIsInstance(timestamp, datetime)


class TestLiquidityBridgeTransfers(unittest.TestCase):
    """Test liquidity bridge specific crypto transfers"""

    def setUp(self):
        """Set up test fixtures"""
        self.base_url = "https://api.korenet.cloud"
        self.test_jwt = "mock_jwt_token_for_testing"
        self.headers = {
            "Authorization": f"Bearer {self.test_jwt}",
            "Content-Type": "application/json",
        }

    @patch("requests.post")
    def test_liquidity_bridge_btc_transfer(self, mock_post):
        """Test Bitcoin transfer from liquidity bridge"""
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "success": True,
            "transferId": "TXN-BRIDGE-001",
            "blockchainTxId": "bc1qliquiditybridgetx",
            "message": "Liquidity bridge transfer completed",
        }

        payload = {
            "sourceBridge": "LIQUIDITY-BRIDGE",
            "toAddress": "bc1qtest123",
            "amount": 30.0,
            "currency": "BTC",
            "network": "mainnet",
            "signers": ["Bryan Wayne Maiden", "General Benjii"],
            "approvedExecution": True,
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/liquidity-bridge-crypto-transfer",
            json=payload,
            headers=self.headers,
            timeout=120,
        )

        # Assertions
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertTrue(result["success"])
        self.assertIn("blockchainTxId", result)


class TestPayloadValidation(unittest.TestCase):
    """Test request payload validation"""

    def test_valid_btc_address_format(self):
        """Test Bitcoin address format validation"""
        valid_addresses = [
            "bc1qtest123abc",  # Bech32
            "1TestBTCaddress",  # P2PKH
            "3TestBTCaddress",  # P2SH
        ]

        for address in valid_addresses:
            # Basic format check (actual validation would be more complex)
            self.assertTrue(len(address) > 10)
            self.assertTrue(address[0] in ["1", "3", "b"])

    def test_valid_eth_address_format(self):
        """Test Ethereum address format validation"""
        valid_eth_address = "0x" + "a" * 40

        # Basic format check
        self.assertTrue(valid_eth_address.startswith("0x"))
        self.assertEqual(len(valid_eth_address), 42)

    def test_amount_validation(self):
        """Test transfer amount validation"""
        # Valid amounts
        valid_amounts = [0.0001, 1.0, 100.0, 1000.0]
        for amount in valid_amounts:
            self.assertGreater(amount, 0)
            self.assertIsInstance(amount, (int, float))

        # Invalid amounts
        invalid_amounts = [-1.0, 0, -100.0]
        for amount in invalid_amounts:
            self.assertLessEqual(amount, 0)

    def test_currency_validation(self):
        """Test currency code validation"""
        supported_currencies = ["BTC", "USDT", "ETH"]

        test_currency = "BTC"
        self.assertIn(test_currency, supported_currencies)

        invalid_currency = "INVALID"
        if invalid_currency not in supported_currencies:
            # Should fail validation
            self.assertNotIn(invalid_currency, supported_currencies)


class TestErrorHandling(unittest.TestCase):
    """Test error handling and edge cases"""

    def setUp(self):
        """Set up test fixtures"""
        self.base_url = "https://api.korenet.cloud"

    @patch("requests.post")
    def test_network_timeout(self, mock_post):
        """Test handling of network timeout"""
        mock_post.side_effect = requests.Timeout("Connection timeout")

        headers = {"Authorization": "Bearer test_token"}
        payload = {"fromVaultId": "TEST", "amount": 1.0}

        with self.assertRaises(requests.Timeout):
            _w12_post(
                f"{self.base_url}/api/Transfer/crypto-transfer",
                json=payload,
                headers=headers,
                timeout=1,
            )

    @patch("requests.post")
    def test_invalid_vault_id(self, mock_post):
        """Test handling of invalid vault ID"""
        mock_post.return_value.status_code = 404
        mock_post.return_value.json.return_value = {"error": "Vault not found"}

        headers = {"Authorization": "Bearer test_token"}
        payload = {
            "fromVaultId": "NONEXISTENT-VAULT",
            "toAddress": "bc1qtest",
            "amount": 1.0,
            "currency": "BTC",
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=30,
        )

        self.assertEqual(response.status_code, 404)

    @patch("requests.post")
    def test_blockchain_service_unavailable(self, mock_post):
        """Test handling of blockchain service unavailability"""
        mock_post.return_value.status_code = 500
        mock_post.return_value.json.return_value = {
            "success": False,
            "error": "Blockchain service temporarily unavailable",
        }

        headers = {"Authorization": "Bearer test_token"}
        payload = {
            "fromVaultId": "TEST-VAULT",
            "toAddress": "bc1qtest",
            "amount": 1.0,
            "currency": "BTC",
        }

        response = _w12_post(
            f"{self.base_url}/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=30,
        )

        self.assertEqual(response.status_code, 500)
        self.assertIn("blockchain", response.json().get("error", "").lower())


def run_test_suite():
    """Run the complete test suite"""
    print("=" * 70)
    print("KORENET CRYPTOCURRENCY VAULT TRANSFER TEST SUITE")
    print("=" * 70)
    print("\n⚠️  WARNING: These tests use mocked responses for safety")
    print("    DO NOT execute against production without authorization\n")

    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add test classes
    suite.addTests(loader.loadTestsFromTestCase(TestCryptoVaultAuthentication))
    suite.addTests(loader.loadTestsFromTestCase(TestCryptoTransferEndpoints))
    suite.addTests(loader.loadTestsFromTestCase(TestMultiSignatureRequirements))
    suite.addTests(loader.loadTestsFromTestCase(TestLiquidityBridgeTransfers))
    suite.addTests(loader.loadTestsFromTestCase(TestPayloadValidation))
    suite.addTests(loader.loadTestsFromTestCase(TestErrorHandling))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Print summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"Tests Run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print("=" * 70)

    return result


if __name__ == "__main__":
    # Run the test suite
    result = run_test_suite()

    # Exit with appropriate code
    exit(0 if result.wasSuccessful() else 1)
