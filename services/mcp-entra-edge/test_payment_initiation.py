import os
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx

with patch.dict(
    os.environ,
    ENTRA_TENANT_ID=str(uuid4()),
    ENTRA_CLIENT_ID=str(uuid4()),
    MCP_UPSTREAM_TOKEN="installation",
):
    import app


class PaymentEdgeTests(unittest.IsolatedAsyncioTestCase):
    async def send(self, payload, exchange):
        forward = AsyncMock(return_value=httpx.Response(200, json={"result": {}}))
        claims = {"oid": str(uuid4()), "tid": app.TENANT_ID}
        with (
            patch.object(app, "verify_token", return_value=claims),
            patch.object(app, "payment_gateway_token", exchange),
            patch.object(app, "forward", forward),
        ):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app.app),
                base_url="https://test.invalid",
            ) as client:
                response = await client.post(
                    "/mcp", json=payload, headers={"Authorization": "Bearer user"}
                )
        return response, forward

    def setUp(self):
        self.message = {
            "id": 1,
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {"name": "payments.initiate", "arguments": {}},
        }

    async def test_delegated_only(self):
        exchange = AsyncMock(return_value="delegated")
        response, forward = await self.send(self.message, exchange)
        self.assertEqual(response.status_code, 200)
        exchange.assert_awaited_once_with("user")
        self.assertEqual(
            forward.await_args.args[2]["Authorization"], "Bearer delegated"
        )
        self.assertNotIn("delegated", response.text)

    async def test_no_fallback(self):
        response, forward = await self.send(
            self.message, AsyncMock(side_effect=ValueError("private"))
        )
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("private", response.text)
        forward.assert_not_awaited()

    async def test_no_mixed_batches(self):
        exchange = AsyncMock()
        response, forward = await self.send(
            [self.message, {"method": "tools/list", "id": 2}], exchange
        )
        self.assertEqual(response.status_code, 400)
        exchange.assert_not_awaited()
        forward.assert_not_awaited()

    async def test_no_execution_grant(self):
        self.assertFalse(app.POLICY.is_exposed("nodedesk.crossing_settle"))
        self.assertFalse(app.POLICY.is_exposed("payments.execute"))
        self.assertEqual(app.POLICY.tier_of("payments.initiate"), "WORKFLOW_INITIATION")
