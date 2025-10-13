#!/usr/bin/env python3
"""
KoreNet Real-Time WebSocket Service
Connects to RabbitMQ and relays events to WebSocket clients
"""

import asyncio
import websockets
import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, Set
from dataclasses import dataclass, asdict
from enum import Enum
import uuid
import pika
import threading

class MessageType(Enum):
    SETTLEMENT_STARTED = "settlement_started"
    SETTLEMENT_UPDATE = "settlement_update"
    SETTLEMENT_COMPLETE = "settlement_complete"
    SETTLEMENT_FAILED = "settlement_failed"
    
    LEDGER_TRANSACTION_DISCOVERED = "ledger_transaction_discovered"
    LEDGER_TRANSACTION_PROCESSING = "ledger_transaction_processing"
    LEDGER_TRANSACTION_COMPLETE = "ledger_transaction_complete"
    
    SYSTEM_ALERT = "system_alert"
    HEALTH_CHECK = "health_check"
    CLIENT_CONNECT = "client_connect"
    CLIENT_DISCONNECT = "client_disconnect"

@dataclass
class WebSocketMessage:
    message_id: str
    message_type: str
    timestamp: str
    data: Dict[str, Any]
    source: str

class KoreNetRealTimeService:
    def __init__(self):
        self.host = os.getenv("WEBSOCKET_HOST", "0.0.0.0")
        self.port = int(os.getenv("WEBSOCKET_PORT", "8765"))
        self.rabbitmq_url = os.getenv("RABBITMQ_URL", "amqp://korenet:R4rol8FnqD2LSlYQ@korenet-rabbitmq:5672/")
        self.rabbitmq_exchange = os.getenv("RABBITMQ_EXCHANGE", "korenet.events")
        
        self.connected_clients: Set[websockets.WebSocketServerProtocol] = set()
        self.server = None
        
        self.rabbitmq_connection = None
        self.rabbitmq_channel = None
        
        self.messages_sent = 0
        self.active_connections = 0
        self.start_time = datetime.now()
        
        self.setup_logging()
        
    def setup_logging(self):
        self.logger = logging.getLogger('KoreNetRealTimeService')
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        self.logger.addHandler(handler)
        self.logger.setLevel(logging.INFO)

    def connect_rabbitmq(self):
        try:
            parameters = pika.URLParameters(self.rabbitmq_url)
            self.rabbitmq_connection = pika.BlockingConnection(parameters)
            self.rabbitmq_channel = self.rabbitmq_connection.channel()
            
            self.rabbitmq_channel.exchange_declare(
                exchange=self.rabbitmq_exchange,
                exchange_type='topic',
                durable=True
            )
            
            result = self.rabbitmq_channel.queue_declare(queue='', exclusive=True)
            queue_name = result.method.queue
            self.rabbitmq_channel.queue_bind(
                exchange=self.rabbitmq_exchange,
                queue=queue_name,
                routing_key='#'
            )
            
            self.logger.info(f"✅ Connected to RabbitMQ: {self.rabbitmq_exchange}")
            return queue_name
            
        except Exception as e:
            self.logger.error(f"❌ RabbitMQ connection failed: {str(e)}")
            raise

    async def register_client(self, websocket: websockets.WebSocketServerProtocol, path: str):
        client_id = str(uuid.uuid4())
        self.connected_clients.add(websocket)
        self.active_connections += 1
        
        self.logger.info(f"🔗 Client {client_id} connected from {websocket.remote_address}")
        
        welcome_message = WebSocketMessage(
            message_id=str(uuid.uuid4()),
            message_type="client_connect",
            timestamp=datetime.now().isoformat(),
            data={
                "client_id": client_id,
                "server_time": datetime.now().isoformat(),
                "status": "connected"
            },
            source="hub"
        )
        
        await websocket.send(json.dumps(asdict(welcome_message)))
        
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    if data.get('action') == 'ping':
                        await websocket.send(json.dumps({"action": "pong"}))
                except json.JSONDecodeError:
                    self.logger.warning(f"Invalid JSON from client {client_id}")
                    
        except websockets.exceptions.ConnectionClosed:
            self.logger.info(f"🔌 Client {client_id} disconnected")
        finally:
            self.connected_clients.discard(websocket)
            self.active_connections -= 1

    async def broadcast_message(self, message: WebSocketMessage):
        if not self.connected_clients:
            return
        
        message_json = json.dumps(asdict(message))
        
        disconnected = set()
        for websocket in self.connected_clients:
            try:
                await websocket.send(message_json)
                self.messages_sent += 1
            except websockets.exceptions.ConnectionClosed:
                disconnected.add(websocket)
        
        self.connected_clients -= disconnected
        self.active_connections = len(self.connected_clients)

    def rabbitmq_callback(self, ch, method, properties, body):
        try:
            data = json.loads(body)
            
            message = WebSocketMessage(
                message_id=str(uuid.uuid4()),
                message_type=method.routing_key,
                timestamp=datetime.now().isoformat(),
                data=data,
                source="korenet-api"
            )
            
            asyncio.run_coroutine_threadsafe(
                self.broadcast_message(message),
                self.loop
            )
            
        except Exception as e:
            self.logger.error(f"❌ Error processing RabbitMQ message: {str(e)}")

    async def start_server(self):
        self.logger.info(f"🚀 Starting KoreNet Real-Time Service on {self.host}:{self.port}")
        
        self.loop = asyncio.get_event_loop()
        
        queue_name = self.connect_rabbitmq()
        
        def consume_rabbitmq():
            self.rabbitmq_channel.basic_consume(
                queue=queue_name,
                on_message_callback=self.rabbitmq_callback,
                auto_ack=True
            )
            self.rabbitmq_channel.start_consuming()
        
        rabbitmq_thread = threading.Thread(target=consume_rabbitmq, daemon=True)
        rabbitmq_thread.start()
        
        self.server = await websockets.serve(
            self.register_client,
            self.host,
            self.port,
            ping_interval=20,
            ping_timeout=10
        )
        
        self.logger.info(f"✅ Real-Time Service started on ws://{self.host}:{self.port}")
        self.logger.info(f"📡 Listening to RabbitMQ exchange: {self.rabbitmq_exchange}")

    async def stop_server(self):
        if self.server:
            self.server.close()
            await self.server.wait_closed()
        
        if self.rabbitmq_connection:
            self.rabbitmq_connection.close()
        
        self.logger.info("🛑 Real-Time Service stopped")

async def main():
    service = KoreNetRealTimeService()
    
    try:
        await service.start_server()
        
        await asyncio.Future()
        
    except KeyboardInterrupt:
        await service.stop_server()

if __name__ == "__main__":
    asyncio.run(main())
