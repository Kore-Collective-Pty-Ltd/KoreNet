import hashlib
import hmac
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from goldenage.blueprint import STAGES, canonical_receipt  # noqa: E402

TEST_KEY = b"golden-age-test-lick-key-32bytes-0000"


def make_receipt(stage, index, predecessor, tenant="t1", txn="tx-1",
                 correlation="corr-1", causation="cause-1",
                 observed=None, status="PASS", key=TEST_KEY):
    receipt = {
        "stage": stage,
        "tenantId": tenant,
        "transactionId": txn,
        "correlationId": correlation,
        "causationId": causation,
        "receiptId": f"r-{index}",
        "predecessorReceiptId": predecessor,
        "observedAtUtc": (observed or datetime.now(timezone.utc)).isoformat(),
        "status": status,
    }
    canonical = canonical_receipt(receipt)
    receipt["evidenceSha256"] = hashlib.sha256(canonical).hexdigest()
    receipt["signature"] = (
        "hmac-sha256:" + hmac.new(key, canonical, hashlib.sha256).hexdigest()
    )
    return receipt


def make_chain(**overrides):
    receipts = []
    predecessor = None
    for index, stage in enumerate(STAGES):
        receipt = make_receipt(stage, index, predecessor, **overrides)
        receipts.append(receipt)
        predecessor = receipt["receiptId"]
    return receipts


@pytest.fixture
def test_key():
    return TEST_KEY


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("GAS_RECEIPT_LICK_KEY", TEST_KEY.hex())
    monkeypatch.setenv("GAS_SIGNING_LICK_KEY", TEST_KEY.hex())
    monkeypatch.delenv("GAS_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.delenv("KORECHAIN_RPC_URL", raising=False)
    return monkeypatch
