"""Non-submitting smoke tests: config, masking, payload shape, fail-closed.

No network calls. No real transaction is ever initiated here.
"""

import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import revolut_client as rc


class ConfigTests(unittest.TestCase):
    def test_sandbox_base(self):
        cfg = rc.RevolutConfig(env="sandbox")
        self.assertEqual(cfg.base_url, rc.SANDBOX_BASE)

    def test_production_base(self):
        cfg = rc.RevolutConfig(env="production")
        self.assertEqual(cfg.base_url, rc.PRODUCTION_BASE)

    def test_bad_env_fails(self):
        with self.assertRaises(ValueError):
            _ = rc.RevolutConfig(env="prod").base_url


class MaskTests(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(rc.mask("213728709581"), "***9581")
        self.assertEqual(rc.mask(None), "<unset>")
        self.assertEqual(rc.mask("ab"), "****")


class PayloadTests(unittest.TestCase):
    def _client(self):
        return rc.RevolutClient(rc.RevolutConfig(env="sandbox", access_token="t"))

    def test_pay_body_shape_and_idempotent_request_id(self):
        client = self._client()
        captured = {}

        class Resp:
            ok = True
            def json(self):
                return {"id": "tx-1", "state": "pending"}

        with patch.object(client.session, "request",
                          return_value=Resp()) as m:
            client.pay(
                account_id="acct-1", counterparty_id="cp-9",
                amount="48250000.00", currency="EUR",
                reference="KORE-APIH2H5B TRANCHE-2",
                request_id="rid-1", receiver_account_id="rcp-1",
            )
        _, kwargs = m.call_args
        body = kwargs["json"]
        self.assertEqual(body["request_id"], "rid-1")
        self.assertEqual(body["amount"], "48250000.00")
        self.assertEqual(body["receiver"]["account_id"], "rcp-1")
        self.assertEqual(m.call_args[0][0], "POST")
        self.assertTrue(m.call_args[0][1].endswith("/pay"))

    def test_error_raises_with_real_body(self):
        client = self._client()

        class Resp:
            ok = False
            status_code = 422
            def json(self):
                return {"code": 1402, "message": "insufficient funds"}

        with patch.object(client.session, "request", return_value=Resp()):
            with self.assertRaises(rc.RevolutAPIError) as ctx:
                client.accounts()
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(ctx.exception.body["code"], 1402)


class AssertionTests(unittest.TestCase):
    def test_client_assertion_claims(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode()
        token = rc.build_client_assertion("cid-1", "localhost", pem)
        claims = __import__("jwt").decode(
            token, key.public_key(), algorithms=["RS256"], audience=rc.ASSERTION_AUDIENCE
        )
        self.assertEqual(claims["iss"], "localhost")
        self.assertEqual(claims["sub"], "cid-1")
        self.assertEqual(claims["aud"], rc.ASSERTION_AUDIENCE)


if __name__ == "__main__":
    unittest.main()
