"""
Integration tests for webhook processing
Tests PACS webhook endpoint with different banks
"""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from app import app
from models.reconciliation_models import Settlement, get_session, init_db


@pytest.fixture(scope="module")
def setup_db():
    """Initialize test database"""
    os.environ["DATABASE_URL"] = "sqlite:///test_webhooks.db"
    init_db()
    yield
    if os.path.exists("test_webhooks.db"):
        os.remove("test_webhooks.db")


@pytest.fixture
def client(setup_db):
    """Get Flask test client"""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

    session = get_session()
    session.query(Settlement).delete()
    session.commit()
    session.close()


def test_pacs_webhook_fnb(client):
    """Test PACS webhook with FNB settlement"""
    payload = {
        "transaction_id": "FNB-TX-001",
        "amount": 1000.0,
        "currency": "ZAR",
        "status": "SUCCESS",
        "beneficiary": {"swift_code": "FIRNZAJJ", "account_number": "12345678"},
    }

    response = client.post(
        "/webhook/pacs",
        data=json.dumps(payload),
        content_type="application/json",
        headers={"X-PACS-Message-Type": "pacs.008.001.08"},
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "acknowledged"
    assert data["provider"] == "fnb"


def test_pacs_webhook_jpmorgan(client):
    """Test PACS webhook with JP Morgan settlement"""
    payload = {
        "transaction_id": "JPM-TX-001",
        "amount": 5000.0,
        "currency": "USD",
        "status": "SUCCESS",
        "beneficiary": {"swift_code": "CHASUS33", "account_number": "987654321"},
    }

    response = client.post(
        "/webhook/pacs",
        data=json.dumps(payload),
        content_type="application/json",
        headers={"X-PACS-Message-Type": "pacs.008.001.08"},
    )

    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "acknowledged"
    assert data["provider"] == "jpmorgan"


def test_pacs_webhook_duplicate(client):
    """Test that duplicate transactions are rejected"""
    payload = {
        "transaction_id": "DUPLICATE-TX-001",
        "amount": 1000.0,
        "currency": "ZAR",
        "status": "SUCCESS",
        "beneficiary": {"swift_code": "FIRNZAJJ", "account_number": "12345678"},
    }

    response1 = client.post(
        "/webhook/pacs", data=json.dumps(payload), content_type="application/json"
    )
    assert response1.status_code == 200

    response2 = client.post(
        "/webhook/pacs", data=json.dumps(payload), content_type="application/json"
    )
    assert response2.status_code == 200
    data = response2.get_json()
    assert data["status"] == "already_processed"


def test_pacs_webhook_invalid_swift(client):
    """Test webhook with invalid SWIFT code"""
    payload = {
        "transaction_id": "INVALID-TX-001",
        "amount": 1000.0,
        "currency": "ZAR",
        "status": "SUCCESS",
        "beneficiary": {"swift_code": "INVALID", "account_number": "12345678"},
    }

    response = client.post(
        "/webhook/pacs", data=json.dumps(payload), content_type="application/json"
    )

    assert response.status_code == 400
    data = response.get_json()
    assert data["status"] == "error"


def test_health_endpoints(client):
    """Test health check endpoints"""
    response = client.get("/health")
    assert response.status_code == 200

    response = client.get("/webhook/health")
    assert response.status_code == 200

    response = client.get("/admin/health")
    assert response.status_code == 200
