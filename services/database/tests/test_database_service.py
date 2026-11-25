# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Unit tests for KoreNet Database Service
Tests all database operations, gRPC endpoints, and integrations
"""

import pytest
import asyncio
import json
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
import grpc
from grpc import aio

# Import the service
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from database_service import KoreNetDatabaseService
import database_service_pb2
import database_service_pb2_grpc


class TestKoreNetDatabaseService:
    """Test suite for KoreNet Database Service"""

    @pytest.fixture
    async def service(self):
        """Create a test service instance"""
        service = KoreNetDatabaseService()

        # Mock all external dependencies
        service.redis_client = MagicMock()
        service.rabbitmq_connection = MagicMock()
        service.rabbitmq_channel = MagicMock()
        service.fabric_gateway = AsyncMock()
        service.fabric_client = AsyncMock()
        service.sql_pool = MagicMock()
        service.mongo_client = AsyncMock()
        service.executor = MagicMock()

        return service

    @pytest.fixture
    def sample_transaction_request(self):
        """Create a sample transaction request"""
        return database_service_pb2.TransactionRequest(
            amount="1000.00",
            currency="USD",
            sender="user_123",
            receiver="user_456",
            transaction_type="payment",
        )

    @pytest.mark.asyncio
    async def test_create_transaction_success(
        self, service, sample_transaction_request
    ):
        """Test successful transaction creation"""
        # Setup mocks
        service.redis_client.setex.return_value = True

        mock_conn = AsyncMock()
        mock_conn.execute.return_value = None
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn

        service._record_fabric_transaction = AsyncMock()
        service._publish_message = MagicMock()

        # Create mock context
        context = MagicMock()

        # Execute the method
        response = await service.CreateTransaction(sample_transaction_request, context)

        # Assertions
        assert response.status == "pending"
        assert response.message == "Transaction created successfully"
        assert response.transaction_id is not None
        assert response.amount == "1000.00"
        assert response.currency == "USD"

        # Verify Redis was called
        service.redis_client.setex.assert_called_once()

        # Verify PostgreSQL was called
        mock_conn.execute.assert_called_once()

        # Verify Fabric was called
        service._record_fabric_transaction.assert_called_once()

        # Verify message was published
        service._publish_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_transaction_database_failure(
        self, service, sample_transaction_request
    ):
        """Test transaction creation with database failure"""
        # Setup mocks to fail
        mock_conn = AsyncMock()
        mock_conn.execute.side_effect = Exception("Database connection failed")
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn

        context = MagicMock()

        # Execute the method
        response = await service.CreateTransaction(sample_transaction_request, context)

        # Assertions
        context.set_code.assert_called_with(grpc.StatusCode.INTERNAL)
        context.set_details.assert_called()
        assert response.transaction_id == ""  # Empty response on failure

    @pytest.mark.asyncio
    async def test_get_transaction_from_redis_cache(self, service):
        """Test getting transaction from Redis cache"""
        # Setup mocks
        transaction_id = str(uuid.uuid4())
        cached_data = {
            "id": transaction_id,
            "amount": "1000.00",
            "currency": "USD",
            "status": "pending",
        }

        service.redis_client.get.return_value = json.dumps(cached_data)

        request = database_service_pb2.GetTransactionRequest(
            transaction_id=transaction_id
        )
        context = MagicMock()

        # Execute the method
        response = await service.GetTransaction(request, context)

        # Assertions
        assert response.transaction_id == transaction_id
        assert response.amount == "1000.00"
        assert response.currency == "USD"
        assert response.status == "pending"

        # Verify Redis was called
        service.redis_client.get.assert_called_once()

        # Verify PostgreSQL was NOT called (cache hit)
        service.sql_pool.acquire.assert_not_called()

    @pytest.mark.asyncio
    async def test_get_transaction_from_database_fallback(self, service):
        """Test getting transaction from database when not in cache"""
        # Setup mocks
        transaction_id = str(uuid.uuid4())

        # Redis returns None (cache miss)
        service.redis_client.get.return_value = None

        # PostgreSQL returns data
        db_row = {
            "id": transaction_id,
            "amount": 1000.00,
            "currency": "USD",
            "status": "pending",
            "sender_id": "user_123",
            "receiver_id": "user_456",
        }

        mock_conn = AsyncMock()
        mock_conn.fetchrow.return_value = db_row
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn

        request = database_service_pb2.GetTransactionRequest(
            transaction_id=transaction_id
        )
        context = MagicMock()

        # Execute the method
        response = await service.GetTransaction(request, context)

        # Assertions
        assert response.transaction_id == transaction_id
        assert response.amount == "1000.0"  # Converted from float
        assert response.currency == "USD"
        assert response.status == "pending"

        # Verify Redis get was called
        service.redis_client.get.assert_called_once()

        # Verify PostgreSQL was called
        mock_conn.fetchrow.assert_called_once()

        # Verify Redis setex was called to update cache
        service.redis_client.setex.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_transaction_not_found(self, service):
        """Test getting non-existent transaction"""
        # Setup mocks
        transaction_id = str(uuid.uuid4())

        service.redis_client.get.return_value = None

        mock_conn = AsyncMock()
        mock_conn.fetchrow.return_value = None  # No data found
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn

        request = database_service_pb2.GetTransactionRequest(
            transaction_id=transaction_id
        )
        context = MagicMock()

        # Execute the method
        response = await service.GetTransaction(request, context)

        # Assertions
        context.set_code.assert_called_with(grpc.StatusCode.NOT_FOUND)
        context.set_details.assert_called_with("Transaction not found")

    @pytest.mark.asyncio
    async def test_update_transaction_status_success(self, service):
        """Test successful transaction status update"""
        # Setup mocks
        transaction_id = str(uuid.uuid4())
        new_status = "completed"

        mock_conn = AsyncMock()
        mock_conn.execute.return_value = "UPDATE 1"  # One row updated
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn

        # Mock Redis cache
        cached_data = {"id": transaction_id, "status": "pending"}
        service.redis_client.get.return_value = json.dumps(cached_data)

        service._record_fabric_transaction = AsyncMock()
        service._publish_message = MagicMock()

        request = database_service_pb2.UpdateStatusRequest(
            transaction_id=transaction_id, status=new_status
        )
        context = MagicMock()

        # Execute the method
        response = await service.UpdateTransactionStatus(request, context)

        # Assertions
        assert response.success is True
        assert response.message == "Transaction status updated successfully"

        # Verify database update
        mock_conn.execute.assert_called_once()

        # Verify cache update
        service.redis_client.setex.assert_called()

        # Verify blockchain record
        service._record_fabric_transaction.assert_called_once()

        # Verify message published
        service._publish_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_transaction_status_not_found(self, service):
        """Test updating status of non-existent transaction"""
        # Setup mocks
        transaction_id = str(uuid.uuid4())

        mock_conn = AsyncMock()
        mock_conn.execute.return_value = "UPDATE 0"  # No rows updated
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn

        request = database_service_pb2.UpdateStatusRequest(
            transaction_id=transaction_id, status="completed"
        )
        context = MagicMock()

        # Execute the method
        response = await service.UpdateTransactionStatus(request, context)

        # Assertions
        context.set_code.assert_called_with(grpc.StatusCode.NOT_FOUND)
        context.set_details.assert_called_with("Transaction not found")

    def test_krpt_trigger_handler_settlement(self, service):
        """Test KRPT trigger handler for settlement"""
        # Setup mock message
        message_body = json.dumps(
            {
                "trigger_id": "trigger_123",
                "type": "settlement_trigger",
                "settlement_id": "settlement_456",
            }
        )

        # Mock channel and method
        channel = MagicMock()
        method = MagicMock()
        method.delivery_tag = "tag_123"
        properties = MagicMock()

        # Mock the async process method
        service._process_settlement_trigger = AsyncMock()

        # Execute handler
        service._handle_krpt_trigger(channel, method, properties, message_body)

        # Assertions
        channel.basic_ack.assert_called_with(delivery_tag="tag_123")

    def test_krpt_trigger_handler_invalid_message(self, service):
        """Test KRPT trigger handler with invalid message"""
        # Setup invalid message
        message_body = "invalid json"

        channel = MagicMock()
        method = MagicMock()
        method.delivery_tag = "tag_123"
        properties = MagicMock()

        # Execute handler
        service._handle_krpt_trigger(channel, method, properties, message_body)

        # Assertions
        channel.basic_nack.assert_called_with(delivery_tag="tag_123", requeue=True)

    @pytest.mark.asyncio
    async def test_process_settlement_trigger(self, service):
        """Test processing settlement trigger"""
        # Setup mock data
        message = {"settlement_id": "settlement_123"}

        mock_conn = AsyncMock()
        service.sql_pool.acquire.return_value.__aenter__.return_value = mock_conn
        service._record_fabric_transaction = AsyncMock()

        # Execute method
        await service._process_settlement_trigger(message)

        # Assertions
        mock_conn.execute.assert_called_once()
        service._record_fabric_transaction.assert_called_once()

    @pytest.mark.asyncio
    async def test_record_fabric_transaction_success(self, service):
        """Test successful Fabric transaction recording"""
        # Setup mocks
        mock_network = AsyncMock()
        mock_contract = AsyncMock()
        mock_contract.submit_transaction.return_value = "transaction_hash_123"
        mock_network.get_contract.return_value = mock_contract
        service.fabric_gateway.get_network.return_value = mock_network

        # Execute method
        result = await service._record_fabric_transaction(
            "test_chaincode", "testFunction", {"test": "data"}
        )

        # Assertions
        assert result == "transaction_hash_123"
        service.fabric_gateway.get_network.assert_called_with("korenet-channel")
        mock_network.get_contract.assert_called_with("test_chaincode")
        mock_contract.submit_transaction.assert_called_with(
            "testFunction", '{"test": "data"}'
        )

    @pytest.mark.asyncio
    async def test_record_fabric_transaction_failure(self, service):
        """Test Fabric transaction recording failure"""
        # Setup mocks to fail
        service.fabric_gateway.get_network.side_effect = Exception(
            "Fabric connection failed"
        )

        # Execute method and expect exception
        with pytest.raises(Exception, match="Fabric connection failed"):
            await service._record_fabric_transaction(
                "test_chaincode", "testFunction", {"test": "data"}
            )

    def test_publish_message_success(self, service):
        """Test successful message publishing"""
        # Setup mock
        message = {"test": "message"}
        routing_key = "korenet.database.test"

        # Execute method
        service._publish_message(routing_key, message)

        # Assertions
        service.rabbitmq_channel.basic_publish.assert_called_once()

        # Verify the call arguments
        call_args = service.rabbitmq_channel.basic_publish.call_args
        assert call_args[1]["exchange"] == "korenet.database"
        assert call_args[1]["routing_key"] == "korenet_database_test"
        assert json.loads(call_args[1]["body"]) == message

    def test_publish_message_failure(self, service):
        """Test message publishing failure"""
        # Setup mock to fail
        service.rabbitmq_channel.basic_publish.side_effect = Exception(
            "RabbitMQ connection failed"
        )

        # Execute method and expect exception
        with pytest.raises(Exception, match="RabbitMQ connection failed"):
            service._publish_message("korenet.database.test", {"test": "message"})

    @pytest.mark.asyncio
    async def test_store_audit_event(self, service):
        """Test storing audit event"""
        # Setup mock
        event = {
            "event_id": "event_123",
            "event_type": "transaction_created",
            "details": {"transaction_id": "tx_456"},
        }

        mock_db = MagicMock()
        mock_collection = AsyncMock()
        mock_db.audit_events = mock_collection
        service.mongo_client.korenet_audit = mock_db

        # Execute method
        await service._store_audit_event(event)

        # Assertions
        mock_collection.insert_one.assert_called_once()

        # Verify the stored event has timestamp
        stored_event = mock_collection.insert_one.call_args[0][0]
        assert "stored_at" in stored_event
        assert stored_event["event_id"] == "event_123"


# Integration Tests
class TestDatabaseServiceIntegration:
    """Integration tests for the database service"""

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_full_transaction_lifecycle(self):
        """Test complete transaction lifecycle with real dependencies"""
        # This test would require real Redis, PostgreSQL, etc.
        # For now, we'll mark it as integration test to be run separately
        pass

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_grpc_server_startup(self):
        """Test gRPC server can start successfully"""
        # This would test the actual server startup
        pass

    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_message_queue_integration(self):
        """Test RabbitMQ message queue integration"""
        # This would test real message queue operations
        pass


# Performance Tests
class TestDatabaseServicePerformance:
    """Performance tests for the database service"""

    @pytest.mark.asyncio
    @pytest.mark.performance
    async def test_concurrent_transaction_creation(self):
        """Test concurrent transaction creation performance"""
        # Test creating multiple transactions concurrently
        pass

    @pytest.mark.asyncio
    @pytest.mark.performance
    async def test_cache_performance(self):
        """Test Redis cache performance"""
        # Test cache hit/miss performance
        pass


# Load Tests
class TestDatabaseServiceLoad:
    """Load tests for the database service"""

    @pytest.mark.asyncio
    @pytest.mark.load
    async def test_high_volume_transactions(self):
        """Test handling high volume of transactions"""
        # Test system under high transaction load
        pass

    @pytest.mark.asyncio
    @pytest.mark.load
    async def test_sustained_load(self):
        """Test sustained load over time"""
        # Test system stability under sustained load
        pass


if __name__ == "__main__":
    pytest.main([__file__])
