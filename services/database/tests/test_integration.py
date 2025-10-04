"""
Integration tests for KoreNet Database Service
Tests real integrations with Redis, PostgreSQL, RabbitMQ, and Fabric
"""

import pytest
import asyncio
import json
import uuid
import time
from datetime import datetime
import docker
import redis
import asyncpg
import pika
from motor.motor_asyncio import AsyncIOMotorClient

# Test configuration
TEST_CONFIG = {
    'redis': {
        'host': 'localhost',
        'port': 6380,  # Different port for testing
        'db': 15  # Test database
    },
    'postgresql': {
        'host': 'localhost',
        'port': 5433,  # Different port for testing
        'database': 'korenet_test',
        'user': 'test_user',
        'password': 'test_password'
    },
    'rabbitmq': {
        'host': 'localhost',
        'port': 5673,  # Different port for testing
        'virtual_host': '/korenet_test',
        'username': 'test_user',
        'password': 'test_password'
    },
    'mongodb': {
        'host': 'localhost',
        'port': 27018,  # Different port for testing
        'database': 'korenet_test'
    }
}

class TestDatabaseServiceIntegration:
    """Integration tests with real infrastructure components"""
    
    @classmethod
    def setup_class(cls):
        """Setup test infrastructure using Docker"""
        cls.docker_client = docker.from_env()
        cls.containers = {}
        
        # Start test containers
        cls._start_test_containers()
        
        # Wait for services to be ready
        cls._wait_for_services()
    
    @classmethod
    def teardown_class(cls):
        """Cleanup test infrastructure"""
        for container in cls.containers.values():
            try:
                container.stop()
                container.remove()
            except Exception as e:
                print(f"Failed to cleanup container: {e}")
    
    @classmethod
    def _start_test_containers(cls):
        """Start Docker containers for testing"""
        try:
            # Redis
            cls.containers['redis'] = cls.docker_client.containers.run(
                "redis:7-alpine",
                detach=True,
                ports={'6379/tcp': TEST_CONFIG['redis']['port']},
                name='korenet-test-redis',
                remove=True
            )
            
            # PostgreSQL
            cls.containers['postgresql'] = cls.docker_client.containers.run(
                "postgres:15-alpine",
                detach=True,
                ports={'5432/tcp': TEST_CONFIG['postgresql']['port']},
                environment={
                    'POSTGRES_DB': TEST_CONFIG['postgresql']['database'],
                    'POSTGRES_USER': TEST_CONFIG['postgresql']['user'],
                    'POSTGRES_PASSWORD': TEST_CONFIG['postgresql']['password']
                },
                name='korenet-test-postgres',
                remove=True
            )
            
            # RabbitMQ
            cls.containers['rabbitmq'] = cls.docker_client.containers.run(
                "rabbitmq:3-management-alpine",
                detach=True,
                ports={
                    '5672/tcp': TEST_CONFIG['rabbitmq']['port'],
                    '15672/tcp': 15673
                },
                environment={
                    'RABBITMQ_DEFAULT_USER': TEST_CONFIG['rabbitmq']['username'],
                    'RABBITMQ_DEFAULT_PASS': TEST_CONFIG['rabbitmq']['password']
                },
                name='korenet-test-rabbitmq',
                remove=True
            )
            
            # MongoDB
            cls.containers['mongodb'] = cls.docker_client.containers.run(
                "mongo:7",
                detach=True,
                ports={'27017/tcp': TEST_CONFIG['mongodb']['port']},
                name='korenet-test-mongodb',
                remove=True
            )
            
        except Exception as e:
            print(f"Failed to start test containers: {e}")
            raise
    
    @classmethod
    def _wait_for_services(cls):
        """Wait for all services to be ready"""
        max_retries = 30
        retry_interval = 2
        
        # Wait for Redis
        for _ in range(max_retries):
            try:
                r = redis.Redis(**TEST_CONFIG['redis'])
                r.ping()
                break
            except:
                time.sleep(retry_interval)
        else:
            raise Exception("Redis failed to start")
        
        # Wait for PostgreSQL
        for _ in range(max_retries):
            try:
                import psycopg2
                conn = psycopg2.connect(**TEST_CONFIG['postgresql'])
                conn.close()
                break
            except:
                time.sleep(retry_interval)
        else:
            raise Exception("PostgreSQL failed to start")
        
        # Wait for RabbitMQ
        for _ in range(max_retries):
            try:
                connection = pika.BlockingConnection(
                    pika.ConnectionParameters(**TEST_CONFIG['rabbitmq'])
                )
                connection.close()
                break
            except:
                time.sleep(retry_interval)
        else:
            raise Exception("RabbitMQ failed to start")
        
        # Wait for MongoDB
        for _ in range(max_retries):
            try:
                client = AsyncIOMotorClient(
                    f"mongodb://{TEST_CONFIG['mongodb']['host']}:{TEST_CONFIG['mongodb']['port']}"
                )
                # This will be tested in async context
                break
            except:
                time.sleep(retry_interval)
        else:
            raise Exception("MongoDB failed to start")
    
    @pytest.fixture
    async def redis_client(self):
        """Create Redis client for testing"""
        client = redis.Redis(**TEST_CONFIG['redis'])
        yield client
        # Cleanup
        client.flushdb()
        client.close()
    
    @pytest.fixture
    async def pg_pool(self):
        """Create PostgreSQL connection pool for testing"""
        pool = await asyncpg.create_pool(**TEST_CONFIG['postgresql'])
        
        # Setup test schema
        async with pool.acquire() as conn:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id VARCHAR(36) PRIMARY KEY,
                    amount DECIMAL(20,2) NOT NULL,
                    currency VARCHAR(3) NOT NULL,
                    sender_id VARCHAR(255) NOT NULL,
                    receiver_id VARCHAR(255) NOT NULL,
                    status VARCHAR(50) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS settlements (
                    id VARCHAR(36) PRIMARY KEY,
                    status VARCHAR(50) NOT NULL,
                    total_amount DECIMAL(20,2) NOT NULL,
                    currency VARCHAR(3) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
        
        yield pool
        
        # Cleanup
        async with pool.acquire() as conn:
            await conn.execute("DROP TABLE IF EXISTS transactions CASCADE")
            await conn.execute("DROP TABLE IF EXISTS settlements CASCADE")
        
        await pool.close()
    
    @pytest.fixture
    async def rabbitmq_connection(self):
        """Create RabbitMQ connection for testing"""
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(**TEST_CONFIG['rabbitmq'])
        )
        channel = connection.channel()
        
        # Setup test exchanges and queues
        channel.exchange_declare(
            exchange='korenet.database.test',
            exchange_type='topic',
            durable=True
        )
        
        test_queues = [
            'korenet.test.operations',
            'korenet.test.krpt.triggers',
            'korenet.test.audit.events'
        ]
        
        for queue in test_queues:
            channel.queue_declare(queue=queue, durable=True)
            channel.queue_bind(
                exchange='korenet.database.test',
                queue=queue,
                routing_key=queue.replace('.', '_')
            )
        
        yield connection, channel
        
        # Cleanup
        for queue in test_queues:
            try:
                channel.queue_delete(queue)
            except:
                pass
        
        try:
            channel.exchange_delete('korenet.database.test')
        except:
            pass
        
        connection.close()
    
    @pytest.fixture
    async def mongo_client(self):
        """Create MongoDB client for testing"""
        client = AsyncIOMotorClient(
            f"mongodb://{TEST_CONFIG['mongodb']['host']}:{TEST_CONFIG['mongodb']['port']}"
        )
        
        # Test connection
        await client.admin.command('ping')
        
        yield client
        
        # Cleanup
        await client.drop_database(TEST_CONFIG['mongodb']['database'])
        client.close()
    
    @pytest.mark.asyncio
    async def test_redis_integration(self, redis_client):
        """Test Redis integration"""
        # Test basic operations
        key = "test:transaction:123"
        value = {"transaction_id": "123", "status": "pending"}
        
        # Set value
        redis_client.setex(key, 3600, json.dumps(value))
        
        # Get value
        retrieved = redis_client.get(key)
        assert retrieved is not None
        
        parsed_value = json.loads(retrieved)
        assert parsed_value["transaction_id"] == "123"
        assert parsed_value["status"] == "pending"
        
        # Test expiration
        ttl = redis_client.ttl(key)
        assert ttl > 0 and ttl <= 3600
    
    @pytest.mark.asyncio
    async def test_postgresql_integration(self, pg_pool):
        """Test PostgreSQL integration"""
        transaction_id = str(uuid.uuid4())
        
        # Insert transaction
        async with pg_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO transactions (id, amount, currency, sender_id, receiver_id, status)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                transaction_id, 1000.00, 'USD', 'sender_123', 'receiver_456', 'pending'
            )
        
        # Retrieve transaction
        async with pg_pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM transactions WHERE id = $1", transaction_id
            )
        
        assert row is not None
        assert row['id'] == transaction_id
        assert row['amount'] == 1000.00
        assert row['currency'] == 'USD'
        assert row['status'] == 'pending'
        
        # Update transaction
        async with pg_pool.acquire() as conn:
            result = await conn.execute(
                "UPDATE transactions SET status = $1 WHERE id = $2",
                'completed', transaction_id
            )
        
        assert result == 'UPDATE 1'
        
        # Verify update
        async with pg_pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT status FROM transactions WHERE id = $1", transaction_id
            )
        
        assert row['status'] == 'completed'
    
    @pytest.mark.asyncio
    async def test_rabbitmq_integration(self, rabbitmq_connection):
        """Test RabbitMQ integration"""
        connection, channel = rabbitmq_connection
        
        # Publish message
        test_message = {
            'trigger_id': str(uuid.uuid4()),
            'type': 'settlement_trigger',
            'settlement_id': 'settlement_123',
            'timestamp': datetime.utcnow().isoformat()
        }
        
        channel.basic_publish(
            exchange='korenet.database.test',
            routing_key='korenet_test_krpt_triggers',
            body=json.dumps(test_message),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        
        # Consume message
        method_frame, header_frame, body = channel.basic_get(
            queue='korenet.test.krpt.triggers',
            auto_ack=True
        )
        
        assert method_frame is not None
        received_message = json.loads(body)
        
        assert received_message['trigger_id'] == test_message['trigger_id']
        assert received_message['type'] == 'settlement_trigger'
        assert received_message['settlement_id'] == 'settlement_123'
    
    @pytest.mark.asyncio
    async def test_mongodb_integration(self, mongo_client):
        """Test MongoDB integration"""
        db = mongo_client[TEST_CONFIG['mongodb']['database']]
        collection = db.audit_events
        
        # Insert audit event
        audit_event = {
            'event_id': str(uuid.uuid4()),
            'event_type': 'transaction_created',
            'entity_id': 'transaction_123',
            'user_id': 'user_456',
            'timestamp': datetime.utcnow(),
            'details': {
                'amount': '1000.00',
                'currency': 'USD'
            }
        }
        
        result = await collection.insert_one(audit_event)
        assert result.inserted_id is not None
        
        # Retrieve audit event
        retrieved_event = await collection.find_one({'event_id': audit_event['event_id']})
        
        assert retrieved_event is not None
        assert retrieved_event['event_type'] == 'transaction_created'
        assert retrieved_event['entity_id'] == 'transaction_123'
        assert retrieved_event['details']['amount'] == '1000.00'
    
    @pytest.mark.asyncio
    async def test_full_transaction_flow(self, redis_client, pg_pool, rabbitmq_connection, mongo_client):
        """Test complete transaction flow across all systems"""
        transaction_id = str(uuid.uuid4())
        connection, channel = rabbitmq_connection
        
        # 1. Create transaction in PostgreSQL
        async with pg_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO transactions (id, amount, currency, sender_id, receiver_id, status)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                transaction_id, 1500.00, 'EUR', 'sender_789', 'receiver_321', 'pending'
            )
        
        # 2. Cache in Redis
        cache_key = f"transaction:{transaction_id}"
        transaction_data = {
            'id': transaction_id,
            'amount': '1500.00',
            'currency': 'EUR',
            'sender': 'sender_789',
            'receiver': 'receiver_321',
            'status': 'pending'
        }
        redis_client.setex(cache_key, 3600, json.dumps(transaction_data))
        
        # 3. Publish message to RabbitMQ
        message = {
            'operation': 'transaction_created',
            'transaction_id': transaction_id,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        channel.basic_publish(
            exchange='korenet.database.test',
            routing_key='korenet_test_operations',
            body=json.dumps(message)
        )
        
        # 4. Store audit event in MongoDB
        db = mongo_client[TEST_CONFIG['mongodb']['database']]
        audit_collection = db.audit_events
        
        audit_event = {
            'event_id': str(uuid.uuid4()),
            'event_type': 'transaction_created',
            'entity_id': transaction_id,
            'timestamp': datetime.utcnow(),
            'details': transaction_data
        }
        
        await audit_collection.insert_one(audit_event)
        
        # 5. Verify all systems have the data
        
        # Verify PostgreSQL
        async with pg_pool.acquire() as conn:
            db_row = await conn.fetchrow(
                "SELECT * FROM transactions WHERE id = $1", transaction_id
            )
        assert db_row is not None
        assert db_row['status'] == 'pending'
        
        # Verify Redis
        cached_data = redis_client.get(cache_key)
        assert cached_data is not None
        parsed_cache = json.loads(cached_data)
        assert parsed_cache['id'] == transaction_id
        
        # Verify RabbitMQ
        method_frame, header_frame, body = channel.basic_get(
            queue='korenet.test.operations',
            auto_ack=True
        )
        assert method_frame is not None
        received_message = json.loads(body)
        assert received_message['transaction_id'] == transaction_id
        
        # Verify MongoDB
        stored_audit = await audit_collection.find_one({'entity_id': transaction_id})
        assert stored_audit is not None
        assert stored_audit['event_type'] == 'transaction_created'
        
        # 6. Update transaction status
        new_status = 'completed'
        
        # Update PostgreSQL
        async with pg_pool.acquire() as conn:
            await conn.execute(
                "UPDATE transactions SET status = $1 WHERE id = $2",
                new_status, transaction_id
            )
        
        # Update Redis
        transaction_data['status'] = new_status
        redis_client.setex(cache_key, 3600, json.dumps(transaction_data))
        
        # Publish update message
        update_message = {
            'operation': 'transaction_status_updated',
            'transaction_id': transaction_id,
            'new_status': new_status,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        channel.basic_publish(
            exchange='korenet.database.test',
            routing_key='korenet_test_operations',
            body=json.dumps(update_message)
        )
        
        # Store update audit event
        update_audit_event = {
            'event_id': str(uuid.uuid4()),
            'event_type': 'transaction_status_updated',
            'entity_id': transaction_id,
            'timestamp': datetime.utcnow(),
            'details': {'old_status': 'pending', 'new_status': new_status}
        }
        
        await audit_collection.insert_one(update_audit_event)
        
        # 7. Verify all updates
        
        # Verify PostgreSQL update
        async with pg_pool.acquire() as conn:
            updated_row = await conn.fetchrow(
                "SELECT status FROM transactions WHERE id = $1", transaction_id
            )
        assert updated_row['status'] == new_status
        
        # Verify Redis update
        updated_cache = redis_client.get(cache_key)
        updated_parsed = json.loads(updated_cache)
        assert updated_parsed['status'] == new_status
        
        # Verify update message
        update_method_frame, update_header_frame, update_body = channel.basic_get(
            queue='korenet.test.operations',
            auto_ack=True
        )
        assert update_method_frame is not None
        update_received_message = json.loads(update_body)
        assert update_received_message['new_status'] == new_status
        
        # Verify audit trail in MongoDB
        audit_events = []
        async for event in audit_collection.find({'entity_id': transaction_id}):
            audit_events.append(event)
        
        assert len(audit_events) == 2
        event_types = [event['event_type'] for event in audit_events]
        assert 'transaction_created' in event_types
        assert 'transaction_status_updated' in event_types

if __name__ == '__main__':
    pytest.main([__file__, '-v', '-m', 'not slow'])