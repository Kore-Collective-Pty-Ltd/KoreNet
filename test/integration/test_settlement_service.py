# Settlement Engine Integration Tests
# Tests for the KoreNet Settlement Engine

import pytest
import requests
import json
import os
import time
from datetime import datetime, timedelta

# Configuration
BASE_URL = os.getenv("SETTLEMENT_SERVICE_URL", "http://localhost:8083")
AUTH_URL = os.getenv("AUTH_SERVICE_URL", "http://localhost:8081")
TEST_USERNAME = "settlement-test-user"
TEST_PASSWORD = "settlement-test-password"

# Test Data
SAMPLE_TRANSACTION = {
    "transaction_id": f"TEST-TX-{int(time.time())}",
    "amount": 10000.00,
    "currency": "USD",
    "sender_account": "TEST-SENDER-001",
    "receiver_account": "TEST-RECEIVER-001",
    "timestamp": datetime.utcnow().isoformat(),
    "reference": f"TEST-REF-{int(time.time())}"
}

SAMPLE_BATCH = {
    "batch_id": f"TEST-BATCH-{int(time.time())}",
    "transactions": [
        {
            "transaction_id": f"TEST-TX-{int(time.time())}-1",
            "amount": 5000.00,
            "currency": "USD",
            "sender_account": "TEST-SENDER-001",
            "receiver_account": "TEST-RECEIVER-001",
            "timestamp": datetime.utcnow().isoformat(),
            "reference": f"TEST-REF-{int(time.time())}-1"
        },
        {
            "transaction_id": f"TEST-TX-{int(time.time())}-2",
            "amount": 3000.00,
            "currency": "USD",
            "sender_account": "TEST-SENDER-002",
            "receiver_account": "TEST-RECEIVER-002",
            "timestamp": datetime.utcnow().isoformat(),
            "reference": f"TEST-REF-{int(time.time())}-2"
        },
        {
            "transaction_id": f"TEST-TX-{int(time.time())}-3",
            "amount": 2000.00,
            "currency": "USD",
            "sender_account": "TEST-RECEIVER-001",
            "receiver_account": "TEST-SENDER-001",
            "timestamp": datetime.utcnow().isoformat(),
            "reference": f"TEST-REF-{int(time.time())}-3"
        }
    ]
}

# Helper Functions
def get_auth_token():
    """Get authentication token for API requests"""
    response = requests.post(
        f"{AUTH_URL}/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    
    if response.status_code == 200:
        return response.json()["token"]
    else:
        raise Exception(f"Authentication failed: {response.status_code} - {response.text}")

def get_headers():
    """Get request headers with authentication token"""
    token = get_auth_token()
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }

# Tests
class TestSettlementEngine:
    
    def test_health_check(self):
        """Test the settlement service health endpoint"""
        response = requests.get(f"{BASE_URL}/health/ready")
        assert response.status_code == 200
        health_data = response.json()
        assert health_data["status"] == "UP"
    
    def test_service_info(self):
        """Test the service information endpoint"""
        response = requests.get(f"{BASE_URL}/info")
        assert response.status_code == 200
        info_data = response.json()
        assert info_data["name"] == "settlement"
        assert "version" in info_data
    
    def test_settlement_calculation(self):
        """Test settlement calculation for a batch of transactions"""
        headers = get_headers()
        response = requests.post(
            f"{BASE_URL}/settlement/calculate",
            headers=headers,
            json=SAMPLE_BATCH
        )
        
        assert response.status_code == 200
        settlement_data = response.json()
        
        assert "net_settlements" in settlement_data
        assert "batch_id" in settlement_data
        assert len(settlement_data["net_settlements"]) > 0
        
        # Verify netting calculation
        settlements = settlement_data["net_settlements"]
        sender_settlement = next((s for s in settlements if s["account"] == "TEST-SENDER-001"), None)
        receiver_settlement = next((s for s in settlements if s["account"] == "TEST-RECEIVER-001"), None)
        
        assert sender_settlement is not None
        assert receiver_settlement is not None
        assert sender_settlement["net_amount"] == 3000.00  # 5000 sent - 2000 received
    
    def test_transaction_processing(self):
        """Test processing a single transaction"""
        headers = get_headers()
        response = requests.post(
            f"{BASE_URL}/settlement/process",
            headers=headers,
            json=SAMPLE_TRANSACTION
        )
        
        assert response.status_code == 202
        result = response.json()
        
        assert "settlement_id" in result
        assert "status" in result
        assert result["status"] == "PROCESSING"
        
        # Check transaction status
        settlement_id = result["settlement_id"]
        time.sleep(2)  # Wait for processing
        
        status_response = requests.get(
            f"{BASE_URL}/settlement/{settlement_id}/status",
            headers=headers
        )
        
        assert status_response.status_code == 200
        status_data = status_response.json()
        assert status_data["settlement_id"] == settlement_id
        assert status_data["status"] in ["PROCESSING", "COMPLETED", "PENDING"]
    
    def test_batch_processing(self):
        """Test processing a batch of transactions"""
        headers = get_headers()
        response = requests.post(
            f"{BASE_URL}/settlement/batch",
            headers=headers,
            json=SAMPLE_BATCH
        )
        
        assert response.status_code == 202
        result = response.json()
        
        assert "batch_settlement_id" in result
        assert "status" in result
        assert result["status"] == "PROCESSING"
        
        # Check batch status
        batch_id = result["batch_settlement_id"]
        time.sleep(3)  # Wait for batch processing
        
        status_response = requests.get(
            f"{BASE_URL}/settlement/batch/{batch_id}/status",
            headers=headers
        )
        
        assert status_response.status_code == 200
        status_data = status_response.json()
        assert status_data["batch_id"] == batch_id
        assert "transactions_count" in status_data
        assert status_data["transactions_count"] == len(SAMPLE_BATCH["transactions"])
    
    def test_blockchain_status(self):
        """Test blockchain integration status"""
        headers = get_headers()
        response = requests.get(
            f"{BASE_URL}/blockchain/status",
            headers=headers
        )
        
        assert response.status_code == 200
        blockchain_status = response.json()
        
        assert "connected" in blockchain_status
        assert "networks" in blockchain_status
        assert "ethereum" in blockchain_status["networks"]
        assert blockchain_status["connected"] is True
    
    def test_vault_operations(self):
        """Test settlement vault operations"""
        headers = get_headers()
        
        # Create vault operation request
        vault_request = {
            "operation": "RESERVE",
            "amount": 1000.00,
            "currency": "USD",
            "account": "TEST-VAULT-001",
            "reference": f"VAULT-TEST-{int(time.time())}"
        }
        
        response = requests.post(
            f"{BASE_URL}/vault/operation",
            headers=headers,
            json=vault_request
        )
        
        assert response.status_code in [200, 202]
        vault_result = response.json()
        
        assert "operation_id" in vault_result
        assert "status" in vault_result
        
        # Check operation status
        operation_id = vault_result["operation_id"]
        
        status_response = requests.get(
            f"{BASE_URL}/vault/operation/{operation_id}",
            headers=headers
        )
        
        assert status_response.status_code == 200
        status_data = status_response.json()
        assert status_data["operation_id"] == operation_id
        assert status_data["operation"] == "RESERVE"
        assert status_data["amount"] == 1000.00
    
    def test_settlement_reporting(self):
        """Test settlement reporting functionality"""
        headers = get_headers()
        
        # Get settlement report for the last 24 hours
        yesterday = (datetime.utcnow() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        
        response = requests.get(
            f"{BASE_URL}/settlement/report?from={yesterday}&to={now}&currency=USD",
            headers=headers
        )
        
        assert response.status_code == 200
        report_data = response.json()
        
        assert "period" in report_data
        assert "currency" in report_data
        assert "total_volume" in report_data
        assert "transaction_count" in report_data
        assert "settlements" in report_data
        
    def test_quantum_security(self):
        """Test quantum security features"""
        headers = get_headers()
        
        response = requests.get(
            f"{BASE_URL}/security/quantum/status",
            headers=headers
        )
        
        assert response.status_code == 200
        security_status = response.json()
        
        assert "enabled" in security_status
        assert security_status["enabled"] is True
        assert "algorithm" in security_status
        assert "last_key_rotation" in security_status

if __name__ == "__main__":
    # Simple test runner for manual testing
    test = TestSettlementEngine()
    test.test_health_check()
    test.test_service_info()
    test.test_settlement_calculation()
    test.test_transaction_processing()
    test.test_batch_processing()
    test.test_blockchain_status()
    test.test_vault_operations()
    test.test_settlement_reporting()
    test.test_quantum_security()
    print("All tests passed!")